from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tools.model_behavior import CATEGORIES, MODEL_REGISTRY, SUBAGENT_WRITERS, behavior_for


ROOT = Path(__file__).resolve().parents[1]


class ModelBehaviorTests(unittest.TestCase):
    def test_categories_cover_a_to_i(self) -> None:
        self.assertEqual(set(CATEGORIES), set("ABCDEFGHI"))
        for category in CATEGORIES.values():
            with self.subTest(category=category.id):
                self.assertTrue(category.name)
                self.assertTrue(category.judge)
                self.assertTrue(category.output_kind)

    def test_registry_keeps_historical_and_active_profiles(self) -> None:
        historical = {
            "sol-5.6", "opus-4.8", "opus-5-desktop", "kimi", "deepseek",
            "qwen", "glm", "grok", "mistral",
        }
        active = {
            "claude-coordinator", "claude-core-implementer", "claude-studio-implementer",
            "claude-dcc-specialist", "claude-quality-reviewer", "claude-devsecops",
            "opus-5-phone", "sonnet",
        }
        self.assertLessEqual(historical | active, set(MODEL_REGISTRY))

    def test_every_non_anthropic_profile_is_retired(self) -> None:
        """ADR-0014: ningun proveedor ajeno puede quedar activo en el flujo."""
        for model_id, profile in MODEL_REGISTRY.items():
            if profile.provider == "Anthropic":
                continue
            with self.subTest(model=model_id):
                self.assertEqual(profile.status, "retired")
                for category in CATEGORIES:
                    behavior = behavior_for(model_id, category)
                    self.assertEqual(behavior.role, "retired_historical")
                    self.assertFalse(behavior.can_execute)
                    self.assertEqual(behavior.start_commands, ())
                    self.assertEqual(behavior.close_commands, ())

    def test_retired_profiles_stay_in_the_registry_for_history(self) -> None:
        behavior = behavior_for("sol-5.6", "B")
        self.assertFalse(behavior.can_execute)
        self.assertTrue(behavior.verification_required)
        self.assertEqual(behavior.role, "retired_historical")
        self.assertIn("local verification is required", behavior.prompt)

    def test_core_implementer_hands_back_a_commit_without_pushing(self) -> None:
        behavior = behavior_for("claude-core-implementer", "A")
        self.assertTrue(behavior.can_execute)
        self.assertFalse(behavior.verification_required)
        self.assertEqual(behavior.role, "core_implementer")
        self.assertIn("src/", behavior.allowed_scope)
        close = " ".join(behavior.close_commands).lower()
        self.assertIn("report the commit sha", close)
        self.assertIn("do not push", close)
        self.assertNotIn("git push", close)
        self.assertIn("_coreimpl", behavior.prompt)

    def test_coordinator_integrates_and_arms_auto_merge(self) -> None:
        behavior = behavior_for("claude-coordinator", "A")
        self.assertTrue(behavior.can_execute)
        close = " ".join(behavior.close_commands).lower()
        self.assertIn("arm auto-merge", close)
        self.assertIn("never push to protected main", close)
        self.assertIn("force-push", close)

    def test_writers_never_take_security_or_release_work(self) -> None:
        """Categoria I: audita el guardian y aplica el coordinador, no un escritor."""
        for model_id in SUBAGENT_WRITERS:
            with self.subTest(model=model_id):
                behavior = behavior_for(model_id, "I")
                self.assertFalse(behavior.can_execute)
                self.assertEqual(behavior.start_commands, ())
                self.assertEqual(behavior.close_commands, ())

    def test_writer_contract_matches_what_the_guard_allows(self) -> None:
        """M3 de la revision: el contrato del escritor no manda comandos que su guard bloquea."""
        from tools.guard_writer import Blocked, check_bash

        root = Path(__file__).resolve().parents[1]
        for model_id in ("claude-core-implementer", "claude-studio-implementer"):
            behavior = behavior_for(model_id, "A")
            self.assertTrue(behavior.can_execute)
            self.assertNotIn("git pull", behavior.prompt)
            self.assertNotIn("push", " ".join(behavior.start_commands).lower())
            self.assertNotIn("CHANGELOG.md", behavior.allowed_scope)
            for command in behavior.start_commands + behavior.close_commands[:3]:
                if not command.startswith(("git ", "python ")):
                    continue
                runnable = command.split(" (")[0]
                with self.subTest(model=model_id, command=runnable):
                    try:
                        check_bash(runnable, root, root)
                    except Blocked as exc:
                        self.fail(f"el guard bloquea un comando que el contrato ordena: {exc}")

    def test_writers_do_not_close_dcc_without_a_local_dcc(self) -> None:
        """Sin Blender+Houdini comprobados no se afirma ejecucion DCC."""
        for model_id in ("claude-core-implementer", "claude-studio-implementer"):
            with self.subTest(model=model_id):
                behavior = behavior_for(model_id, "B")
                self.assertFalse(behavior.can_execute)
                self.assertEqual(behavior.role, "dcc_design_only_needs_local_verifier")
        self.assertEqual(behavior_for("claude-dcc-specialist", "B").role, "standby_pending")

    def test_quality_reviewer_is_read_only(self) -> None:
        profile = MODEL_REGISTRY["claude-quality-reviewer"]
        self.assertEqual(profile.status, "online_readonly")
        for forbidden in ("shell", "shell_optional", "git", "houdini", "blender", "unreal"):
            with self.subTest(tool=forbidden):
                self.assertNotIn(forbidden, profile.tools)
        for category in CATEGORIES:
            behavior = behavior_for("claude-quality-reviewer", category)
            self.assertEqual(behavior.role, "readonly_reviewer")
            self.assertFalse(behavior.can_execute)
            self.assertEqual(behavior.close_commands, ())

    def test_phone_opus_cannot_close_dcc(self) -> None:
        behavior = behavior_for("opus-5-phone", "B")
        self.assertFalse(behavior.can_execute)
        self.assertTrue(behavior.verification_required)
        self.assertEqual(behavior.role, "dcc_concept_only_needs_local_verifier")
        self.assertEqual(behavior.start_commands, ())
        self.assertIn("local verification is required", behavior.prompt)

    def test_phone_opus_can_only_review_architecture(self) -> None:
        behavior = behavior_for("opus-5-phone", "D")
        self.assertFalse(behavior.can_execute)
        self.assertEqual(behavior.role, "phone_architect_review_only")
        self.assertIn("review notes", " ".join(behavior.output_contract))

    def test_devsecops_work_runs_only_through_the_coordinator(self) -> None:
        behavior = behavior_for("claude-coordinator", "I")
        self.assertTrue(behavior.can_execute)
        self.assertEqual(behavior.role, "devsecops_guardian")
        self.assertIn(".github/", behavior.allowed_scope)
        self.assertNotIn("src/", behavior.allowed_scope)
        self.assertTrue(any("do not deploy" in command for command in behavior.close_commands))

    def test_cli_emits_json_behavior(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "model_behavior.py"),
                "--model",
                "claude-core-implementer",
                "--category",
                "A",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        data = json.loads(completed.stdout)
        self.assertEqual(data["role"], "core_implementer")
        self.assertTrue(data["can_execute"])


if __name__ == "__main__":
    unittest.main()
