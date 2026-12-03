"""Coordinate isolated AI task runs without granting automatic merge authority.

The coordinator is deliberately conservative:

* plan/prepare mode is the default;
* an external provider requires ``--allow-agent``;
* commands are executed without a shell;
* task scope is checked after the run;
* judges and reports are deterministic and auditable;
* the tool never commits, pushes, merges or deploys.

Provider adapters are intentionally small.  Claude Code is supported through
``claude -p ... --output-format stream-json`` as a read-only reviewer (plan
mode, read-only tool list, no project settings from the reviewed branch).  The
Anthropic-only team is decided in ADR-0014; any other adapter must be added
explicitly, with tests.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from model_behavior import behavior_for  # noqa: E402
from agent_reactions import reactions_for_snapshots  # noqa: E402
from task_manifest import (  # noqa: E402
    ManifestError,
    TaskManifest,
    load_manifest,
    resolve_worktree_path,
)


class CoordinatorError(RuntimeError):
    """Raised when a coordinator operation cannot be safely completed."""


@dataclass(frozen=True)
class CommandResult:
    label: str
    command: tuple[str, ...]
    exit_code: int | None
    duration_s: float
    timed_out: bool
    log_path: str


@dataclass(frozen=True)
class ScopeResult:
    allowed: bool
    changed: tuple[str, ...]
    violations: tuple[str, ...]


@dataclass(frozen=True)
class WorktreeSnapshot:
    path: str
    branch: str
    head: str
    status: tuple[str, ...]
    error: str | None = None


def _git_safe(worktree: Path, *args: str) -> str:
    """Read Git metadata from a worktree without changing global safe.directory."""
    result = subprocess.run(
        ["git", "-c", f"safe.directory={worktree}", "-C", str(worktree), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.rstrip("\r\n")

def _worktree_paths(repo_root: Path) -> tuple[Path, ...]:
    """Discover every linked worktree registered by this repository."""
    output = _git(repo_root, "worktree", "list", "--porcelain")
    paths = {
        Path(line[9:]).resolve()
        for line in output.splitlines()
        if line.startswith("worktree ")
    }
    paths.add(repo_root.resolve())
    return tuple(sorted(paths, key=lambda path: str(path).lower()))


def _status_paths(output: str) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                line[3:].strip().replace("\\", "/")
                for line in output.splitlines()
                if len(line) >= 4 and line[:2] != "  "
            }
        )
    )


def _snapshot_worktrees(repo_root: Path) -> dict[str, dict[str, Any]]:
    """Capture branches and changed paths without reading file contents."""
    snapshots: dict[str, dict[str, Any]] = {}
    for worktree in _worktree_paths(repo_root):
        key = str(worktree)
        try:
            try:
                branch = _git_safe(worktree, "symbolic-ref", "--quiet", "--short", "HEAD")
            except subprocess.CalledProcessError:
                branch = _git_safe(worktree, "rev-parse", "--short", "HEAD")
            head = _git_safe(worktree, "rev-parse", "HEAD")
            status = _git_safe(worktree, "status", "--porcelain=v1", "-uall")
            snapshots[key] = asdict(
                WorktreeSnapshot(key, branch or "detached", head, _status_paths(status))
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            snapshots[key] = asdict(WorktreeSnapshot(key, "unknown", "unknown", (), str(exc)))
    return snapshots


def _add_committed_paths(
    before: Mapping[str, Mapping[str, Any]],
    after: dict[str, dict[str, Any]],
) -> None:
    """Attach exact paths changed by commits observed between two snapshots."""
    for worktree, current in after.items():
        previous = before.get(worktree)
        old_head = str(previous.get("head", "")) if previous else ""
        new_head = str(current.get("head", ""))
        if not old_head or not new_head or old_head == new_head:
            continue
        try:
            output = _git_safe(Path(worktree), "diff", "--name-only", old_head, new_head)
        except (OSError, subprocess.CalledProcessError):
            current["committed_paths"] = []
        else:
            current["committed_paths"] = sorted(
                line.replace("\\", "/").strip()
                for line in output.splitlines()
                if line.strip()
            )


def _changed_worktrees(
    before: Mapping[str, Mapping[str, Any]],
    after: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Return only worktrees whose observed branch/status changed."""
    changes: dict[str, dict[str, Any]] = {}
    for path in sorted(set(before) | set(after)):
        old = before.get(path)
        new = after.get(path)
        if old != new:
            changes[path] = {"before": old, "after": new}
    return changes


def _write_monitor_state(path: Path, state: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def _monitor_loop(
    repo_root: Path,
    stop: threading.Event,
    interval_s: float,
    events: list[dict[str, Any]],
    state_path: Path | None = None,
    reactions: list[dict[str, Any]] | None = None,
    initial_snapshot: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    previous_snapshot = dict(initial_snapshot or _snapshot_worktrees(repo_root))
    while not stop.wait(interval_s):
        try:
            snapshot = _snapshot_worktrees(repo_root)
            _add_committed_paths(previous_snapshot, snapshot)
            detected_reactions = reactions_for_snapshots(previous_snapshot, snapshot)
            event = {
                "epoch": time.time(),
                "worktrees": snapshot,
                "reactions": detected_reactions,
            }
            events.append(event)
            if reactions is not None:
                reactions.extend(detected_reactions)
            if state_path is not None:
                _write_monitor_state(
                    state_path,
                    {
                        "updated_at_epoch": event["epoch"],
                        "phase": "running",
                        "worktrees": snapshot,
                        "events_seen": len(events),
                        "reactions": list(reactions or ()),
                    },
                )
            previous_snapshot = snapshot
        except (OSError, subprocess.CalledProcessError) as exc:
            events.append({"epoch": time.time(), "error": str(exc)})
PROVIDER_COMMANDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "claude-code-opus": (
        os.environ.get("CARTOGRAPHIA_AGENT_CLAUDE_CODE", "claude"),
        (
            "-p",
            "{prompt}",
            "--output-format",
            "stream-json",
            "--model",
            "opus",
            "--permission-mode",
            "plan",
            "--allowedTools",
            "Read,Grep,Glob",
            "--disallowedTools",
            "Bash,Edit,Write,NotebookEdit",
            "--setting-sources",
            "user",
            "--max-turns",
            "20",
        ),
    ),
}

_SECRET_PATTERNS = (
    re.compile(r"(?i)(xai|sk|ghp|github|mesh|api)[-_]?[a-z0-9]{12,}"),
    re.compile(r"(?i)(bearer\s+)[a-z0-9._-]{12,}"),
)


def _git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.rstrip("\r\n")


def _repo_root() -> Path:
    try:
        return Path(_git(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise CoordinatorError("must run inside a git repository") from exc


def redact_text(text: str, secret_values: Iterable[str] = ()) -> str:
    """Redact common credential-shaped values before writing logs."""
    result = text
    for value in secret_values:
        if value and len(value) >= 6:
            result = result.replace(value, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result


def _secret_values() -> tuple[str, ...]:
    return tuple(
        value
        for key, value in os.environ.items()
        if value and any(token in key.upper() for token in ("KEY", "TOKEN", "SECRET", "PASSWORD"))
    )


def _sanitized_environment() -> dict[str, str]:
    """Keep ordinary process settings but do not expose ambient credentials."""
    return {
        key: value
        for key, value in os.environ.items()
        if not any(token in key.upper() for token in ("KEY", "TOKEN", "SECRET", "PASSWORD"))
    }


def _project_environment(worktree: Path) -> dict[str, str]:
    """Give local judges the project import path without ambient credentials."""
    env = _sanitized_environment()
    source = worktree / "src"
    paths = [str(source)]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env

def _command_tokens(command: str, cwd: Path, repo_root: Path) -> list[str]:

    """Tokenize a trusted manifest command and resolve the shared venv."""
    try:
        tokens = shlex.split(command, posix=os.name != "nt")
    except ValueError as exc:
        raise CoordinatorError(f"invalid judge command: {command}: {exc}") from exc
    if not tokens:
        raise CoordinatorError("empty judge command")

    first = Path(tokens[0].strip('"'))
    if first.parts[:2] == (".venv", "Scripts") and first.name.lower() == "python.exe":
        candidate = cwd / first
        if not candidate.exists():
            shared = repo_root / ".venv" / "Scripts" / "python.exe"
            if shared.exists():
                tokens[0] = str(shared)
    return tokens


def _run_command(
    command: Sequence[str],
    *,
    label: str,
    cwd: Path,
    log_path: Path,
    timeout_s: float,
    env: Mapping[str, str] | None = None,
    monitor_repo_root: Path | None = None,
    monitor_interval_s: float = 0.0,
    monitor_events: list[dict[str, Any]] | None = None,
    monitor_state_path: Path | None = None,
    monitor_reactions: list[dict[str, Any]] | None = None,
    monitor_initial_snapshot: Mapping[str, Mapping[str, Any]] | None = None,
    recorded_command: Sequence[str] | None = None,
) -> CommandResult:
    started = time.perf_counter()
    timed_out = False
    exit_code: int | None = None
    monitor_stop: threading.Event | None = None
    monitor_thread: threading.Thread | None = None
    monitor_log = monitor_events if monitor_events is not None else []
    if monitor_repo_root is not None and monitor_interval_s > 0:
        monitor_stop = threading.Event()
        monitor_thread = threading.Thread(
            target=_monitor_loop,
            args=(
                monitor_repo_root,
                monitor_stop,
                monitor_interval_s,
                monitor_log,
                monitor_state_path,
                monitor_reactions,
                monitor_initial_snapshot,
            ),
            daemon=True,
        )
        monitor_thread.start()

    try:
        completed = subprocess.run(
            list(command),
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            shell=False,
            env=dict(env) if env is not None else None,
        )
        exit_code = completed.returncode
        output = completed.stdout + completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        output = (exc.stdout or "") + (exc.stderr or "")
    except OSError as exc:
        output = f"process_error={exc}"
        exit_code = None
    finally:
        if monitor_stop is not None:
            monitor_stop.set()
        if monitor_thread is not None:
            monitor_thread.join(timeout=max(1.0, monitor_interval_s * 2))

    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(redact_text(str(output), _secret_values()), encoding="utf-8")
    return CommandResult(
        label=label,
        command=tuple(recorded_command or command),
        exit_code=exit_code,
        duration_s=round(time.perf_counter() - started, 3),
        timed_out=timed_out,
        log_path=str(log_path),
    )


def _changed_paths(repo_root: Path, worktree: Path, base_branch: str) -> tuple[str, ...]:
    """Return tracked and untracked paths changed from the manifest base."""
    base = _git(repo_root, "rev-parse", "--verify", base_branch)
    comparison_base = _git(worktree, "merge-base", base, "HEAD")
    outputs = [
        _git(worktree, "diff", "--name-only", f"{comparison_base}..HEAD"),
        _git(worktree, "diff", "--name-only"),
        _git(worktree, "diff", "--cached", "--name-only"),
        _git(worktree, "ls-files", "--others", "--exclude-standard"),
    ]
    paths = {
        line.replace("\\", "/").strip()
        for output in outputs
        for line in output.splitlines()
        if line.strip()
    }
    return tuple(sorted(paths))


def _path_allowed(path: str, scope: Sequence[str]) -> bool:
    normalized = path.replace("\\", "/")
    for entry in scope:
        rule = entry.replace("\\", "/").strip()
        if rule.endswith("/") and normalized.startswith(rule):
            return True
        if fnmatch.fnmatchcase(normalized, rule):
            return True
    return False


def check_scope(worktree: Path, base_branch: str, scope: Sequence[str], repo_root: Path) -> ScopeResult:
    changed = _changed_paths(repo_root, worktree, base_branch)
    violations = tuple(path for path in changed if not _path_allowed(path, scope))
    return ScopeResult(not violations, changed, violations)


def _prepare_worktree(repo_root: Path, manifest: TaskManifest) -> Path:
    target = resolve_worktree_path(repo_root, manifest.worktree_path)
    branch_ref = f"refs/heads/{manifest.branch}"
    branch_exists = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", branch_ref],
        cwd=repo_root,
        check=False,
    ).returncode == 0
    if target.exists() or branch_exists:
        if target.exists():
            return target
        raise CoordinatorError(f"branch exists but worktree is missing: {manifest.branch}")
    if manifest.status != "ready":
        raise CoordinatorError(f"manifest {manifest.task_id} is not ready: {manifest.status}")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "worktree", "add", "-b", manifest.branch, str(target), manifest.base_branch],
        cwd=repo_root,
        check=True,
    )
    return target


def _provider_command(provider: str, prompt: str, *, read_only: bool = False) -> list[str]:
    try:
        executable, template = PROVIDER_COMMANDS[provider]
    except KeyError as exc:
        known = ", ".join(sorted(PROVIDER_COMMANDS))
        raise CoordinatorError(f"provider has no safe adapter: {provider}; known: {known}") from exc
    if not shutil.which(executable) and not Path(executable).exists():
        raise CoordinatorError(f"provider executable not found: {executable}")
    command = [executable, *(part if part != "{prompt}" else prompt for part in template)]
    if read_only and provider.startswith("claude-code"):
        # The adapter template is already plan-only; refuse to launch a reviewer
        # from a template that lost any of the read-only controls.
        pairs = set(zip(command, command[1:]))
        required = {
            ("--permission-mode", "plan"),
            ("--allowedTools", "Read,Grep,Glob"),
            ("--disallowedTools", "Bash,Edit,Write,NotebookEdit"),
            ("--setting-sources", "user"),
        }
        if not required <= pairs:
            raise CoordinatorError(f"read-only adapter lost a read-only control: {provider}")
    return command


def _recorded_provider_command(command: Sequence[str]) -> tuple[str, ...]:
    """Return an auditable provider command without persisting its prompt."""
    recorded = list(command)
    try:
        prompt_index = recorded.index("-p") + 1
    except ValueError:
        return tuple(recorded)
    if prompt_index < len(recorded):
        recorded[prompt_index] = "<PROMPT_REDACTED>"
    return tuple(recorded)


def _prompt(model: str, category: str, prompt_file: Path | None) -> str:
    if prompt_file is not None:
        return prompt_file.read_text(encoding="utf-8")
    behavior = behavior_for(model, category)
    return (
        behavior.prompt
        + "\n\nCoordinator policy: do not commit, push, merge, deploy or alter main. "
        "Work only in the declared worktree. Return exact commands and results."
    )


def _run_judges(
    repo_root: Path,
    worktree: Path,
    manifest: TaskManifest,
    run_dir: Path,
    timeout_s: float,
) -> list[CommandResult]:
    results: list[CommandResult] = []
    for index, command in enumerate(manifest.judge, start=1):
        tokens = _command_tokens(command, worktree, repo_root)
        results.append(
            _run_command(
                tokens,
                label=f"judge-{index}",
                cwd=worktree,
                log_path=run_dir / f"judge-{index}.log",
                timeout_s=timeout_s,
                env=_project_environment(worktree),
            )
        )
    return results


def _write_report(
    run_dir: Path,
    *,
    manifest: TaskManifest,
    worktree: Path,
    model: str | None,
    category: str | None,
    provider: str | None,
    agent_result: CommandResult | None,
    judges: Sequence[CommandResult],
    scope: ScopeResult,
    reviewer: CommandResult | None,
    worktree_monitor: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    worktree_monitor = worktree_monitor or {
        "interval_s": 0.0,
        "before": {},
        "after": {},
        "changed_worktrees": {},
        "events": [],
        "reactions": [],
    }
    report: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_dir.name,
        "task_id": manifest.task_id,
        "phase": manifest.phase,
        "model": model,
        "category": category,
        "provider": provider,
        "branch": manifest.branch,
        "worktree": str(worktree),
        "agent": asdict(agent_result) if agent_result else None,
        "judges": [asdict(item) for item in judges],
        "reviewer": asdict(reviewer) if reviewer else None,
        "worktree_monitor": worktree_monitor,
        "scope": asdict(scope),
        "passed": bool(
            scope.allowed
            and (agent_result is None or agent_result.exit_code == 0)
            and all(item.exit_code == 0 and not item.timed_out for item in judges)
            and (reviewer is None or reviewer.exit_code == 0),
        ),
        "merge_authority": "none",
        "created_at_epoch": time.time(),
    }
    (run_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    changed_lines = [f"- `{path}`" for path in scope.changed] or ["- none"]
    monitor_lines = [f"- {path}" for path in worktree_monitor["changed_worktrees"]] or ["- none"]
    reaction_lines = [
        f"- `{item['agent']}` ({item['role']}): {item['action']} [{item['mode']}]"
        for item in worktree_monitor.get("reactions", [])
    ] or ["- none"]
    violation_lines = [f"- `{path}`" for path in scope.violations] or ["- none"]
    lines = [
        f"# Agent run {run_dir.name}",
        "",
        f"- Task: `{manifest.task_id}`",
        f"- Model: `{model or 'not launched'}`",
        f"- Category: `{category or 'not set'}`",
        f"- Provider: `{provider or 'not launched'}`",
        f"- Branch: `{manifest.branch}`",
        f"- Passed: `{report['passed']}`",
        f"- Merge authority: `{report['merge_authority']}`",
        "",
        "## Changed paths",
        *changed_lines,
        "",
        "## Scope violations",
        *violation_lines,
        "",
        "## Observed worktree changes",
        *monitor_lines,
        "",
        "## Role reactions (coordinator review required)",
        *reaction_lines,
        "",
        "## Judges",
    ]
    for result in judges:
        lines.append(f"- `{result.label}` exit={result.exit_code} time={result.duration_s}s log=`{result.log_path}`")
    (run_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def run(args: argparse.Namespace) -> int:
    repo_root = _repo_root()
    manifest_path = (repo_root / args.manifest).resolve()
    monitor_before = _snapshot_worktrees(repo_root)
    monitor_events: list[dict[str, Any]] = []
    monitor_reactions: list[dict[str, Any]] = []
    manifest = load_manifest(manifest_path)
    worktree = _prepare_worktree(repo_root, manifest) if args.create_worktree else resolve_worktree_path(repo_root, manifest.worktree_path)
    if not worktree.exists():
        raise CoordinatorError(f"worktree does not exist: {worktree}; use --create-worktree")

    run_id = f"{manifest.task_id}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    run_dir = repo_root / "build" / "agent_runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    monitor_state_path = run_dir / "worktree_state.json"
    _write_monitor_state(
        monitor_state_path,
        {
            "updated_at_epoch": time.time(),
            "phase": "initial",
            "worktrees": monitor_before,
            "events_seen": 0,
            "reactions": [],
        },
    )
    prompt_text = _prompt(args.model, args.category, Path(args.prompt_file) if args.prompt_file else None) if args.model else ""
    if prompt_text:
        prompt_text += (
            "\n\nCross-agent state is monitored automatically. Read this JSON before "
            "starting and between phases; it is updated while the agent runs: "
            + str(monitor_state_path)
            + "\nApply only the role reaction plan recorded there. Read-only reactions "
            "must not edit; the coordinator reviews every reaction before it is applied."
        )
    if prompt_text:
        (run_dir / "prompt.md").write_text(redact_text(prompt_text), encoding="utf-8")

    agent_result = None
    if args.provider:
        if not args.model or not args.category or not args.provider:
            raise CoordinatorError("--provider requires --model and --category")
        command = _provider_command(args.provider, prompt_text)
        agent_result = _run_command(
            command,
            label="agent",
            cwd=worktree,
            log_path=run_dir / "agent.log",
            timeout_s=args.timeout,
            env=_sanitized_environment(),
            monitor_repo_root=repo_root,
            monitor_interval_s=args.poll_interval,
            monitor_events=monitor_events,
            monitor_state_path=monitor_state_path,
            monitor_reactions=monitor_reactions,
            monitor_initial_snapshot=monitor_before,
            recorded_command=_recorded_provider_command(command),
        )

    scope = check_scope(worktree, manifest.base_branch, manifest.scope, repo_root)
    judges = _run_judges(repo_root, worktree, manifest, run_dir, args.timeout)
    reviewer = None
    if args.reviewer_provider:
        review_prompt = (
            "Read-only review. Do not edit, commit, push or merge. Review the current "
            f"worktree for task {manifest.task_id}. Check scope, tests, security and "
            "the declared Definition of Done. Return findings with severity and evidence."
        )
        reviewer_command = _provider_command(args.reviewer_provider, review_prompt, read_only=True)
        reviewer = _run_command(
            reviewer_command,
            label="reviewer",
            cwd=worktree,
            log_path=run_dir / "reviewer.log",
            timeout_s=args.timeout,
            env=_sanitized_environment(),
            monitor_repo_root=repo_root,
            monitor_interval_s=args.poll_interval,
            monitor_events=monitor_events,
            monitor_state_path=monitor_state_path,
            monitor_reactions=monitor_reactions,
            monitor_initial_snapshot=monitor_before,
            recorded_command=_recorded_provider_command(reviewer_command),
        )

    monitor_after = _snapshot_worktrees(repo_root)
    _add_committed_paths(monitor_before, monitor_after)
    monitor_reactions = reactions_for_snapshots(monitor_before, monitor_after)
    monitor_report = {
        "interval_s": args.poll_interval,
        "state_path": str(monitor_state_path),
        "before": monitor_before,
        "after": monitor_after,
        "changed_worktrees": _changed_worktrees(monitor_before, monitor_after),
        "events": monitor_events,
        "reactions": monitor_reactions,
    }
    _write_monitor_state(
        monitor_state_path,
        {
            "updated_at_epoch": time.time(),
            "phase": "final",
            "worktrees": monitor_after,
            "changed_worktrees": monitor_report["changed_worktrees"],
            "events_seen": len(monitor_events),
            "reactions": monitor_reactions,
        },
    )
    report = _write_report(
        run_dir,
        manifest=manifest,
        worktree=worktree,
        model=args.model,
        category=args.category,
        provider=args.provider if agent_result is not None else None,
        agent_result=agent_result,
        judges=judges,
        scope=scope,
        reviewer=reviewer,
        worktree_monitor=monitor_report,
    )
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    return 0 if report["passed"] else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="manifest path relative to repository")
    parser.add_argument("--model", help="registered model id, e.g. claude-core-implementer")
    parser.add_argument("--category", help="benchmark category A-I")
    parser.add_argument("--provider", help="safe provider adapter")
    parser.add_argument("--reviewer-provider", help="optional read-only reviewer adapter")
    parser.add_argument("--prompt-file", help="optional prompt file; otherwise use model_behavior.py")
    parser.add_argument("--create-worktree", action="store_true", help="create declared worktree if absent")
    parser.add_argument("--allow-agent", action="store_true", help="explicitly permit external provider execution")
    parser.add_argument("--timeout", type=float, default=1800.0, help="per-process timeout in seconds")
    parser.add_argument("--poll-interval", type=float, default=2.0, help="seconds between worktree snapshots; 0 disables live polling")
    args = parser.parse_args(argv)
    try:
        if args.provider and not args.allow_agent:
            raise CoordinatorError("--provider requires --allow-agent")
        if args.reviewer_provider and not args.allow_agent:
            raise CoordinatorError("--reviewer-provider requires --allow-agent")
        if args.allow_agent and not (args.provider or args.reviewer_provider):
            raise CoordinatorError("--allow-agent requires --provider or --reviewer-provider")
        return run(args)
    except (CoordinatorError, ManifestError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
