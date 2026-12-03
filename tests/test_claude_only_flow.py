"""Invariantes del equipo exclusivamente Claude (ADR-0014).

No comprueban prosa: comprueban lo que aplica la politica. Si alguien concede
escritura al revisor, quita el hook de un escritor, reabre un proveedor retirado
o debilita el deny-list, el gate se pone rojo. El job `gate` exige este modulo
por nombre (`tools/session_check.py`), asi que borrarlo tambien lo pone rojo.

Los nombres permitidos estan fijados AQUI, no leidos de `queue.json`: el mismo PR
que edite la cola no puede ampliar su propia lista.
"""
from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import unittest
from pathlib import Path

from tools.agent_frontmatter import FrontmatterError, parse_frontmatter, tool_set
from tools.model_behavior import CATEGORIES, MODEL_REGISTRY, SUBAGENT_WRITERS, behavior_for
from tools.task_manifest import load_manifest

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / ".claude" / "agents"

ALLOWED_OWNERS = frozenset(
    {
        "claude-coordinator",
        "claude-core-implementer",
        "claude-studio-implementer",
        "claude-dcc-specialist",
        "claude-quality-reviewer",
        "devsecops-guardian",
    }
)
WRITER_FILES = {
    "core-implementer": "claude-core-implementer",
    "studio-implementer": "claude-studio-implementer",
    "dcc-specialist": "claude-dcc-specialist",
}
READ_ONLY_FILES = ("quality-reviewer", "devsecops-guardian")
EXPECTED_AGENT_FILES = set(WRITER_FILES) | set(READ_ONLY_FILES)


def _profile(name: str) -> dict[str, str]:
    return parse_frontmatter((AGENTS / f"{name}.md").read_text(encoding="utf-8"))


class AgentProfileTests(unittest.TestCase):
    def test_exactly_the_expected_profiles_exist(self) -> None:
        found = {path.stem for path in AGENTS.glob("*.md")}
        self.assertEqual(found, EXPECTED_AGENT_FILES)

    def test_writers_have_bounded_tools_and_the_guard_hook(self) -> None:
        for name in WRITER_FILES:
            with self.subTest(agent=name):
                fields = _profile(name)
                self.assertEqual(fields["name"], name)
                self.assertEqual(
                    tool_set(fields["tools"]), {"Read", "Grep", "Glob", "Edit", "Write", "Bash"}
                )
                denied = tool_set(fields["disallowedTools"])
                for tool in ("NotebookEdit", "WebFetch", "WebSearch", "Agent"):
                    self.assertIn(tool, denied)
                self.assertIn(fields["permissionMode"], {"default", "dontAsk"})
                self.assertEqual(fields["isolation"], "worktree")
                self.assertIn("tools/guard_writer.py", fields["hooks"])
                self.assertIn("PreToolUse", fields["hooks"])
                for matched in ("Edit", "Write", "Bash"):
                    self.assertIn(matched, fields["hooks"])

    def test_writer_hooks_block_is_exactly_the_canonical_one(self) -> None:
        """Un segundo hook (p. ej. `|| true`) o un matcher recortado desactivaria el guard."""
        command = (
            '"\\"$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe\\" '
            '\\"$CLAUDE_PROJECT_DIR/tools/guard_writer.py\\""'
        )
        expected = [
            "hooks:",
            "  PreToolUse:",
            '    - matcher: "Edit|Write|MultiEdit|NotebookEdit|Bash"',
            "      hooks:",
            "        - type: command",
            "          command: " + command,
        ]
        for name in WRITER_FILES:
            lines = (AGENTS / f"{name}.md").read_text(encoding="utf-8").splitlines()
            closing = lines.index("---", 1)  # end of the frontmatter
            block = [line.rstrip() for line in lines[lines.index("hooks:"):closing]]
            with self.subTest(agent=name):
                self.assertEqual(block, expected)

    def test_hook_interpreter_blocks_on_empty_payload(self) -> None:
        """Si el interprete del hook no existe, el hook falla ABIERTO (exit != 2).

        Solo se puede comprobar donde existe el venv de Windows; en CI se omite.
        """
        python = ROOT / ".venv" / "Scripts" / "python.exe"
        if not python.exists():
            self.skipTest("no hay .venv de Windows en este entorno")
        result = subprocess.run(
            [str(python), str(ROOT / "tools" / "guard_writer.py")],
            input="{}", text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 2, result.stderr)

    def test_no_writer_can_bypass_its_permission_model(self) -> None:
        for name in WRITER_FILES:
            with self.subTest(agent=name):
                text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
                for forbidden in ("bypassPermissions", "acceptEdits", "mcpServers", "--dangerously"):
                    self.assertNotIn(forbidden, text)

    def test_read_only_profiles_stay_read_only(self) -> None:
        for name in READ_ONLY_FILES:
            with self.subTest(agent=name):
                fields = _profile(name)
                self.assertEqual(tool_set(fields["tools"]), {"Read", "Grep", "Glob"})
                denied = tool_set(fields["disallowedTools"])
                for tool in ("Write", "Edit", "NotebookEdit", "Bash"):
                    self.assertIn(tool, denied)
                self.assertEqual(fields["permissionMode"], "plan")
                self.assertNotIn("hooks", fields)

    def test_reviewer_does_not_claim_to_be_another_provider(self) -> None:
        body = (AGENTS / "quality-reviewer.md").read_text(encoding="utf-8").lower()
        self.assertIn("misma familia", body)
        self.assertIn("no los sustituye", body)

    def test_strict_parser_rejects_the_manipulations_the_old_one_missed(self) -> None:
        good = "---\nname: x\ntools: Read\n---\nbody\n"
        self.assertEqual(parse_frontmatter(good)["tools"], "Read")
        for label, text in {
            "indented override": "---\nname: x\ntools: Read\n  tools: Read, Bash\n---\n",
            "duplicate key": "---\nname: x\ntools: Read\ntools: Read, Bash\n---\n",
            "unknown key": "---\nname: x\ntools: Read\nmcpServers: railway\n---\n",
            "missing tools": "---\nname: x\n---\n",
            "unclosed": "---\nname: x\ntools: Read\n",
            "no frontmatter": "name: x\n",
        }.items():
            with self.subTest(case=label):
                with self.assertRaises(FrontmatterError):
                    parse_frontmatter(text)


class RetirementTests(unittest.TestCase):
    def test_every_non_anthropic_profile_is_retired_and_inert(self) -> None:
        for model_id, profile in MODEL_REGISTRY.items():
            if profile.provider == "Anthropic":
                continue
            with self.subTest(model=model_id):
                self.assertEqual(profile.status, "retired")
                for category in CATEGORIES:
                    behavior = behavior_for(model_id, category)
                    self.assertFalse(behavior.can_execute)
                    self.assertEqual(behavior.start_commands, ())

    def test_only_the_expected_profiles_can_execute_anything(self) -> None:
        """Ningun perfil fuera del equipo (nube, movil, candidatos) obtiene ejecucion."""
        allowed = {
            "claude-coordinator", "claude-core-implementer", "claude-studio-implementer",
        }
        for model_id in MODEL_REGISTRY:
            executes = any(behavior_for(model_id, c).can_execute for c in CATEGORIES)
            with self.subTest(model=model_id):
                if model_id in allowed:
                    self.assertTrue(executes)
                else:
                    self.assertFalse(executes)

    def test_subagent_writers_match_the_profile_files(self) -> None:
        self.assertEqual(SUBAGENT_WRITERS, frozenset(WRITER_FILES.values()))

    def test_active_profiles_are_registered_with_the_right_status(self) -> None:
        expected = {
            "claude-coordinator": "online",
            "claude-core-implementer": "online",
            "claude-studio-implementer": "online",
            "claude-dcc-specialist": "standby",
            "claude-quality-reviewer": "online_readonly",
            "claude-devsecops": "online_readonly",
        }
        for model_id, status in expected.items():
            with self.subTest(model=model_id):
                self.assertEqual(MODEL_REGISTRY[model_id].status, status)

    def test_dcc_specialist_stays_standby_until_dcc_is_verified(self) -> None:
        """Pasarlo a `online` exige evidencia DCC ejecutada, no editar el registro."""
        for category in CATEGORIES:
            behavior = behavior_for("claude-dcc-specialist", category)
            self.assertFalse(behavior.can_execute)
            self.assertEqual(behavior.role, "standby_pending")


class QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.queue = json.loads((ROOT / ".agents" / "tasks" / "queue.json").read_text(encoding="utf-8"))

    def test_team_block_matches_the_pinned_roster(self) -> None:
        team = self.queue["team"]
        self.assertEqual(team["coordinator"], "claude-coordinator")
        self.assertLessEqual(team["max_concurrent_writers"], 2)
        self.assertEqual(set(team["writers"]), {w for w in ALLOWED_OWNERS if w.endswith(("implementer", "specialist"))})
        self.assertFalse(set(team["writers"]) & set(team["readers"]))

    def test_retired_providers_are_declared_and_not_active(self) -> None:
        retired = set(self.queue["retired_providers"]["profiles"])
        self.assertIn("sol-5.6", retired)
        self.assertIn("grok-build-cli", retired)
        for model_id in retired:
            with self.subTest(model=model_id):
                self.assertEqual(MODEL_REGISTRY[model_id].status, "retired")

    def test_unfinished_tasks_depend_only_on_claude(self) -> None:
        """Las tareas `done` conservan su dueño original como evidencia historica."""
        base = ROOT / ".agents" / "tasks"
        for name in self.queue["manifests"]:
            manifest = load_manifest(base / name)
            if manifest.status == "done":
                continue
            with self.subTest(manifest=name):
                self.assertIn(manifest.owner, ALLOWED_OWNERS)
                self.assertTrue(set(manifest.agents) <= ALLOWED_OWNERS)
                self.assertTrue(manifest.branch.startswith("claude/"))

    def test_guardian_standing_role_cannot_gain_authority(self) -> None:
        guardian = self.queue["standing_roles"]["devsecops-guardian"]
        self.assertEqual(guardian["access"], "read_only")
        for key in ("may_write", "may_merge", "may_deploy"):
            self.assertFalse(guardian[key])
        self.assertNotIn("segundo proveedor", guardian["review_after"])


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        cls.deny = cls.settings["permissions"]["deny"]

    def test_bypass_mode_is_disabled(self) -> None:
        self.assertEqual(self.settings["permissions"]["disableBypassPermissionsMode"], "disable")

    def test_destructive_and_publishing_commands_are_denied(self) -> None:
        for rule in (
            "Bash(git push --force*)", "Bash(git push -f*)", "Bash(git push * --force*)",
            "Bash(git push * +*)", "Bash(git push --delete*)", "Bash(git push * :*)",
            "Bash(git clean*)", "Bash(git reset --hard*)", "Bash(git branch -D*)",
            "Bash(git worktree remove*)", "Bash(git update-ref*)",
            "Bash(gh pr merge * --admin*)", "Bash(gh api * -X*)", "Bash(gh repo *)",
            "Bash(gh secret*)", "Bash(gh auth *)", "Bash(gh ruleset*)",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, self.deny)

    def _denied(self, command: str) -> bool:
        patterns = [r[len("Bash("):-1] for r in self.deny if r.startswith("Bash(")]
        return any(fnmatch.fnmatchcase(command, p) for p in patterns)

    def test_deny_rules_match_the_commands_they_are_meant_to_stop(self) -> None:
        """Emula el matching de comodines: una regla que no casa con nada no protege."""
        for command in (
            "git push --force origin x", "git push origin x --force", "git push origin +x:main",
            "git push --tags", "git push origin --delete x", "git push origin :x",
            "git remote set-url origin https://x", "git config --global user.name x",
            "git config core.hooksPath x", "git clean -fdx", "git reset --hard HEAD~1",
            "git branch -D x", "git worktree remove ../w",
            "gh api -X PATCH repos/o/r", "gh api repos/o/r -X PATCH", "gh api --method PUT x",
            "gh api repos/o/r/rulesets -f name=x", "gh api repos/o/r -F a=b",
            "gh release create v1", "gh workflow run x.yml", "gh pr review 3 --approve",
            "gh pr merge 3 --admin --squash", "gh secret set X", "gh auth token", "gh repo delete o/r",
        ):
            with self.subTest(command=command):
                self.assertTrue(self._denied(command), command)

    def test_deny_rules_do_not_block_the_normal_integration_flow(self) -> None:
        for command in (
            "git push -u origin claude/m1-equipo-claude", "git push origin HEAD",
            "gh pr create --base main --head x --title t --body b",
            "gh pr merge 3 --auto --squash", "gh pr list", "gh pr view 3", "gh pr checks 3",
            "git status", "git log --oneline -n 5", "git diff main...HEAD", "git switch -c x",
            "git commit -m msg", "git worktree add ../w -b claude/x", "git fetch origin",
            "gh run list", "gh run view 123 --log-failed",
        ):
            with self.subTest(command=command):
                self.assertFalse(self._denied(command), command)

    def test_auto_merge_is_not_blocked(self) -> None:
        """El coordinador arma auto-merge (AGENTS.md): ninguna regla debe impedirlo."""
        for rule in self.deny:
            self.assertNotRegex(rule, r"^Bash\(gh pr merge \*?--auto")
            self.assertNotEqual(rule, "Bash(gh pr merge*)")
            self.assertNotEqual(rule, "Bash(gh pr create*)")
            self.assertNotEqual(rule, "Bash(git push*)")

    def test_no_broad_allow_rules_are_committed(self) -> None:
        for rule in self.settings["permissions"].get("allow", []):
            self.assertNotIn(rule, {"Bash", "Bash(*)", "Edit", "Write", "*"})

    def test_local_settings_are_not_committed(self) -> None:
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertRegex(ignored, r"(?m)^\.claude/settings\.local\.json$")

    def test_secret_reads_stay_denied(self) -> None:
        for rule in ("Read(./.env)", "Read(./secrets/**)", "Read(./**/*.pem)"):
            self.assertIn(rule, self.deny)


class GateWiringTests(unittest.TestCase):
    def test_session_check_demands_the_invariant_tests_by_name(self) -> None:
        text = (ROOT / "tools" / "session_check.py").read_text(encoding="utf-8")
        for module in (
            "tests/test_devsecops_assignment.py", "tests/test_ci_workflow_integrity.py",
            "tests/test_claude_only_flow.py", "tests/test_guard_writer.py",
        ):
            with self.subTest(module=module):
                self.assertIn(module, text)
                self.assertTrue((ROOT / module).is_file())
        self.assertIn("check_invariants", text)

    def test_every_sensitive_new_path_has_an_owner(self) -> None:
        codeowners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8")
        for path in (
            "/tools/agent_coordinator.py", "/tools/agent_reactions.py", "/tools/session_check.py",
            "/tools/guard_writer.py", "/tools/agent_frontmatter.py",
            "/tests/test_claude_only_flow.py", "/tests/test_guard_writer.py",
        ):
            with self.subTest(path=path):
                self.assertIn(path, codeowners)

    def test_invariant_tests_and_guard_are_classified_as_security(self) -> None:
        from tools.agent_reactions import domains_for_path

        for path in (
            "tests/test_guard_writer.py", "tests/test_claude_only_flow.py",
            "tests/test_devsecops_assignment.py", "tests/test_ci_workflow_integrity.py",
            "tools/guard_writer.py",
        ):
            with self.subTest(path=path):
                self.assertIn("security", domains_for_path(path))

    def test_codeowners_header_no_longer_claims_to_block_merges(self) -> None:
        header = "\n".join((ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").splitlines()[:14])
        self.assertNotIn("Revisión obligatoria", header)
        self.assertIn("ADR-0006", header)


class PolicyTextTests(unittest.TestCase):
    ACTIVE_DOCS = (
        "docs/WORKFLOW_IA.md", "docs/SESSION_PROTOCOL.md", "docs/MULTI_AGENT_AUTOMATION.md",
        "docs/AGENT_COORDINATOR.md", "docs/MODEL_REGISTRY.md", "AGENTS.md", "CLAUDE.md",
        "docs/ROADMAP.md", "docs/README.md", "docs/MODEL_BEHAVIORS.md",
    )

    def test_active_docs_do_not_resurrect_human_merge_approval(self) -> None:
        stale = (
            "La aprobación/fusión es humana", "ni la aprobación humana",
            "requires_human_approval", "la aprobación de fusión es humana",
            "No auto-fusiones", "juez humano la acepta",
            "reejecuta los comandos", "otra IA verifica",
        )
        for relative in self.ACTIVE_DOCS:
            text = " ".join((ROOT / relative).read_text(encoding="utf-8").split())
            for phrase in stale:
                with self.subTest(doc=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_escalation_list_is_stated_in_the_coordinator_prompt(self) -> None:
        text = " ".join((ROOT / "docs" / "SESSION_PROTOCOL.md").read_text(encoding="utf-8").split())
        for item in ("decisión de producto", "acción destructiva", "gasto nuevo", "publicación no autorizada"):
            with self.subTest(item=item):
                self.assertIn(item, text)

    def test_independence_of_same_family_review_is_not_oversold(self) -> None:
        text = " ".join((ROOT / "docs" / "WORKFLOW_IA.md").read_text(encoding="utf-8").split())
        self.assertIn("menos independiente que un segundo proveedor", text)
        self.assertRegex(text, r"no\s+sustituye")

    def test_writer_delegation_stays_suspended_until_the_hook_is_observed(self) -> None:
        """El hook no se disparo en 2 delegaciones reales: no se vende como aplicado."""
        adr = " ".join((ROOT / "docs" / "adr" / "0014-equipo-exclusivamente-claude.md")
                       .read_text(encoding="utf-8").split())
        self.assertIn("NO se disparó", adr)
        self.assertIn("suspendida", adr)
        protocol = " ".join((ROOT / "docs" / "SESSION_PROTOCOL.md").read_text(encoding="utf-8").split())
        self.assertIn("Delegación de escritura suspendida", protocol)
        roadmap = (ROOT / "docs" / "ROADMAP.md").read_text(encoding="utf-8")
        row = next(line for line in roadmap.splitlines() if line.startswith("| 7.10 "))
        self.assertIn("⬜", row)  # no se marca hecho sin observar el bloqueo

    def test_adr_0014_exists_and_is_indexed(self) -> None:
        adr = ROOT / "docs" / "adr" / "0014-equipo-exclusivamente-claude.md"
        self.assertTrue(adr.is_file())
        index = (ROOT / "docs" / "adr" / "README.md").read_text(encoding="utf-8")
        self.assertIn("0014-equipo-exclusivamente-claude.md", index)

    def test_replaced_prompts_are_preserved_and_marked(self) -> None:
        text = (ROOT / "docs" / "PROMPTS_SUSTITUIDOS_2026-10-17.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(re.findall("SUSTITUIDO", text)), 3)


if __name__ == "__main__":
    unittest.main()
