"""Tests del puntuador de duelos y del generador de fixtures descontaminados.

Lo que se protege aquí no es un formato: es que **no se pueda fijar un rol con
evidencia débil**. Si alguien relaja los umbrales sin querer, estos tests caen.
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
sys.path.insert(0, str(ROOT / "tools" / "duels"))

from benchmark_score import (  # noqa: E402
    CROSS_HARNESS_MARGIN,
    MIN_TRIALS_ESTABLISHED,
    Trial,
    audit_score,
    evidence_level,
    harness_effects,
    pass_at_k,
    report,
    role_verdict,
    summarize,
)
from seed_audit_fixture import DEFECTS, build  # noqa: E402


def _trial(model: str, task: str, score: float, **extra) -> Trial:
    payload = {"model": model, "category": "A", "task_id": task, "score": score,
               "passed": score >= 1.0, "judged_by": "session_check",
               "harness": "codex-cli"}
    payload.update(extra)
    return Trial.from_dict(payload)


class PassAtKTests(unittest.TestCase):
    def test_matches_the_unbiased_estimator(self) -> None:
        self.assertEqual(pass_at_k(5, 0, 1), 0.0)
        self.assertEqual(pass_at_k(5, 5, 1), 1.0)
        self.assertAlmostEqual(pass_at_k(5, 1, 1), 0.2)
        # Con 1 de 5 éxitos, pass@3 = 1 - C(4,3)/C(5,3) = 1 - 4/10 = 0.6
        self.assertAlmostEqual(pass_at_k(5, 1, 3), 0.6)

    def test_rejects_impossible_arguments(self) -> None:
        for args in ((0, 0, 1), (5, 6, 1), (5, 1, 0), (5, 1, 9)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    pass_at_k(*args)


class AuditScoreTests(unittest.TestCase):
    def test_false_positives_cost_score(self) -> None:
        self.assertEqual(audit_score(7, 0, 7), 1.0)
        self.assertAlmostEqual(audit_score(7, 4, 7), (7 - 2.0) / 7)

    def test_score_never_leaves_the_unit_interval(self) -> None:
        self.assertEqual(audit_score(1, 50, 7), 0.0)
        self.assertEqual(audit_score(7, 0, 7), 1.0)

    def test_shotgun_auditor_scores_below_a_precise_one(self) -> None:
        """Reportar veinte defectos para acertar siete no es una buena auditoría."""
        precise = audit_score(6, 0, 7)
        shotgun = audit_score(7, 13, 7)
        self.assertGreater(precise, shotgun)


class EvidenceThresholdTests(unittest.TestCase):
    def test_single_trial_is_never_enough(self) -> None:
        summary = summarize([_trial("m", "t1", 1.0)])
        self.assertEqual(evidence_level(summary), "insufficient")

    def test_contaminated_trials_cap_evidence_at_provisional(self) -> None:
        trials = [
            _trial("m", f"t{i}", 1.0, contaminated=(i == 0))
            for i in range(MIN_TRIALS_ESTABLISHED)
        ]
        self.assertEqual(evidence_level(summarize(trials)), "provisional")

    def test_one_task_repeated_is_only_provisional(self) -> None:
        trials = [_trial("m", "same-task", 1.0) for _ in range(MIN_TRIALS_ESTABLISHED)]
        self.assertEqual(evidence_level(summarize(trials)), "provisional")

    def test_five_clean_trials_over_two_tasks_are_established(self) -> None:
        trials = [_trial("m", f"t{i % 2}", 1.0) for i in range(MIN_TRIALS_ESTABLISHED)]
        self.assertEqual(evidence_level(summarize(trials)), "established")


class RoleVerdictTests(unittest.TestCase):
    def test_holds_the_role_when_a_single_duel_decided_it(self) -> None:
        """Regresión del defecto de método: B y C se asignaron con n=1."""
        summaries = [
            summarize([_trial("sol", "temple", 1.0)]),
            summarize([_trial("opus", "temple", 0.97)]),
        ]
        verdict = role_verdict(summaries)
        self.assertEqual(verdict["decision"], "hold")
        self.assertTrue(any("intento" in blocker for blocker in verdict["blockers"]))

    def test_holds_on_a_technical_tie(self) -> None:
        leader = summarize([_trial("a", f"t{i % 2}", 0.9 if i % 2 else 0.7) for i in range(6)])
        rival = summarize([_trial("b", f"t{i % 2}", 0.85 if i % 2 else 0.7) for i in range(6)])
        verdict = role_verdict([leader, rival])
        self.assertEqual(verdict["decision"], "hold")
        self.assertTrue(any("empate" in blocker for blocker in verdict["blockers"]))

    def test_assigns_only_with_clean_margin_and_enough_trials(self) -> None:
        leader = summarize([_trial("a", f"t{i % 2}", 1.0) for i in range(6)])
        rival = summarize([_trial("b", f"t{i % 2}", 0.2) for i in range(6)])
        verdict = role_verdict([leader, rival])
        self.assertEqual(verdict["decision"], "assign")
        self.assertEqual(verdict["leader"], "a")
        self.assertEqual(verdict["blockers"], [])

    def test_a_lone_model_never_wins_a_category(self) -> None:
        solo = summarize([_trial("a", f"t{i % 2}", 1.0) for i in range(6)])
        verdict = role_verdict([solo])
        self.assertEqual(verdict["decision"], "hold")
        self.assertTrue(any("un solo modelo" in blocker for blocker in verdict["blockers"]))


class TrialParsingTests(unittest.TestCase):
    def test_audit_metrics_drive_the_score(self) -> None:
        trial = Trial.from_dict({
            "model": "m", "category": "c", "task_id": "t", "harness": "claude-code",
            "true_positives": 5, "false_positives": 2, "seeded_defects": 7,
        })
        self.assertAlmostEqual(trial.score, (5 - 1.0) / 7)
        self.assertFalse(trial.passed)

    def test_a_trial_without_any_outcome_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Trial.from_dict({"model": "m", "category": "c", "task_id": "t",
                             "harness": "codex-cli"})

    def test_missing_identity_fields_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Trial.from_dict({"model": "m", "score": 1.0})

    def test_report_groups_by_model_and_category(self) -> None:
        data = report([_trial("a", "t1", 1.0), _trial("b", "t1", 0.0)])
        self.assertEqual(len(data["summaries"]), 2)
        self.assertEqual(len(data["verdicts"]), 1)
        self.assertIn("thresholds", data)


class HarnessTests(unittest.TestCase):
    """El arnés como variable declarada, no como supuesto tácito.

    Origen del cambio: el informe técnico de Kimi K3 (2026-08) publica el mismo
    modelo con 72,9 y 73,7 en el mismo benchmark según el andamiaje. Si el arnés
    mueve puntos y no se declara, una tabla de resultados no distingue "mejor
    modelo" de "mejor arnés".
    """

    def test_a_trial_must_declare_its_harness(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            Trial.from_dict({"model": "m", "category": "A", "task_id": "t", "score": 1.0})
        self.assertIn("harness", str(ctx.exception))

    def test_an_empty_harness_is_not_a_declaration(self) -> None:
        """La vía de escape obvia: cumplir el esquema sin decir nada."""
        for blank in ("", "   "):
            with self.subTest(value=repr(blank)):
                with self.assertRaises(ValueError):
                    Trial.from_dict({"model": "m", "category": "A", "task_id": "t",
                                     "score": 1.0, "harness": blank})

    def test_summarize_refuses_to_average_two_harnesses(self) -> None:
        """Una media entre andamiajes no describe a ninguno de los dos."""
        trials = [
            _trial("m", "t0", 1.0, harness="codex-cli"),
            _trial("m", "t1", 0.5, harness="claude-code"),
        ]
        with self.assertRaises(ValueError) as ctx:
            summarize(trials)
        self.assertIn("arnés", str(ctx.exception))

    def test_the_same_model_under_two_harnesses_gives_two_rows(self) -> None:
        data = report([
            *[_trial("m", f"t{i % 2}", 1.0, harness="kimi-code") for i in range(3)],
            *[_trial("m", f"t{i % 2}", 0.8, harness="claude-code") for i in range(3)],
        ])
        self.assertEqual(len(data["summaries"]), 2)
        self.assertEqual({row["harness"] for row in data["summaries"]},
                         {"kimi-code", "claude-code"})

    def test_harness_effects_measures_the_scaffolding_alone(self) -> None:
        """El único experimento que aísla el andamiaje: mismo modelo, dos arneses."""
        summaries = [
            summarize([_trial("m", f"t{i % 2}", 1.0, harness="kimi-code") for i in range(3)]),
            summarize([_trial("m", f"t{i % 2}", 0.7, harness="claude-code") for i in range(3)]),
        ]
        effects = harness_effects(summaries)
        self.assertEqual(len(effects), 1)
        self.assertAlmostEqual(effects[0]["spread"], 0.3, places=6)

    def test_a_single_harness_produces_no_effect_row(self) -> None:
        """Hoy no hay ese duelo: la lista vacía es el dato, no un hueco."""
        summaries = [summarize([_trial("m", f"t{i % 2}", 1.0) for i in range(3)])]
        self.assertEqual(harness_effects(summaries), [])

    def _duel(self, leader_score: float, rival_score: float, rival_harness: str):
        leader = summarize([
            _trial("a", f"t{i % 2}", leader_score, harness="codex-cli") for i in range(6)
        ])
        rival = summarize([
            _trial("b", f"t{i % 2}", rival_score, harness=rival_harness) for i in range(6)
        ])
        return role_verdict([leader, rival])

    def test_a_margin_inside_the_cross_harness_allowance_is_a_tie(self) -> None:
        """Mismo margen: vale con arnés compartido, no vale entre arneses."""
        margin = CROSS_HARNESS_MARGIN / 2
        same = self._duel(1.0, 1.0 - margin, "codex-cli")
        cross = self._duel(1.0, 1.0 - margin, "claude-code")
        self.assertEqual(same["decision"], "assign")
        self.assertEqual(cross["decision"], "hold")
        self.assertTrue(any("recargo" in b for b in cross["blockers"]))

    def test_a_margin_beyond_the_allowance_still_assigns_across_harnesses(self) -> None:
        """El recargo encarece la comparación; no la prohíbe."""
        verdict = self._duel(1.0, 1.0 - CROSS_HARNESS_MARGIN * 3, "claude-code")
        self.assertEqual(verdict["decision"], "assign")
        self.assertTrue(verdict["cross_harness"])

    def test_the_verdict_names_both_harnesses_compared(self) -> None:
        verdict = self._duel(1.0, 0.2, "claude-code")
        self.assertEqual(verdict["leader_harness"], "codex-cli")
        self.assertEqual(verdict["runner_up_harness"], "claude-code")

    def test_a_model_is_never_its_own_rival(self) -> None:
        """Regresión: al partir por arnés, un modelo aparece dos veces en el ranking.

        Tomar el segundo puesto sin más lo compararía consigo mismo y le daría la
        categoría sin que exista un rival de verdad.
        """
        summaries = [
            summarize([_trial("a", f"t{i % 2}", 1.0, harness="codex-cli") for i in range(6)]),
            summarize([_trial("a", f"t{i % 2}", 0.2, harness="claude-code") for i in range(6)]),
        ]
        verdict = role_verdict(summaries)
        self.assertEqual(verdict["decision"], "hold")
        self.assertTrue(any("un solo modelo" in b for b in verdict["blockers"]))
        self.assertNotIn("runner_up", verdict)

    def test_the_recorded_history_declares_a_harness_for_every_trial(self) -> None:
        """El histórico se migró, no se dejó fuera del control."""
        payload = json.loads(
            (ROOT / "benchmarks" / "results" / "historico_2026-07.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertTrue(payload["trials"])
        for row in payload["trials"]:
            with self.subTest(task=row["task_id"], model=row["model"]):
                self.assertTrue(row.get("harness", "").strip())

    def test_the_report_publishes_the_allowance_it_applied(self) -> None:
        data = report([_trial("a", "t1", 1.0)])
        self.assertEqual(data["thresholds"]["cross_harness_margin"], CROSS_HARNESS_MARGIN)


class AuditFixtureTests(unittest.TestCase):
    def test_same_seed_gives_the_same_fixture(self) -> None:
        first, first_key = build(4711, 7)
        second, second_key = build(4711, 7)
        self.assertEqual(first, second)
        self.assertEqual(first_key, second_key)

    def test_different_seeds_give_different_fixtures(self) -> None:
        """Es el punto: un fixture versionado ya lo ha visto todo el mundo."""
        first, _ = build(4711, 7)
        second, _ = build(99, 7)
        self.assertNotEqual(first, second)

    def test_fixture_is_valid_python_and_key_matches(self) -> None:
        body, key = build(2026, 6)
        compile(body, "<fixture>", "exec")  # sintaxis válida a propósito
        self.assertEqual(key["seeded_defects"], 6)
        self.assertEqual(len(key["defects"]), 6)
        self.assertEqual(len({item["id"] for item in key["defects"]}), 6)
        for item in key["defects"]:
            with self.subTest(defect=item["id"]):
                self.assertTrue(item["defect"])
                self.assertTrue(item["probe"])

    def test_refuses_more_defects_than_the_catalogue_holds(self) -> None:
        with self.assertRaises(ValueError):
            build(1, len(DEFECTS) + 1)
        with self.assertRaises(ValueError):
            build(1, 0)

    def test_catalogue_ids_are_unique(self) -> None:
        ids = [item["id"] for item in DEFECTS]
        self.assertEqual(len(ids), len(set(ids)))


class ScorerCliTests(unittest.TestCase):
    def test_cli_reports_usage_errors_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "broken.json"
            broken.write_text('{"trials": [{"model": "m"}]}', encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "benchmark_score.py"), str(broken)],
                cwd=ROOT, text=True, capture_output=True,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertNotIn("Traceback", completed.stderr)
            self.assertIn("error:", completed.stdout)

    def test_cli_emits_json_with_verdicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "results.json"
            results.write_text(json.dumps({"trials": [
                {"model": "a", "category": "A", "task_id": "t1", "score": 1.0,
                 "passed": True, "judged_by": "gate", "harness": "codex-cli"},
            ]}), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "benchmark_score.py"),
                 str(results), "--json"],
                cwd=ROOT, text=True, capture_output=True, check=True,
            )
            data = json.loads(completed.stdout)
            self.assertEqual(data["verdicts"][0]["decision"], "hold")


if __name__ == "__main__":
    unittest.main()
