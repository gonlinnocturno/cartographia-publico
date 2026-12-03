from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cartographia_generator import SUPPORTED_CATEGORIES
from cartographia_generator.geometry import build_mesh
from cartographia_generator.plan import generate_plan
from cartographia_generator.recipe import load_recipe
from tools.validate_geometry import validate_categories, validate_stl

ROOT = Path(__file__).resolve().parents[1]


class GeometryValidationTests(unittest.TestCase):
    def test_all_categories_are_printable_at_ci_resolution(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            for category in SUPPORTED_CATEGORIES:
                with self.subTest(category=category):
                    recipe_path = ROOT / "recipes" / f"{category}.json"
                    recipe = load_recipe(recipe_path)
                    mesh, _ = build_mesh(
                        generate_plan(recipe),
                        voxel_override_mm=1.4,
                    )
                    directory = (
                        "rock_formation_035"
                        if category == "rock_formation"
                        else category
                    )
                    stl_path = output / directory / f"{recipe['name']}.stl"
                    stl_path.parent.mkdir(parents=True, exist_ok=True)
                    mesh.export(stl_path)
                    result = validate_stl(stl_path, recipe_path)
                    self.assertTrue(result["watertight"])
                    self.assertEqual(result["components"], 1)
                    self.assertTrue(result["dimensions_ok"])
                    self.assertTrue(result["ok"])
            report = validate_categories(ROOT / "recipes", [output])
            self.assertTrue(report["ok"])
            self.assertEqual(len(report["items"]), len(SUPPORTED_CATEGORIES))


if __name__ == "__main__":
    unittest.main()
