import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from agent_reactions import (  # noqa: E402
    BLOCKED_ACTIONS,
    DEFAULT_AGENT_ROLES,
    domains_for_path,
    reactions_for_snapshots,
)


class AgentReactionTests(unittest.TestCase):
    def test_path_domains_are_deterministic(self):
        self.assertEqual(domains_for_path(".github/workflows/ci.yml"), ("security",))
        self.assertEqual(domains_for_path("src/cartographia/core.py"), ("core",))
        self.assertEqual(domains_for_path("docs/ROADMAP.md"), ("architecture",))

    def test_agent_permission_surface_is_a_security_domain(self):
        """Antes caia en `unknown` y no generaba reaccion (auditoria ADR-0014)."""
        for path in (
            ".claude/settings.json", ".claude/agents/core-implementer.md", "CLAUDE.md",
            "AGENTS.md", "tools/model_behavior.py", "tools/session_check.py",
            "tools/guard_writer.py", "tools/agent_reactions.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(domains_for_path(path), ("security",))

    def test_default_roles_are_all_claude(self):
        self.assertTrue(all(name.startswith("claude-") or name == "devsecops-guardian"
                            for name in DEFAULT_AGENT_ROLES))
        self.assertEqual(DEFAULT_AGENT_ROLES["claude-quality-reviewer"], "reviewer")

    def test_blocked_actions_stay_complete(self):
        self.assertEqual(
            set(BLOCKED_ACTIONS), {"merge", "push_main", "deploy", "execute_untrusted_dcc"}
        )

    def test_security_change_routes_to_writer_architect_and_devsecops(self):
        before = {"peer": {"branch": "claude/peer", "status": ()}}
        after = {"peer": {"branch": "claude/peer", "status": (".github/workflows/ci.yml",)}}

        reactions = reactions_for_snapshots(before, after)
        agents = {item["agent"] for item in reactions}
        self.assertTrue({"claude-core-implementer", "claude-code-opus", "devsecops-guardian"} <= agents)
        self.assertTrue(all(item["requires_coordinator_review"] for item in reactions))
        self.assertTrue(all(item["blocked_actions"] == list(BLOCKED_ACTIONS) for item in reactions))

        read_only = [item for item in reactions if item["agent"] == "claude-code-opus"]
        self.assertEqual(read_only[0]["mode"], "read_only")

    def test_core_change_has_worker_validation_and_architecture_review(self):
        before = {"peer": {"branch": "claude/peer", "status": ()}}
        after = {"peer": {"branch": "claude/peer", "status": ("src/new.py",)}}

        reactions = reactions_for_snapshots(before, after)
        by_agent = {item["agent"]: item for item in reactions}
        self.assertEqual(by_agent["claude-dcc-specialist"]["role"], "worker")
        self.assertEqual(by_agent["claude-code-opus"]["mode"], "read_only")
        self.assertIn("tests", by_agent["claude-core-implementer"]["action"])

    def test_no_reaction_for_unchanged_snapshot(self):
        snapshot = {"peer": {"branch": "claude/peer", "status": ("src/new.py",)}}
        self.assertEqual(reactions_for_snapshots(snapshot, snapshot), [])

    def test_clean_commit_still_routes_reactions(self):
        before = {"peer": {"branch": "claude/peer", "head": "a", "status": ()}}
        after = {
            "peer": {
                "branch": "claude/peer",
                "head": "b",
                "status": (),
                "committed_paths": ("src/committed.py",),
            }
        }
        reactions = reactions_for_snapshots(before, after)
        self.assertTrue(reactions)
        self.assertTrue(all("src/committed.py" in item["changed_paths"] for item in reactions))


if __name__ == "__main__":
    unittest.main()
