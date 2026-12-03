"""El CI es el único gate: protégelo contra su propia degradación.

Decisión del usuario (2026-08-07): la fusión depende solo de la CI, sin
requisito de revisión. Eso convierte al workflow en el único control efectivo, y
un control que puede debilitarse a sí mismo no es un control. Estos tests hacen
que aguar la CI **rompa la CI**, así que el PR que lo intente queda bloqueado.

No usan PyYAML a propósito: añadir una dependencia al gate para vigilar al gate
sería empeorar lo que se quiere proteger.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "session-check.yml"


class WorkflowIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_both_required_jobs_exist(self) -> None:
        """Si un job desaparece o se renombra, su check obligatorio nunca
        reporta y el PR se queda bloqueado para siempre. Mejor fallar aquí."""
        for job in ("gate:", "security:"):
            with self.subTest(job=job):
                self.assertIn(f"\n  {job}", self.text)

    def test_permissions_stay_read_only(self) -> None:
        self.assertIn("contents: read", self.text)
        self.assertNotIn("contents: write", self.text)
        self.assertNotIn("permissions: write-all", self.text)

    def test_every_external_action_is_pinned_to_a_full_sha(self) -> None:
        """Un tag es mutable: quien controle el tag controla nuestra CI."""
        uses = re.findall(r"uses:\s*(\S+)", self.text)
        self.assertGreaterEqual(len(uses), 3)
        for reference in uses:
            with self.subTest(action=reference):
                _, _, version = reference.partition("@")
                self.assertRegex(version, r"^[0-9a-f]{40}$")

    def test_dependencies_install_with_hashes(self) -> None:
        self.assertIn("--require-hashes", self.text)
        self.assertNotIn("pip install -r requirements.txt", self.text)

    def test_security_scanners_are_still_wired(self) -> None:
        for scanner in ("ruff check", "pip-audit --strict", "gitleaks"):
            with self.subTest(scanner=scanner):
                self.assertIn(scanner, self.text.lower())

    def test_gate_runs_the_geometry_check(self) -> None:
        self.assertIn("session_check.py --geometry", self.text)


if __name__ == "__main__":
    unittest.main()
