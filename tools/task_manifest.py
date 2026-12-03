"""Validate machine-readable task manifests used by the phase launcher."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ManifestError(ValueError):
    """Raised when a task manifest is incomplete or unsafe."""


_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_STATUSES = {"standby", "ready", "in_progress", "blocked", "done"}
_REQUIRED = {
    "schema_version", "task_id", "phase", "title", "owner", "base_branch",
    "branch", "worktree", "scope", "judge", "artifacts", "status",
}


@dataclass(frozen=True)
class TaskManifest:
    schema_version: int
    task_id: str
    phase: str
    title: str
    owner: str
    base_branch: str
    branch: str
    worktree_path: str
    scope: tuple[str, ...]
    judge: tuple[str, ...]
    artifacts: tuple[str, ...]
    status: str
    agents: dict[str, str]


def _non_empty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f"{field} must be a non-empty string")
    return value.strip()


def _string_list(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ManifestError(f"{field} must be a non-empty JSON list")
    return tuple(_non_empty_string(item, f"{field}[]") for item in value)


def validate_manifest(data: Any) -> TaskManifest:
    """Validate *data* and return an immutable normalized manifest."""
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be a JSON object")
    missing = sorted(_REQUIRED - data.keys())
    if missing:
        raise ManifestError(f"missing required fields: {', '.join(missing)}")
    if data["schema_version"] != 1:
        raise ManifestError("schema_version must be 1")
    task_id = _non_empty_string(data["task_id"], "task_id")
    phase = _non_empty_string(data["phase"], "phase")
    title = _non_empty_string(data["title"], "title")
    owner = _non_empty_string(data["owner"], "owner")
    base_branch = _non_empty_string(data["base_branch"], "base_branch")
    branch = _non_empty_string(data["branch"], "branch")
    if not _BRANCH_RE.fullmatch(branch) or ".." in branch:
        raise ManifestError("branch contains unsafe characters")
    if not isinstance(data["worktree"], dict):
        raise ManifestError("worktree must be a JSON object")
    worktree_path = _non_empty_string(data["worktree"].get("path"), "worktree.path")
    path = Path(worktree_path)
    if path.is_absolute() or ".." not in path.parts:
        raise ManifestError("worktree.path must be a relative sibling path")
    status = _non_empty_string(data["status"], "status")
    if status not in _STATUSES:
        raise ManifestError(f"status must be one of: {', '.join(sorted(_STATUSES))}")
    agents = data.get("agents", {})
    if not isinstance(agents, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) or not value.strip()
        for key, value in agents.items()
    ):
        raise ManifestError("agents must map names to non-empty status strings")
    return TaskManifest(
        schema_version=1, task_id=task_id, phase=phase, title=title, owner=owner,
        base_branch=base_branch, branch=branch, worktree_path=worktree_path,
        scope=_string_list(data["scope"], "scope"),
        judge=_string_list(data["judge"], "judge"),
        artifacts=_string_list(data["artifacts"], "artifacts"), status=status,
        agents={str(key): str(value).strip() for key, value in agents.items()},
    )


def load_manifest(path: Path) -> TaskManifest:
    """Load and validate a UTF-8 JSON manifest."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"cannot read manifest {path}: {exc}") from exc
    return validate_manifest(data)


def load_queue(path: Path) -> tuple[Path, ...]:
    """Return queue entries, rejecting paths that escape the queue directory."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"cannot read queue {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ManifestError("queue schema_version must be 1")
    entries = data.get("manifests")
    if not isinstance(entries, list) or not entries:
        raise ManifestError("queue.manifests must be a non-empty JSON list")
    root = path.parent.resolve()
    result: list[Path] = []
    for entry in entries:
        relative = _non_empty_string(entry, "queue.manifests[]")
        candidate = (root / relative).resolve()
        if candidate.parent != root:
            raise ManifestError("queue manifest must remain beside queue.json")
        result.append(candidate)
    return tuple(result)


def resolve_worktree_path(repo_root: Path, relative_path: str) -> Path:
    """Resolve a worktree path while keeping it in the repository's parent."""
    root = repo_root.resolve()
    target = (root / relative_path).resolve()
    if target == root or target.parent.parent != root.parent:
        raise ManifestError("worktree path must be a direct child of a sibling directory")
    return target
