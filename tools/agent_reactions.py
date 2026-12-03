"""Role-aware reactions to changes observed in linked agent worktrees.

This module plans reactions only.  It never launches a provider, merges, pushes,
deploys, or executes DCC code.  The coordinator records the plan as auditable
evidence and reviews each reaction before applying it.  ``merge`` in
``BLOCKED_ACTIONS`` means "a reaction never merges"; integration still happens
through the CI gate (ADR-0006), armed by the coordinator on the single PR.
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Any


DEFAULT_AGENT_ROLES: dict[str, str] = {
    "claude-core-implementer": "writer",
    "claude-studio-implementer": "writer",
    "claude-dcc-specialist": "worker",
    "claude-code-opus": "architect",
    "devsecops-guardian": "devsecops",
    "claude-quality-reviewer": "reviewer",
}

PATH_DOMAINS: dict[str, str] = {
    ".github/": "security",
    ".agents/": "security",
    "requirements": "security",
    "pyproject.toml": "security",
    ".claude/": "security",
    "CLAUDE.md": "security",
    "AGENTS.md": "security",
    "tools/agent_coordinator.py": "security",
    "tools/agent_reactions.py": "security",
    "tools/model_behavior.py": "security",
    "tools/session_check.py": "security",
    "tools/guard_writer.py": "security",
    "tools/agent_frontmatter.py": "security",
    "tests/test_devsecops_assignment.py": "security",
    "tests/test_ci_workflow_integrity.py": "security",
    "tests/test_claude_only_flow.py": "security",
    "tests/test_guard_writer.py": "security",
    "src/": "core",
    "tests/": "core",
    "orchestrator/": "core",
    "recipes/": "core",
    "blender/": "dcc",
    "houdini/": "dcc",
    "unreal/": "dcc",
    "assets/": "dcc",
    "samples/generated/": "dcc",
    "docs/": "architecture",
}

ROLE_ACTIONS: dict[str, dict[str, str]] = {
    "writer": {
        "core": "run core tests and scope checks",
        "dcc": "run DCC and trimesh validation",
        "architecture": "review impact and update handoff",
        "security": "pause and request DevSecOps review",
    },
    "worker": {
        "core": "validate the declared worker output only",
        "dcc": "run the declared DCC and geometry judge",
        "architecture": "return findings without editing another worktree",
        "security": "stop and request a security review",
    },
    "architect": {
        "core": "perform a read-only architecture impact review",
        "dcc": "review DCC implications; require local verification",
        "architecture": "review contracts and integration impact",
        "security": "review threat and permission impact",
    },
    "devsecops": {
        "security": "audit the change read-only and list the security, dependency and workflow judges the coordinator or CI must run",
    },
    "reviewer": {
        "core": "perform a read-only review",
        "dcc": "perform a read-only geometry review",
        "architecture": "perform a read-only contract review",
        "security": "perform a read-only security review",
    },
}

BLOCKED_ACTIONS: tuple[str, ...] = (
    "merge",
    "push_main",
    "deploy",
    "execute_untrusted_dcc",
)


def domains_for_path(path: str) -> tuple[str, ...]:
    """Classify a repository path into one or more policy domains."""
    normalized = str(PurePosixPath(path.replace("\\", "/")))
    domains = {
        domain
        for prefix, domain in PATH_DOMAINS.items()
        if normalized == prefix.rstrip("/") or normalized.startswith(prefix)
    }
    return tuple(sorted(domains or {"unknown"}))


def _status_tuple(snapshot: Mapping[str, Any] | None) -> tuple[str, ...]:
    if not snapshot:
        return ()
    return tuple(snapshot.get("status", ()))


def _committed_paths(snapshot: Mapping[str, Any] | None) -> tuple[str, ...]:
    if not snapshot:
        return ()
    return tuple(snapshot.get("committed_paths", ()))


def reactions_for_snapshots(
    before: Mapping[str, Mapping[str, Any]],
    after: Mapping[str, Mapping[str, Any]],
    agent_roles: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic reactions, reviewed by the coordinator, for new paths."""
    roles = dict(agent_roles or DEFAULT_AGENT_ROLES)
    reactions: list[dict[str, Any]] = []
    for worktree in sorted(set(before) | set(after)):
        old_paths = set(_status_tuple(before.get(worktree)))
        new_paths = set(_status_tuple(after.get(worktree)))
        changed_paths = tuple(
            sorted((new_paths - old_paths) | set(_committed_paths(after.get(worktree))))
        )
        if not changed_paths:
            continue
        domains = tuple(sorted({domain for path in changed_paths for domain in domains_for_path(path)}))
        for agent, role in sorted(roles.items()):
            for domain in domains:
                action = ROLE_ACTIONS.get(role, {}).get(domain)
                if action is None:
                    continue
                mode = "read_only" if role in {"architect", "reviewer"} else "gated_action"
                reactions.append(
                    {
                        "agent": agent,
                        "role": role,
                        "worktree": worktree,
                        "changed_paths": list(changed_paths),
                        "domains": list(domains),
                        "action": action,
                        "mode": mode,
                        "requires_coordinator_review": True,
                        "blocked_actions": list(BLOCKED_ACTIONS),
                    }
                )
    return reactions
