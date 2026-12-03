"""Regresiones de los defectos hallados auditando `tools/model_behavior.py`.

Cada test aquí corresponde a un fallo real confirmado ejecutando el módulo, no
a un fallo hipotético. Detalle y evidencia en `docs/AUDIT_SOL_2026-07-26.md`.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

from tools.model_behavior import CATEGORIES, MODEL_REGISTRY, SUBAGENT_WRITERS, behavior_for

ROOT = Path(__file__).resolve().parents[1]


class BehaviorConsistencyTests(unittest.TestCase):
    def test_no_profile_claims_execution_without_commands(self) -> None:
        """El defecto original: can_execute=True con cero comandos y un prompt
        que mandaba correr el gate. Contradecía COMMON_FORBIDDEN."""
        for model_id in MODEL_REGISTRY:
            for category_id in CATEGORIES:
                with self.subTest(model=model_id, category=category_id):
                    behavior = behavior_for(model_id, category_id)
                    if not behavior.can_execute:
                        continue
                    self.assertTrue(
                        behavior.start_commands,
                        "un perfil ejecutable debe traer comandos de arranque",
                    )
                    if model_id in SUBAGENT_WRITERS:
                        # El worktree del escritor sale del commit del coordinador: no hace pull.
                        self.assertNotIn("git pull", " ".join(behavior.start_commands))
                        continue
                    self.assertIn("git pull", " ".join(behavior.start_commands))

    def test_prompt_only_orders_execution_when_executing(self) -> None:
        for model_id in MODEL_REGISTRY:
            for category_id in CATEGORIES:
                with self.subTest(model=model_id, category=category_id):
                    behavior = behavior_for(model_id, category_id)
                    orders = "git pull" in behavior.prompt
                    self.assertEqual(orders, behavior.can_execute and model_id not in SUBAGENT_WRITERS)

    def test_candidate_status_never_claims_execution(self) -> None:
        """Un `candidate` tiene herramientas sin fijar: no acredita ejecución."""
        for model_id, profile in MODEL_REGISTRY.items():
            if profile.status == "online":
                continue
            for category_id in CATEGORIES:
                with self.subTest(model=model_id, category=category_id):
                    behavior = behavior_for(model_id, category_id)
                    self.assertFalse(behavior.can_execute)
                    self.assertTrue(behavior.verification_required)

    def test_identifiers_normalise_symmetrically(self) -> None:
        expected = behavior_for("sol-5.6", "A")
        self.assertEqual(behavior_for("SOL-5.6", "a").id, expected.id)
        self.assertEqual(behavior_for("  sol-5.6  ", " a ").id, expected.id)

    def test_cloud_surface_is_retired_and_inert(self) -> None:
        """La nube no lleva el hook del guard: no puede ser escritor (ADR-0014)."""
        profile = MODEL_REGISTRY["opus-5-cloud"]
        self.assertEqual(profile.status, "retired")
        self.assertNotIn("houdini", profile.tools)
        for category_id in CATEGORIES:
            with self.subTest(category=category_id):
                behavior = behavior_for("opus-5-cloud", category_id)
                self.assertFalse(behavior.can_execute)
                self.assertEqual(behavior.role, "retired_historical")

    def test_cli_reports_usage_errors_cleanly(self) -> None:
        for arguments in (["--model", "noexiste", "--category", "A"],
                         ["--model", "sol-5.6", "--category", "Z"]):
            with self.subTest(arguments=arguments):
                completed = subprocess.run(
                    [sys.executable, str(ROOT / "tools" / "model_behavior.py"), *arguments],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(completed.returncode, 2)
                self.assertNotIn("Traceback", completed.stderr)
                self.assertIn("error:", completed.stdout)


if __name__ == "__main__":
    unittest.main()
