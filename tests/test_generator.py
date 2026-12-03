from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path

from cartographia_generator import SUPPORTED_CATEGORIES
from cartographia_generator.geometry import build_mesh
from cartographia_generator.plan import generate_plan
from cartographia_generator.recipe import load_recipe, normalize_recipe
from cartographia_generator.selection import (
    candidate_recipe,
    evaluate_candidate,
    select_candidates,
)

ROOT = Path(__file__).resolve().parents[1]


class GeneratorTests(unittest.TestCase):
    def test_all_recipe_files_exist_and_validate(self):
        for category in SUPPORTED_CATEGORIES:
            with self.subTest(category=category):
                recipe = load_recipe(ROOT / "recipes" / f"{category}.json")
                plan = generate_plan(recipe)
                self.assertEqual(plan["category"], category)
                self.assertGreater(
                    len(plan.get("instances", [])) + len(plan["primitives"]) + len(plan["curves"]) + len(plan["terrain"]), 0
                )

    def test_deterministic_plans(self):
        for category in SUPPORTED_CATEGORIES:
            recipe = load_recipe(ROOT / "recipes" / f"{category}.json")
            a = generate_plan(recipe)
            b = generate_plan(recipe)
            self.assertEqual(a, b)

    def test_seed_changes_plan(self):
        recipe = load_recipe(ROOT / "recipes" / "rock_formation.json")
        a = generate_plan(recipe)
        recipe["seed"] += 1
        b = generate_plan(recipe)
        self.assertNotEqual(a["primitives"], b["primitives"])

    def test_all_categories_build_draft_mesh(self):
        for category in SUPPORTED_CATEGORIES:
            with self.subTest(category=category):
                recipe = load_recipe(ROOT / "recipes" / f"{category}.json")
                plan = generate_plan(recipe)
                mesh, report = build_mesh(plan, voxel_override_mm=1.4)
                self.assertGreater(len(mesh.faces), 20)
                self.assertTrue(report["bounds_ok"])
                self.assertEqual(report["components"], 1)

    def test_optional_master_asset_instance(self):
        # Usa un asset generado por trimesh para comprobar el puente sin archivos externos.
        import trimesh
        with tempfile.TemporaryDirectory() as td:
            asset = Path(td) / "master.stl"
            trimesh.creation.box(extents=[4, 4, 4]).export(asset)
            recipe = normalize_recipe({
                "name": "instance_test", "category": "rock_formation", "seed": 3,
                "bounds_mm": {"width": 20, "depth": 20, "height": 12},
                "rules": {"main_count": 1, "debris_count": 0, "crack_count": 0},
                "instances": [{"source_file": str(asset), "center_mm": [0,0,2], "nominal_size_mm": [4,4,4]}],
                "finish": {"voxel_mm": 1.2}, "output": {"directory": td, "formats": ["stl"]},
            })
            plan = generate_plan(recipe)
            mesh, report = build_mesh(plan)
            self.assertGreater(report["triangles"], 20)

    def test_candidate_seeds_are_deterministic_and_unique(self):
        recipe = load_recipe(ROOT / "recipes" / "rock_formation.json")
        first = [candidate_recipe(recipe, index) for index in range(6)]
        second = [candidate_recipe(recipe, index) for index in range(6)]
        self.assertEqual(first, second)
        self.assertEqual(first[0]["seed"], recipe["seed"])
        self.assertEqual(len({item["seed"] for item in first}), 6)
        self.assertEqual(recipe["name"], "CH_RockFormation_8471")

    def test_candidate_selection_is_deterministic(self):
        recipe = normalize_recipe({
            "name": "selection_test",
            "category": "rock_formation",
            "seed": 41,
            "bounds_mm": {"width": 20, "depth": 18, "height": 14},
            "rules": {"main_count": 2, "debris_count": 2, "crack_count": 1},
            "finish": {"voxel_mm": 1.4},
            "output": {"directory": "build/test", "formats": ["stl"]},
        })
        evaluations = [evaluate_candidate(recipe, index, 1.4) for index in range(4)]
        first = select_candidates(evaluations, 2)
        second = select_candidates(evaluations, 2)
        self.assertEqual([item.seed for item, _, _ in first], [item.seed for item, _, _ in second])
        self.assertEqual(len(first), 2)
        self.assertTrue(all(item.report["bounds_ok"] for item, _, _ in first))
        self.assertTrue(all(item.report["components"] == 1 for item, _, _ in first))
        self.assertTrue(all(item.metrics["triangle_budget_ok"] for item, _, _ in first))


if __name__ == "__main__":
    unittest.main()
