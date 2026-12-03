"""PreToolUse guard for Claude writer subagents (ADR-0014).

Claude Code runs this script before every ``Edit``/``Write``/``Bash`` call of a
writer subagent (see the ``hooks`` block of ``.claude/agents/*-implementer.md``).
It reads the hook payload as JSON on stdin and exits ``2`` with a reason on
stderr to block the call, or ``0`` to let it through.  It fails closed: an
unreadable payload blocks.

What it enforces, because a prompt alone is not a control when the CI is the
only gate (ADR-0006):

* the writer works in a *linked* git worktree, never in the main checkout;
* it cannot touch the permission/CI/gate surface (``.claude/``, ``.github/``,
  ``.agents/``, ``tools/model_behavior.py``, this file, the invariant tests...);
* its shell is an allow-list of local, non-publishing commands: no push, no
  ``gh``, no ``git config``/``remote``, no network, no redirections, no
  expansions, nothing that points at secret-shaped paths.

Honest limit: this is a guardrail against mistakes and straightforward prompt
injection, not a sandbox.  A writer may run ``python`` on a script it wrote, and
that script can do anything the user's account can do.  The residual risk is
tracked in ADR-0014; the CI and the coordinator's review remain the judges.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

# Paths (relative to the worktree root, lowercase, forward slashes) a writer can
# never modify.  A trailing "/" means "everything below".
BLOCKED_PATHS: tuple[str, ...] = (
    ".git/",
    ".claude/",
    ".github/",
    ".agents/",
    "agents.md",
    "claude.md",
    "tools/model_behavior.py",
    "tools/agent_coordinator.py",
    "tools/agent_reactions.py",
    "tools/agent_compensate.py",
    "tools/session_check.py",
    "tools/guard_writer.py",
    "tools/agent_frontmatter.py",
    "tools/hooks/",
    "tools/task_manifest.py",
    "tools/phase_start.py",
    "tools/task_claim.py",
    "tools/agents_check.py",
    "pyproject.toml",
    ".gitignore",
    "tests/__init__.py",
    "tests/conftest.py",
    "tests/tools/",
    "tests/test_devsecops_assignment.py",
    "tests/test_ci_workflow_integrity.py",
    "tests/test_claude_only_flow.py",
    "tests/test_guard_writer.py",
)
BLOCKED_PREFIXES: tuple[str, ...] = ("requirements",)
SECRET_SHAPED = re.compile(
    r"(^|[\\/:=])(\.env(\.|$)|secrets([\\/]|$)|id_rsa|\.ssh([\\/]|$)|\.aws([\\/]|$)"
    r"|\.netrc$|\.npmrc$|\.pypirc$|\.config[\\/]gh([\\/]|$))|\.(pem|key|p12|pfx)$",
    re.I,
)
# Characters the real shell (or git pathspec magic) would expand into paths the
# guard never sees: ``cat t*ols/model_behavior.py``, ``~/.aws``, ``:(top)x``.
EXPANDING = re.compile(r"[*?\[\]{}]|^~|^:")

WRITE_TOOLS = {"edit", "write", "multiedit", "notebookedit"}

READ_ONLY_COMMANDS = {"ls", "pwd", "echo", "cat", "head", "tail", "wc"}
GIT_SUBCOMMANDS = {"status", "diff", "log", "show", "add", "commit", "rev-parse", "ls-files", "blame", "rm", "mv"}
GIT_FORBIDDEN_FLAGS = {"-f", "--force", "--no-verify", "-n", "--no-gpg-sign", "--amend-author"}
GIT_STAGING = {"add", "rm", "mv"}
WRITING_FLAGS = {"-o", "--output-file", "--cache-dir", "--junitxml", "--basetemp", "--log-file"}
# Flags that make the tool read its arguments or configuration from a file the
# guard cannot inspect (``git add --pathspec-from-file=x``, ``ruff --config x``).
INDIRECT_FLAGS = {"--file", "-F", "--pathspec-from-file", "--config", "--exclude-from", "-p"}
PYTHON_MODULES = {"unittest", "compileall", "ruff", "pytest"}
OPERATORS = {"&&", "||", ";", "|", "&", "\n"}


class Blocked(Exception):
    """Raised with the human-readable reason a call is refused."""


def _norm(path: str) -> str:
    return path.replace("\\", "/")


def git_context(cwd: str) -> tuple[Path, bool]:
    """Return ``(worktree root, is_linked_worktree)`` for *cwd*."""
    def run(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()

    root = Path(run("rev-parse", "--show-toplevel")).resolve()
    git_dir = Path(run("rev-parse", "--absolute-git-dir")).resolve()
    common = Path(run("rev-parse", "--git-common-dir"))
    common = (Path(cwd) / common).resolve() if not common.is_absolute() else common.resolve()
    return root, git_dir != common


def _relative_to_root(path: Path, root: Path) -> str:
    try:
        return PurePosixPath(*path.resolve().relative_to(root).parts).as_posix().lower()
    except ValueError as exc:
        raise Blocked(f"path is outside the task worktree: {path}") from exc


def check_path(raw: str, cwd: Path, root: Path) -> None:
    candidate = Path(raw) if Path(raw).is_absolute() else cwd / raw
    if SECRET_SHAPED.search(_norm(raw)):
        raise Blocked(f"secret-shaped path: {raw}")
    relative = _relative_to_root(candidate, root)
    for blocked in BLOCKED_PATHS:
        if relative == blocked.rstrip("/") or (blocked.endswith("/") and relative.startswith(blocked)):
            raise Blocked(f"writers may not modify {blocked} (permission/CI/gate surface)")
    if any(relative.startswith(prefix) and "/" not in relative for prefix in BLOCKED_PREFIXES):
        raise Blocked(f"writers may not modify dependency pins: {relative}")


def _simple_commands(command: str) -> list[list[str]]:
    lexer = shlex.shlex(_norm(command), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError as exc:
        raise Blocked(f"cannot parse shell command: {exc}") from exc
    commands: list[list[str]] = [[]]
    for token in tokens:
        if token in OPERATORS:
            commands.append([])
        elif set(token) <= set("<>()&|;"):
            raise Blocked(f"shell operator not allowed for writers: {token}")
        else:
            commands[-1].append(token)
    return [c for c in commands if c]


def _is_python(name: str) -> bool:
    return PurePosixPath(_norm(name)).name.lower() in {"python", "python.exe", "python3", "py", "py.exe"}


def check_bash(command: str, cwd: Path, root: Path) -> None:
    if "\n" in command.strip():
        raise Blocked("multi-line shell commands are not allowed for writers")
    if "$" in command or "`" in command:
        raise Blocked("shell expansion is not allowed for writers")
    for tokens in _simple_commands(command):
        head, args = tokens[0], tokens[1:]
        if "=" in head and not head.startswith(("-", "/")):
            raise Blocked("environment assignments before a command are not allowed")
        for arg in args:
            if SECRET_SHAPED.search(arg):
                raise Blocked(f"secret-shaped argument: {arg}")
        name = PurePosixPath(_norm(head)).name.lower()
        if name == "git":
            _check_git(args)
        elif _is_python(head):
            _check_python(args)
        elif name in {"ruff", "ruff.exe"}:
            pass
        elif name in READ_ONLY_COMMANDS:
            pass
        else:
            raise Blocked(f"command not in the writer allow-list: {head}")
        _check_arguments(name, head, args, cwd, root)


def _check_arguments(name: str, head: str, args: list[str], cwd: Path, root: Path) -> None:
    """Every positional argument must stay inside the worktree and off the blocked set."""
    if name == "echo":
        return
    skip_next = False
    for index, arg in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if arg in {"-m", "--message"}:
            skip_next = True  # commit message text, not a path
            continue
        if arg.startswith("-"):
            _check_flag(arg, name, cwd, root)
            continue
        if EXPANDING.search(arg) and not (index == 0 and name == "git"):
            raise Blocked(f"glob, brace, home or pathspec-magic argument is not allowed for writers: {arg}")
        if index == 0 and name == "git":
            continue  # the subcommand, already checked against the allow-list
        if index == 1 and _is_python(head) and args[0] == "-m":
            continue  # module name, already checked against the allow-list
        check_path(arg, cwd, root)
        if name == "git" and args[0] in GIT_STAGING:
            _check_not_ancestor_of_protected(arg, cwd, root)


def _check_flag(arg: str, name: str, cwd: Path, root: Path) -> None:
    """Flags can carry a path (``--output=x``) or write somewhere on their own."""
    flag, _, value = arg.partition("=")
    if flag in WRITING_FLAGS or (flag.startswith("--output") and flag != "--output-format"):
        raise Blocked(f"flag {flag} writes to a path chosen by the caller and is not allowed for writers")
    if flag in INDIRECT_FLAGS and not (flag == "-p" and name == "git"):
        # ``git log -p`` only prints a patch; everywhere else -p loads a plugin.
        raise Blocked(f"flag {flag} reads arguments or configuration from a file and is not allowed for writers")
    if value:
        if EXPANDING.search(value):
            raise Blocked(f"glob, brace, home or pathspec-magic value is not allowed for writers: {arg}")
        if SECRET_SHAPED.search(_norm(value)):
            raise Blocked(f"secret-shaped value: {arg}")
        if "/" in value or "\\" in value or value.startswith("."):
            check_path(value, cwd, root)


def _check_not_ancestor_of_protected(arg: str, cwd: Path, root: Path) -> None:
    """``git add tools`` would stage ``tools/model_behavior.py`` if it changed by other means."""
    candidate = Path(arg) if Path(arg).is_absolute() else cwd / arg
    relative = _relative_to_root(candidate, root)
    prefix = "" if relative in {"", "."} else relative + "/"
    for blocked in BLOCKED_PATHS:
        if blocked.startswith(prefix) and blocked.rstrip("/") != relative:
            raise Blocked(
                f"{arg} contains protected paths ({blocked}); name the files you changed explicitly"
            )


def _check_git(args: list[str]) -> None:
    if not args or args[0].startswith("-"):
        raise Blocked("git global options (-c, -C, --git-dir...) are not allowed for writers")
    sub = args[0]
    if sub not in GIT_SUBCOMMANDS:
        raise Blocked(f"git {sub} is not allowed for writers (push, config, remote, branch and reset belong to the coordinator)")
    for arg in args[1:]:
        if sub in GIT_STAGING and arg in {".", "./", "*", "-A", "--all", "-u", "--update"}:
            raise Blocked(f"git {sub} {arg} stages everything; name the files you changed explicitly")
        if (sub == "commit" and re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", arg)) or (sub == "commit" and arg == "--all"):
            raise Blocked("git commit -a stages everything; use git add <files> and git commit")
        if sub == "log" and arg == "-n":
            continue  # `git log -n 5` limits output; it is not --no-verify
        short_cluster = re.fullmatch(r"-[a-zA-Z]*[fn][a-zA-Z]*", arg)
        if arg in GIT_FORBIDDEN_FLAGS or (short_cluster and sub != "log"):
            raise Blocked(f"git {sub} {arg} is not allowed for writers")


def _check_python(args: list[str]) -> None:
    if not args:
        raise Blocked("interactive python is not allowed for writers")
    if args[0] in {"-c", "-"}:
        raise Blocked("python -c / stdin is not allowed for writers")
    if args[0] == "-m":
        if len(args) < 2 or args[1] not in PYTHON_MODULES:
            raise Blocked(f"python -m {args[1] if len(args) > 1 else ''} is not allowed for writers")
        return
    if args[0].startswith("-"):
        raise Blocked(f"python option {args[0]} is not allowed for writers")


def decide(payload: dict[str, Any], *, root: Path | None = None, linked: bool | None = None) -> None:
    """Raise :class:`Blocked` when the call must not run."""
    tool = str(payload.get("tool_name", "")).lower()
    cwd = Path(str(payload.get("cwd") or os.getcwd()))
    if root is None or linked is None:
        try:
            root, linked = git_context(str(cwd))
        except (OSError, subprocess.CalledProcessError) as exc:
            raise Blocked(f"cannot resolve the task worktree: {exc}") from exc
    if not linked:
        raise Blocked("writers must run in a linked git worktree, not in the main checkout")
    cwd = cwd.resolve()
    tool_input = payload.get("tool_input") or {}
    if tool in WRITE_TOOLS:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not target:
            raise Blocked("write call without a file path")
        check_path(str(target), cwd, root)
    elif tool == "bash":
        command = tool_input.get("command")
        if not isinstance(command, str) or not command.strip():
            raise Blocked("empty shell command")
        check_bash(command, cwd, root)
    # Read-only tools (Read/Grep/Glob) are not this guard's business.


def protected_changes(paths: list[str]) -> list[str]:
    """Return the paths among *paths* a writer was never allowed to modify.

    Same list the hook enforces, applied after the fact to a writer's commits so
    the coordinator does not depend on the hook having fired (ADR-0014).
    """
    found = []
    for raw in paths:
        relative = _norm(raw).strip().lower()
        if not relative:
            continue
        hit = (
            SECRET_SHAPED.search(relative)
            or any(
                relative == blocked.rstrip("/") or (blocked.endswith("/") and relative.startswith(blocked))
                for blocked in BLOCKED_PATHS
            )
            or ("/" not in relative and relative.startswith(BLOCKED_PREFIXES))
        )
        if hit:
            found.append(raw)
    return found


def audit_diff(base: str, cwd: str = ".") -> int:
    """``--audit-diff BASE``: exit 1 when ``BASE...HEAD`` touches the protected surface."""
    out = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=cwd, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    bad = protected_changes(out)
    for path in bad:
        print(f"guard_writer: protected path changed: {path}", file=sys.stderr)
    return 1 if bad else 0


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--audit-diff":
        try:
            return audit_diff(sys.argv[2])
        except Exception as exc:  # noqa: BLE001 - an audit that cannot run must not pass
            print(f"guard_writer: audit failed - {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("payload is not an object")
        decide(payload)
    except Blocked as exc:
        print(f"guard_writer: blocked - {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - any unexpected failure must block, never allow
        print(f"guard_writer: blocked (fail closed) - {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
