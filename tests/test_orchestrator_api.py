from __future__ import annotations

import importlib
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

class OrchestratorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["CARTOGRAPHIA_DB"] = str(Path(cls.tmp.name) / "jobs.sqlite3")
        cls.module = importlib.import_module("orchestrator.app")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()
        os.environ.pop("CARTOGRAPHIA_DB", None)

    def test_create_and_status_are_backed_by_sqlite(self) -> None:
        recipe = json.loads((Path(__file__).parents[1] / "recipes" / "rock_formation.json").read_text(encoding="utf-8"))
        response = self.module.create_job(self.module.JobRequest(recipe=recipe, targets=[]))
        job_id = response["job_id"]
        self.assertEqual(response["status"], "queued")

        final = None
        for _ in range(100):
            final = self.module.job_status(job_id)
            if final["status"] in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(0.05)
        self.assertIsNotNone(final)
        self.assertEqual(final["status"], "succeeded")
        self.assertEqual(final["attempt"], 1)
        self.assertTrue(any(event["stage"] == "pipeline" for event in final["events"]))

    def test_unknown_job_returns_not_found(self) -> None:
        with self.assertRaises(self.module.HTTPException) as context:
            self.module.job_status("does-not-exist")
        self.assertEqual(context.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
