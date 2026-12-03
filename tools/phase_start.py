"""Prepare an isolated worktree from a Cartographia task manifest.

Default mode is read-only. ``--create-worktree`` performs one explicit
``git worktree add -b`` after validation. No agent process is started by this
tool: external models remain standby until their local surface is verified.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from task_manifest import ManifestError, TaskManifest, load_manifest, load_queue, resolve_worktree_path


def _git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo_root, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def _plan(repo_root: Path, manifest: TaskManifest) -> dict[str, object]:
    target = resolve_worktree_path(repo_root, manifest.worktree_path)
    base = _git(repo_root, "rev-parse", "--verify", manifest.base_branch)
    branch_exists = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{manifest.branch}"],
        cwd=repo_root, check=False,
    ).returncode == 0
    return {
        "task_id": manifest.task_id, "phase": manifest.phase, "title": manifest.title,
        "status": manifest.status,
        "ready_to_start": manifest.status == "ready" and not branch_exists and not target.exists(),
        "base_branch": manifest.base_branch, "base_commit": base, "branch": manifest.branch,
        "worktree": str(target), "branch_exists": branch_exists, "worktree_exists": target.exists(),
        "owner": manifest.owner, "agents": manifest.agents, "judges": list(manifest.judge),
        "scope": list(manifest.scope), "artifacts": list(manifest.artifacts),
    }


def _select_manifest(repo_root: Path, manifest_arg: str | None, queue_arg: str | None) -> Path:
    if manifest_arg:
        return (repo_root / manifest_arg).resolve()
    if not queue_arg:
        raise ManifestError("provide --manifest or --queue")
    queue_path = (repo_root / queue_arg).resolve()
    for candidate in load_queue(queue_path):
        if load_manifest(candidate).status == "ready":
            return candidate
    raise ManifestError("queue has no manifest with status=ready")


def _create(repo_root: Path, plan: dict[str, object]) -> None:
    if not plan["ready_to_start"]:
        raise ManifestError("manifest is not ready or its branch/worktree already exists")
    target = Path(str(plan["worktree"]))
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "worktree", "add", "-b", str(plan["branch"]), str(target), str(plan["base_branch"])],
        cwd=repo_root, check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", help="manifest path relative to the repository")
    parser.add_argument("--queue", help="queue path; selects the first ready manifest")
    parser.add_argument("--create-worktree", action="store_true", help="create the planned branch/worktree")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    try:
        repo_root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel"))
        manifest_path = _select_manifest(repo_root, args.manifest, args.queue)
        manifest = load_manifest(manifest_path)
        plan = _plan(repo_root, manifest)
        if args.create_worktree:
            _create(repo_root, plan)
            plan["created"] = True
        else:
            plan["created"] = False
        if args.format == "markdown":
            print(f"# {plan['task_id']}\n")
            print(f"- Estado: `{plan['status']}`")
            print(f"- Listo: `{plan['ready_to_start']}`")
            print(f"- Rama: `{plan['branch']}`")
            print(f"- Worktree: `{plan['worktree']}`")
            print("- Jueces:")
            for judge in plan["judges"]:
                print(f"  - `{judge}`")
        else:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    except (ManifestError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
