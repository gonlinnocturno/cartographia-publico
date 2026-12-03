"""Tests del contrato de la pizarra y del detector de compensaciones.

Lo que se protege: que dos agentes no puedan tomar la misma tarea, y que un
agente caído no la bloquee para siempre. Son las dos mitades del mismo
mecanismo — por eso están en el mismo fichero.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from agent_compensate import Finding, build_report  # noqa: E402
from task_claim import (  # noqa: E402
    Claim,
    ClaimError,
    acquire,
    active_claims,
    can_acquire,
    claim_path,
    read_claim,
    reap,
    release,
    renew,
)

T0 = 1_000_000.0


class ClaimLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_a_free_task_can_be_taken(self) -> None:
        claim = acquire("t1", "sol", now=T0, claims_dir=self.dir)
        self.assertEqual(claim.agent, "sol")
        self.assertEqual(read_claim("t1", self.dir).agent, "sol")

    def test_a_second_agent_cannot_steal_a_live_claim(self) -> None:
        """El hueco que motiva todo esto: dos agentes en la misma tarea."""
        acquire("t1", "sol", ttl_seconds=3600, now=T0, claims_dir=self.dir)
        allowed, reason = can_acquire(read_claim("t1", self.dir), "claude", T0 + 10)
        self.assertFalse(allowed)
        self.assertIn("sol", reason)
        with self.assertRaises(ClaimError):
            acquire("t1", "claude", now=T0 + 10, claims_dir=self.dir)

    def test_an_expired_claim_can_be_taken_over(self) -> None:
        """Un agente caído no puede bloquear una tarea para siempre."""
        acquire("t1", "sol", ttl_seconds=100, now=T0, claims_dir=self.dir)
        allowed, reason = can_acquire(read_claim("t1", self.dir), "claude", T0 + 101)
        self.assertTrue(allowed)
        self.assertIn("caducó", reason)
        claim = acquire("t1", "claude", now=T0 + 101, claims_dir=self.dir)
        self.assertEqual(claim.agent, "claude")

    def test_renewing_extends_the_deadline_and_keeps_the_start(self) -> None:
        acquire("t1", "sol", ttl_seconds=100, now=T0, claims_dir=self.dir)
        renewed = renew("t1", "sol", now=T0 + 50, claims_dir=self.dir)
        self.assertEqual(renewed.acquired_at, T0)
        self.assertEqual(renewed.expires_at(), T0 + 150)

    def test_only_the_holder_may_renew_or_release(self) -> None:
        acquire("t1", "sol", now=T0, claims_dir=self.dir)
        for action in (renew, release):
            with self.subTest(action=action.__name__):
                with self.assertRaises(ClaimError):
                    action("t1", "claude", claims_dir=self.dir) if action is release \
                        else action("t1", "claude", now=T0 + 1, claims_dir=self.dir)

    def test_an_expired_claim_must_be_retaken_not_renewed(self) -> None:
        acquire("t1", "sol", ttl_seconds=10, now=T0, claims_dir=self.dir)
        with self.assertRaises(ClaimError):
            renew("t1", "sol", now=T0 + 11, claims_dir=self.dir)

    def test_releasing_a_free_task_is_not_an_error(self) -> None:
        self.assertFalse(release("nunca-tomada", "sol", claims_dir=self.dir))

    def test_reaping_frees_only_the_expired_ones(self) -> None:
        acquire("viva", "sol", ttl_seconds=3600, now=T0, claims_dir=self.dir)
        acquire("caduca", "claude", ttl_seconds=10, now=T0, claims_dir=self.dir)
        reaped = reap(now=T0 + 100, claims_dir=self.dir)
        self.assertEqual([c.task_id for c in reaped], ["caduca"])
        self.assertIsNotNone(read_claim("viva", self.dir))
        self.assertIsNone(read_claim("caduca", self.dir))

    def test_active_claims_hides_the_expired(self) -> None:
        acquire("viva", "sol", ttl_seconds=3600, now=T0, claims_dir=self.dir)
        acquire("caduca", "claude", ttl_seconds=10, now=T0, claims_dir=self.dir)
        self.assertEqual([c.task_id for c in active_claims(T0 + 100, self.dir)], ["viva"])

    def test_task_identifiers_cannot_escape_the_claims_directory(self) -> None:
        for unsafe in ("../fuera", "a/b", "", ".oculto"):
            with self.subTest(task_id=unsafe):
                with self.assertRaises(ClaimError):
                    claim_path(unsafe, self.dir)

    def test_a_claim_without_a_positive_ttl_is_rejected(self) -> None:
        with self.assertRaises(ClaimError):
            Claim.from_dict({"task_id": "t", "agent": "a", "acquired_at": 0.0,
                             "renewed_at": 0.0, "ttl_seconds": 0})


class ClaimCliTests(unittest.TestCase):
    def test_cli_reports_a_conflict_cleanly(self) -> None:
        script = ROOT / "tools" / "task_claim.py"
        completed = subprocess.run(
            [sys.executable, str(script), "--status", "--json"],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        self.assertIn("active", json.loads(completed.stdout))


class CompensationTests(unittest.TestCase):
    def test_the_report_has_a_stable_shape(self) -> None:
        data = build_report().as_dict()
        self.assertEqual(data["schema"], "cartographia.agent-compensation/1")
        self.assertIsInstance(data["findings"], list)

    def test_every_finding_carries_its_compensation(self) -> None:
        """Un hallazgo sin compensación es una queja, no un hallazgo."""
        for item in build_report().findings:
            with self.subTest(finding=item.subject):
                self.assertTrue(item.compensation)
                self.assertIn(item.severity, {"aviso", "atención"})

    def test_the_current_branch_is_never_proposed_for_deletion(self) -> None:
        """Defecto encontrado ejecutando: una rama recién creada no tiene
        commits propios, así que git la da por fusionada y el detector
        recomendaba borrar la sesión en curso."""
        import subprocess as sp
        current = sp.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                         cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()
        subjects = {item.subject for item in build_report().findings}
        if current:
            self.assertNotIn(current, subjects)

    def test_finding_serialises_completely(self) -> None:
        payload = Finding("k", "s", "d", "c").as_dict()
        self.assertEqual(set(payload), {"kind", "subject", "detail",
                                        "compensation", "severity"})


if __name__ == "__main__":
    unittest.main()
