"""Invariantes del duelo de arnés.

Lo que se protege no es que el duelo dé un número: es que **un duelo que no puede
medir el efecto del arnés sea rechazado antes de que alguien interprete su
resultado**. Un duelo mal diseñado da una cifra igual de convincente que uno bien
diseñado, y ahí está el peligro.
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
    FALSE_POSITIVE_PENALTY,
    MIN_TRIALS_PROVISIONAL,
    Trial,
    harness_effects,
    report,
)
from harness_duel import (  # noqa: E402
    DEFAULT_DEFECTS,
    DEFAULT_TASKS,
    DEFAULT_TRIALS,
    check_design,
    duel_spec,
    find_disjoint_seed,
    resolution,
    skeleton,
    task_overlap,
    task_seed,
)
from seed_audit_fixture import DEFECTS  # noqa: E402
from seed_audit_fixture import build as build_fixture  # noqa: E402

ARMS = ["claude-code-web", "codex-cli"]


def _filled(spec: dict, *, web=(6, 0), cli=(5, 1), **overrides) -> dict:
    """Esqueleto con resultados puestos, listo para `check_design`."""
    payload = skeleton(spec)
    for row in payload["trials"]:
        tp, fp = web if row["harness"] == ARMS[0] else cli
        row["true_positives"], row["false_positives"] = tp, fp
        row["judged_by"] = "clave del fixture"
        row["evidence"] = "prueba"
    payload.update(overrides)
    return payload


class SpecTests(unittest.TestCase):
    def test_a_harness_duel_needs_two_distinct_harnesses(self) -> None:
        for arms in ([], ["solo"], ["a", "a"], ["a", "  "]):
            with self.subTest(arms=arms):
                with self.assertRaises(ValueError):
                    duel_spec("m", arms, 1)

    def test_duplicated_harnesses_collapse_instead_of_faking_an_arm(self) -> None:
        spec = duel_spec("m", ["a", "b", "a"], 1)
        self.assertEqual(spec["harnesses"], ["a", "b"])

    def test_it_refuses_a_design_below_the_benchmark_thresholds(self) -> None:
        with self.assertRaises(ValueError):
            duel_spec("m", ARMS, 1, tasks=DEFAULT_TASKS - 1)
        with self.assertRaises(ValueError):
            duel_spec("m", ARMS, 1, trials=MIN_TRIALS_PROVISIONAL - 1)
        with self.assertRaises(ValueError):
            duel_spec("m", ARMS, 1, defects=len(DEFECTS) + 1)

    def test_the_seed_fixes_every_task_id(self) -> None:
        self.assertEqual(duel_spec("m", ARMS, 77)["task_ids"],
                         duel_spec("m", ARMS, 77)["task_ids"])
        self.assertNotEqual(duel_spec("m", ARMS, 77)["task_ids"],
                            duel_spec("m", ARMS, 78)["task_ids"])
        self.assertEqual(task_seed(77, 1), 77001)

    def test_total_trials_is_arms_times_tasks_times_attempts(self) -> None:
        spec = duel_spec("m", ARMS, 1, tasks=2, trials=4)
        self.assertEqual(spec["total_trials"], 2 * 2 * 4)


class ResolutionTests(unittest.TestCase):
    """Lo que el duelo puede y no puede distinguir, dicho antes de ejecutarlo."""

    def test_the_step_follows_the_false_positive_penalty(self) -> None:
        res = resolution(defects=6, trials=3, tasks=2)
        # Los valores se publican redondeados a seis decimales.
        self.assertAlmostEqual(res["step_per_trial"], FALSE_POSITIVE_PENALTY / 6, places=6)
        self.assertEqual(res["trials_per_arm"], 6)
        self.assertAlmostEqual(
            res["step_of_arm_mean"], FALSE_POSITIVE_PENALTY / 6 / 6, places=6
        )

    def test_the_default_design_resolves_the_margin_it_wants_to_measure(self) -> None:
        """Si no lo resolviera, el duelo no podría sustituir la política por un dato."""
        res = resolution(DEFAULT_DEFECTS, DEFAULT_TRIALS, DEFAULT_TASKS)
        self.assertTrue(res["arm_mean_resolves_margin"])
        self.assertLess(res["step_of_arm_mean"], CROSS_HARNESS_MARGIN)

    def test_a_coarse_judge_is_reported_as_coarse(self) -> None:
        """Un intento con 2 defectos salta 0,25: hay que verlo, no descubrirlo luego."""
        res = resolution(defects=2, trials=3, tasks=2)
        self.assertAlmostEqual(res["step_per_trial"], 0.25, places=6)

    def test_the_caveat_about_dispersion_is_always_published(self) -> None:
        """La granularidad es el límite aritmético, no el práctico."""
        self.assertIn("dispersión", resolution(6, 3, 2)["caveat"])


class TaskIndependenceTests(unittest.TestCase):
    """El confundido más tonto: que las dos tareas sean la misma."""

    def test_asking_for_the_whole_catalogue_gives_one_task_twice(self) -> None:
        keys = [build_fixture(task_seed(5, i), len(DEFECTS))[1] for i in range(2)]
        overlap = task_overlap(keys)
        self.assertTrue(overlap["fully_overlapping"])
        self.assertEqual(overlap["shared_count"], len(DEFECTS))

    def test_the_default_design_can_reach_zero_overlap(self) -> None:
        seed = find_disjoint_seed(1000, DEFAULT_TASKS, DEFAULT_DEFECTS)
        self.assertIsNotNone(seed)
        keys = [build_fixture(task_seed(seed, i), DEFAULT_DEFECTS)[1]
                for i in range(DEFAULT_TASKS)]
        overlap = task_overlap(keys)
        self.assertEqual(overlap["shared_count"], 0)
        self.assertEqual(overlap["distinct_total"], DEFAULT_TASKS * DEFAULT_DEFECTS)

    def test_the_search_is_deterministic(self) -> None:
        self.assertEqual(find_disjoint_seed(1000, 2, DEFAULT_DEFECTS),
                         find_disjoint_seed(1000, 2, DEFAULT_DEFECTS))

    def test_an_impossible_request_says_no_instead_of_searching_forever(self) -> None:
        """Tres tareas de seis defectos no caben en un catálogo de doce."""
        self.assertIsNone(find_disjoint_seed(1, 3, DEFAULT_DEFECTS))


class SkeletonTests(unittest.TestCase):
    def test_every_row_arrives_with_its_harness_already_declared(self) -> None:
        """`harness` es obligatorio; el esqueleto impide olvidarlo o inventarlo luego."""
        spec = duel_spec("m", ARMS, 1)
        rows = skeleton(spec)["trials"]
        self.assertEqual(len(rows), spec["total_trials"])
        self.assertEqual({row["harness"] for row in rows}, set(ARMS))
        for row in rows:
            self.assertEqual(row["model"], "m")
            self.assertIsNone(row["true_positives"])

    def test_the_note_states_the_precondition_no_test_can_check(self) -> None:
        note = skeleton(duel_spec("m", ARMS, 1))["note"]
        self.assertIn("SESIONES SEPARADAS", note)


class DesignCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = duel_spec("m", ARMS, 1)

    def test_a_well_formed_duel_passes(self) -> None:
        self.assertEqual(check_design(_filled(self.spec)), [])

    def test_an_empty_file_is_rejected(self) -> None:
        self.assertTrue(check_design({}))
        self.assertTrue(check_design({"trials": []}))

    def test_an_unfilled_skeleton_is_not_a_result(self) -> None:
        problems = check_design(skeleton(self.spec))
        self.assertTrue(any("sin rellenar" in p for p in problems))

    def test_two_models_break_the_isolation(self) -> None:
        """Si cambia el modelo, la diferencia ya no es del arnés."""
        payload = _filled(self.spec)
        payload["trials"][0]["model"] = "otro"
        self.assertTrue(any("un solo modelo" in p for p in check_design(payload)))

    def test_one_arm_is_not_a_duel(self) -> None:
        payload = _filled(self.spec)
        for row in payload["trials"]:
            row["harness"] = ARMS[0]
        self.assertTrue(any("un arnés" in p for p in check_design(payload)))

    def test_a_missing_harness_stops_the_check(self) -> None:
        payload = _filled(self.spec)
        payload["trials"][0]["harness"] = "  "
        self.assertTrue(any("harness" in p for p in check_design(payload)))

    def test_arms_that_did_different_tasks_are_rejected(self) -> None:
        """El caso del informe de K3: la diferencia mezclaría arnés y tarea."""
        payload = _filled(self.spec)
        for row in payload["trials"]:
            if row["harness"] == ARMS[1] and row["task_id"] == self.spec["task_ids"][1]:
                row["task_id"] = "tarea-que-el-otro-brazo-no-hizo"
        problems = check_design(payload)
        self.assertTrue(any("mezclaría arnés y tarea" in p for p in problems))

    def test_arms_with_unbalanced_attempts_per_task_are_rejected(self) -> None:
        """Mismos totales no es el mismo duelo si el reparto por tarea difiere."""
        payload = _filled(self.spec)
        first, second = self.spec["task_ids"]
        for row in payload["trials"]:
            if row["harness"] == ARMS[1] and row["task_id"] == second:
                row["task_id"] = first
        problems = check_design(payload)
        self.assertTrue(any("no son comparables" in p or "tarea" in p for p in problems))

    def test_asymmetric_contamination_is_rejected(self) -> None:
        """La exposición previa solo se cancela si afecta igual a los dos brazos."""
        payload = _filled(self.spec)
        payload["trials"][0]["contaminated"] = True
        problems = check_design(payload)
        self.assertTrue(any("asimétrica" in p for p in problems))

    def test_symmetric_contamination_is_accepted(self) -> None:
        payload = _filled(self.spec)
        per_arm: dict[str, int] = {}
        for row in payload["trials"]:
            if per_arm.get(row["harness"], 0) < 1:
                row["contaminated"] = True
                per_arm[row["harness"]] = per_arm.get(row["harness"], 0) + 1
        self.assertEqual(check_design(payload), [])

    def test_a_trial_without_a_judge_is_rejected(self) -> None:
        payload = _filled(self.spec)
        payload["trials"][0]["judged_by"] = ""
        self.assertTrue(any("juez" in p for p in check_design(payload)))


class EndToEndTests(unittest.TestCase):
    """Del esqueleto a `harness_effects`, que es para lo que existe todo esto."""

    def test_a_conforming_duel_produces_a_measured_harness_effect(self) -> None:
        spec = duel_spec("m", ARMS, 1)
        payload = _filled(spec, web=(6, 0), cli=(5, 1))
        self.assertEqual(check_design(payload), [])
        data = report([Trial.from_dict(row)
                       for row in payload["trials"]])
        effects = data["harness_effects"]
        self.assertEqual(len(effects), 1)
        # brazo A: 6/6 = 1,0 · brazo B: (5 - 0,5)/6 = 0,75 → diferencia 0,25
        self.assertAlmostEqual(effects[0]["by_harness"][ARMS[0]], 1.0)
        self.assertAlmostEqual(effects[0]["by_harness"][ARMS[1]], 0.75)
        self.assertAlmostEqual(effects[0]["spread"], 0.25)

    def test_the_effect_is_reported_even_though_no_role_is_assigned(self) -> None:
        """Un duelo de arnés mide el andamiaje; no reparte categorías."""
        spec = duel_spec("m", ARMS, 1)
        payload = _filled(spec)
        data = report([Trial.from_dict(row)
                       for row in payload["trials"]])
        self.assertTrue(data["harness_effects"])
        self.assertEqual(data["verdicts"][0]["decision"], "hold")
        self.assertTrue(any("un solo modelo" in b
                            for b in data["verdicts"][0]["blockers"]))

    def test_harness_effects_stays_empty_without_a_second_arm(self) -> None:
        spec = duel_spec("m", ARMS, 1)
        payload = _filled(spec)
        rows = [row for row in payload["trials"] if row["harness"] == ARMS[0]]
        data = report([Trial.from_dict(row) for row in rows])
        self.assertEqual(harness_effects([]), [])
        self.assertEqual(data["harness_effects"], [])


class CliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(ROOT / "tools" / "duels" / "harness_duel.py"), *args],
            cwd=ROOT, text=True, capture_output=True, timeout=300,
        )

    def test_plan_writes_material_keys_and_skeleton(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            done = self._run("plan", "--model", "m", "--harness", ARMS[0],
                             "--harness", ARMS[1], "--seed", "1000",
                             "--disjoint", "--out", tmp)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            out = Path(tmp)
            self.assertTrue((out / "results.json").is_file())
            self.assertEqual(len(list(out.glob("*.key.json"))), DEFAULT_TASKS)
            self.assertEqual(len(list(out.glob("harness-audit-*.py"))), DEFAULT_TASKS)
            self.assertIn("solapamiento", done.stdout)
            self.assertIn("SESIONES SEPARADAS", done.stdout)

    def test_plan_refuses_to_clobber_an_existing_duel(self) -> None:
        """Sobrescribir resultados a medio rellenar sería perder trabajo."""
        with tempfile.TemporaryDirectory() as tmp:
            first = self._run("plan", "--model", "m", "--harness", ARMS[0],
                              "--harness", ARMS[1], "--seed", "1", "--out", tmp)
            self.assertEqual(first.returncode, 0, first.stdout)
            again = self._run("plan", "--model", "m", "--harness", ARMS[0],
                              "--harness", ARMS[1], "--seed", "1", "--out", tmp)
            self.assertEqual(again.returncode, 2)
            self.assertIn("--force", again.stdout)

    def test_check_fails_on_a_skeleton_and_passes_on_a_filled_duel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._run("plan", "--model", "m", "--harness", ARMS[0],
                      "--harness", ARMS[1], "--seed", "1", "--out", tmp)
            results = Path(tmp) / "results.json"
            empty = self._run("check", str(results))
            self.assertEqual(empty.returncode, 1)
            self.assertIn("NO puede medir", empty.stdout)

            payload = json.loads(results.read_text(encoding="utf-8"))
            for row in payload["trials"]:
                row["true_positives"] = 6 if row["harness"] == ARMS[0] else 5
                row["false_positives"] = 0 if row["harness"] == ARMS[0] else 1
                row["judged_by"] = "clave"
            results.write_text(json.dumps(payload), encoding="utf-8")
            good = self._run("check", str(results))
            self.assertEqual(good.returncode, 0, good.stdout)
            self.assertIn("conforme", good.stdout)

    def test_check_reports_a_broken_file_without_a_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "roto.json"
            broken.write_text("{no es json", encoding="utf-8")
            done = self._run("check", str(broken))
            self.assertEqual(done.returncode, 2)
            self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
