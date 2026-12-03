from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import trimesh

from tools.filter_bits_sol import filter_bits


class FilterBitsSolTests(unittest.TestCase):
    def test_keeps_valid_bit_and_discards_degenerate_mesh(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "input"
            target = root / "output"
            source.mkdir()
            target.mkdir()

            good = trimesh.creation.box(extents=(2.0, 3.0, 4.0))
            good.export(source / "good.stl")
            degenerate = trimesh.Trimesh(
                vertices=((0, 0, 0), (1, 0, 0), (0, 1, 0)),
                faces=((0, 1, 2),),
                process=False,
            )
            degenerate.export(source / "degenerate.stl")
            trimesh.creation.box(extents=(1, 1, 1)).export(target / "stale.stl")

            summary = filter_bits(source, target, min_volume_mm3=10.0)

            self.assertEqual(summary["accepted"], 1)
            self.assertEqual(summary["discarded"], 1)
            self.assertEqual(
                sorted(path.name for path in target.glob("*.stl")),
                ["good.stl"],
            )
            items = {item["file"]: item for item in summary["items"]}
            self.assertTrue(items["good.stl"]["accepted"])
            self.assertAlmostEqual(items["good.stl"]["volume_mm3"], 24.0)
            self.assertFalse(items["degenerate.stl"]["accepted"])
            self.assertIn("not_watertight", items["degenerate.stl"]["reasons"])

    def test_rejects_invalid_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(NotADirectoryError):
                filter_bits(root / "missing", root / "output", 0)
            with self.assertRaises(ValueError):
                filter_bits(root, root, 0)
            with self.assertRaises(ValueError):
                filter_bits(root, root / "output", -0.1)


if __name__ == "__main__":
    unittest.main()
