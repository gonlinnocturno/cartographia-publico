from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.task_manifest import ManifestError, load_queue, resolve_worktree_path, validate_manifest


def valid_data() -> dict[str, object]:
    return {
        "schema_version": 1, "task_id": "roadmap-7.3", "phase": "7.3",
        "title": "isolated task", "owner": "sol", "base_branch": "main",
        "branch": "codex/example", "worktree": {"path": "../cartographia_worktrees/example"},
        "scope": ["tools/example.py"], "judge": ["python -m unittest"],
        "artifacts": ["report.json"], "status": "ready", "agents": {"claude-code": "standby"},
    }


class TaskManifestTests(unittest.TestCase):
    def test_valid_manifest_is_normalized(self) -> None:
        manifest = validate_manifest(valid_data())
        self.assertEqual(manifest.task_id, "roadmap-7.3")
        self.assertEqual(manifest.scope, ("tools/example.py",))
        self.assertEqual(manifest.agents["claude-code"], "standby")

    def test_missing_field_is_rejected(self) -> None:
        data = valid_data()
        del data["judge"]
        with self.assertRaisesRegex(ManifestError, "missing required fields: judge"):
            validate_manifest(data)

    def test_unsafe_worktree_is_rejected(self) -> None:
        data = valid_data()
        data["worktree"] = {"path": "C:/outside"}
        with self.assertRaisesRegex(ManifestError, "relative sibling path"):
            validate_manifest(data)

    def test_queue_stays_beside_queue_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "task.json").write_text(json.dumps(valid_data()), encoding="utf-8")
            queue = root / "queue.json"
            queue.write_text(json.dumps({"schema_version": 1, "manifests": ["task.json"]}), encoding="utf-8")
            self.assertEqual(load_queue(queue), (root / "task.json",))

    def test_queue_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            queue = root / "queue.json"
            queue.write_text(json.dumps({"schema_version": 1, "manifests": ["../task.json"]}), encoding="utf-8")
            with self.assertRaisesRegex(ManifestError, "beside queue.json"):
                load_queue(queue)

    def test_worktree_resolves_to_sibling_directory(self) -> None:
        root = Path("repo").resolve()
        expected = (root.parent / "cartographia_worktrees" / "example").resolve()
        self.assertEqual(resolve_worktree_path(root, "../cartographia_worktrees/example"), expected)


if __name__ == "__main__":
    unittest.main()
