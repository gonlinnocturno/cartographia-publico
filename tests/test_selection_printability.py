"""El cribado de imprimibilidad como criterio de descarte en `select` (4.5).

Antes de esto, un candidato con resina atrapada o islas sin apoyo podía ganar la
selección con buena nota: el `thickness_score` que ya existía es un proxy
—volumen partido por área— que no distingue una pieza maciza de una con una
cavidad cerrada dentro.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import trimesh  # noqa: E402

from cartographia_generator.selection import (  # noqa: E402
    CandidateEvaluation,
    printability_metrics,
)


def _evaluation(**metrics) -> CandidateEvaluation:
    base = {"watertight": True, "bounds_ok": True, "triangle_budget_ok": True}
    base.update(metrics)
    return CandidateEvaluation(
        index=0, seed=1, name="x", plan={}, mesh=trimesh.Trimesh(),
        report={"watertight": True, "bounds_ok": True, "components": 1},
        metrics=base, quality_score=90.0, descriptor=[],
    )


class EligibilityTests(unittest.TestCase):
    def test_a_candidate_that_fails_the_screen_is_not_eligible(self) -> None:
        self.assertFalse(_evaluation(printable=False).eligible)

    def test_a_candidate_that_passes_stays_eligible(self) -> None:
        self.assertTrue(_evaluation(printable=True).eligible)

    def test_an_unscreened_candidate_is_not_punished(self) -> None:
        """Compatibilidad: sin el campo, se comporta como antes del cambio."""
        self.assertTrue(_evaluation().eligible)

    def test_the_other_criteria_still_apply(self) -> None:
        """El cribado se suma a los de siempre, no los sustituye."""
        candidate = _evaluation(printable=True, triangle_budget_ok=False)
        self.assertFalse(candidate.eligible)


class ScreenMetricsTests(unittest.TestCase):
    def test_a_thin_wall_is_marked_unprintable_with_a_reason(self) -> None:
        metrics = printability_metrics(trimesh.creation.box(extents=(0.4, 10, 10)))
        self.assertFalse(metrics["printable"])
        self.assertIn("fino", metrics["printability_reasons"])

    def test_a_solid_block_is_printable(self) -> None:
        metrics = printability_metrics(trimesh.creation.box(extents=(10, 10, 10)))
        self.assertTrue(metrics["printable"])
        self.assertTrue(metrics["printability_screened"])

    def test_a_broken_mesh_is_not_discarded_by_the_tool_failing(self) -> None:
        """Descartar por un error propio haría desaparecer candidatos en silencio."""
        metrics = printability_metrics(trimesh.Trimesh())
        self.assertTrue(metrics["printable"])
        self.assertFalse(metrics["printability_screened"])


if __name__ == "__main__":
    unittest.main()
