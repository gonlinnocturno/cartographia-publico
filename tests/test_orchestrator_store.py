from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from orchestrator.store import InvalidTransition, JobStore


class JobStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_create_persists_recipe_state_and_event(self) -> None:
        self.store.create("job-1", {"category": "rocks"}, ["blender"])
        reopened = JobStore(self.store.path).get("job-1")
        self.assertEqual(reopened["state"], "queued")
        self.assertEqual(reopened["recipe"]["category"], "rocks")
        self.assertEqual(reopened["events"][0]["status"], "queued")

    def test_claim_and_terminal_transition(self) -> None:
        self.store.create("job-1", {}, [])
        self.assertTrue(self.store.claim("job-1"))
        self.assertFalse(self.store.claim("job-1"))
        self.store.transition("job-1", "succeeded")
        self.assertEqual(self.store.get("job-1")["state"], "succeeded")

    def test_invalid_transition_is_rejected(self) -> None:
        self.store.create("job-1", {}, [])
        with self.assertRaises(InvalidTransition):
            self.store.transition("job-1", "succeeded")

    def test_queued_cancel_does_not_run(self) -> None:
        self.store.create("job-1", {}, [])
        self.store.request_cancel("job-1")
        self.assertEqual(self.store.get("job-1")["state"], "cancelled")
        self.assertFalse(self.store.claim("job-1"))

    def test_running_cancel_is_cooperative(self) -> None:
        self.store.create("job-1", {}, [])
        self.store.claim("job-1")
        self.store.request_cancel("job-1")
        self.assertTrue(self.store.should_cancel("job-1"))
        self.store.transition("job-1", "cancelled")

    def test_failed_job_can_retry_until_limit(self) -> None:
        self.store.create("job-1", {}, [], max_attempts=2)
        self.store.claim("job-1")
        self.store.transition("job-1", "failed")
        self.store.retry("job-1")
        self.assertEqual(self.store.get("job-1")["attempt"], 2)
        self.store.claim("job-1")
        self.store.transition("job-1", "failed")
        with self.assertRaises(InvalidTransition):
            self.store.retry("job-1")

    def test_restart_requeues_running_job(self) -> None:
        self.store.create("job-1", {}, [])
        self.store.claim("job-1")
        JobStore(self.store.path).recover_inflight()
        self.assertEqual(self.store.get("job-1")["state"], "queued")
        self.assertEqual(self.store.pending_ids(), ["job-1"])


if __name__ == "__main__":
    unittest.main()
