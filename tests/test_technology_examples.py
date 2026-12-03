from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from technology_examples_manifest import EXPECTED_CATEGORIES, SPECS, rows


class TechnologyExamplesManifestTests(unittest.TestCase):
    def test_manifest_covers_two_variants_for_all_categories(self) -> None:
        expanded = rows()
        counts = Counter(str(row["category"]) for row in expanded)
        self.assertEqual(len(expanded), 24)
        self.assertEqual(set(counts), EXPECTED_CATEGORIES)
        self.assertTrue(all(count == 2 for count in counts.values()))
        self.assertEqual(len({str(row["filename"]) for row in expanded}), 24)
        self.assertEqual(len({(row["category"], row["seed"]) for row in expanded}), 24)

    def test_specs_have_recipe_and_a_declared_real_technology(self) -> None:
        self.assertEqual(len(SPECS), 12)
        for spec in SPECS:
            with self.subTest(category=spec.category):
                self.assertTrue((ROOT / "recipes" / f"{spec.category}.json").is_file())
                self.assertTrue(spec.technology.startswith("Houdini "))
                self.assertGreater(len(spec.algorithm), 20)
                self.assertEqual(len(spec.seeds), 2)
                self.assertNotEqual(spec.seeds[0], spec.seeds[1])


if __name__ == "__main__":
    unittest.main()
