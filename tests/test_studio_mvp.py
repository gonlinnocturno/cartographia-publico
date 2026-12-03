from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import orchestrator.app as app  # noqa: E402


def _record(job_id: str, seed: int, triangles: int) -> dict:
    report = {
        "watertight": True,
        "components": 1,
        "bounds_ok": True,
        "triangles": triangles,
        "volume_mm3": 1000.0 + seed,
        "dimensions_mm": {"width": 20.0, "depth": 18.0, "height": 12.0},
        "voxel_mm": 0.55,
    }
    return {
        "id": job_id,
        "state": "succeeded",
        "stage": "pipeline",
        "created_at": float(seed),
        "recipe": {"category": "rock_formation", "seed": seed},
        "preview_glb": f"build/{job_id}/piece.glb",
        "result": {
            "core": {
                "plan": f"piece-{seed}",
                "report": report,
                "provenance": {
                    "generator_version": "5.1.0",
                    "recipe_digest": f"digest-{seed}",
                    "seed": seed,
                },
            }
        },
    }


class FakeStore:
    def __init__(self, records: list[dict]) -> None:
        self.records = {record["id"]: record for record in records}

    def get(self, job_id: str) -> dict:
        if job_id not in self.records:
            raise app.JobNotFound(job_id)
        return self.records[job_id]

    def list_jobs(self, limit: int, state: str | None = None) -> list[dict]:
        values = list(self.records.values())
        if state is not None:
            values = [record for record in values if record["state"] == state]
        return values[:limit]


class StudioMvpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_store = app.STORE
        app.STORE = FakeStore([_record("job-a", 1, 100), _record("job-b", 2, 125)])

    def tearDown(self) -> None:
        app.STORE = self.previous_store

    def test_recipe_catalog_contains_all_supported_categories(self):
        catalog = app.recipe_catalog()
        self.assertEqual(catalog["version"], "5.1.0")
        self.assertEqual(
            {item["category"] for item in catalog["items"]},
            set(app.SUPPORTED_CATEGORIES),
        )
        self.assertTrue(all(item["digest"] for item in catalog["items"]))

    def test_recipe_detail_returns_real_category_parameters(self):
        detail = app.recipe_detail("temple_ruins")
        self.assertEqual(detail["category"], "temple_ruins")
        self.assertEqual(detail["recipe"]["category"], "temple_ruins")
        self.assertTrue(detail["recipe"]["rules"])
        self.assertTrue(detail["recipe"]["surface"])
        self.assertNotIn("_source_path", detail["recipe"])

    def test_vendored_three_entrypoint_exists(self):
        build_dir = ROOT / "orchestrator" / "static" / "vendor" / "three" / "build"
        entrypoint = build_dir / "three.module.min.js"
        core = build_dir / "three.core.min.js"
        self.assertTrue(entrypoint.is_file())
        self.assertTrue(core.is_file())
        self.assertGreater(entrypoint.stat().st_size, 300_000)
        self.assertGreater(core.stat().st_size, 300_000)
        html = (ROOT / "orchestrator" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"three":"./vendor/three/build/three.module.min.js?v=0.185.1"', html)

    def test_history_is_summarized_for_the_studio(self):
        history = app.job_history(limit=10)
        self.assertEqual([item["id"] for item in history["items"]], ["job-a", "job-b"])
        self.assertEqual(history["items"][0]["metrics"]["components"], 1)
        self.assertEqual(history["items"][0]["provenance"]["generator_version"], "5.1.0")

    def test_compare_returns_metrics_and_deltas_from_first_variant(self):
        comparison = app.compare_jobs("job-a,job-b")
        self.assertEqual(comparison["baseline_id"], "job-a")
        self.assertEqual(comparison["deltas_from_baseline"][0]["triangles_delta"], 0.0)
        self.assertEqual(comparison["deltas_from_baseline"][1]["triangles_delta"], 25.0)
        self.assertEqual(comparison["deltas_from_baseline"][1]["volume_mm3_delta"], 1.0)

    def test_compare_requires_two_distinct_jobs(self):
        with self.assertRaises(app.HTTPException) as context:
            app.compare_jobs("job-a")
        self.assertEqual(context.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
