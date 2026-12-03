from __future__ import annotations
from copy import deepcopy
from typing import Any
from . import VERSION
from .recipe import normalize_recipe
from .strategies import STRATEGIES


def generate_plan(recipe: dict[str, Any]) -> dict[str, Any]:
    recipe = normalize_recipe(deepcopy(recipe))
    strategy = STRATEGIES[recipe["category"]]()
    plan = strategy.build(recipe)
    plan.setdefault("schema", "cartographia.plan/2")
    plan.setdefault("version", VERSION)
    plan.setdefault("name", recipe["name"])
    plan.setdefault("category", recipe["category"])
    plan.setdefault("seed", int(recipe["seed"]))
    plan.setdefault("bounds_mm", recipe["bounds_mm"])
    plan.setdefault("instances", [])
    plan.setdefault("primitives", [])
    plan.setdefault("curves", [])
    plan.setdefault("terrain", [])
    plan.setdefault("surface", recipe.get("surface", {}))
    plan.setdefault("finish", recipe["finish"])
    plan.setdefault("output", recipe["output"])
    plan.setdefault("metadata", {})
    if recipe.get("_source_path"):
        plan["metadata"].setdefault("recipe_source", recipe["_source_path"])
    validate_plan(plan)
    return plan


def validate_plan(plan: dict[str, Any]) -> None:
    if plan.get("category") not in STRATEGIES:
        raise ValueError("Plan con categoría desconocida")
    bounds = plan.get("bounds_mm", {})
    if min(float(bounds.get(k, 0)) for k in ("width", "depth", "height")) <= 0:
        raise ValueError("Plan sin límites válidos")
    count = len(plan.get("instances", [])) + len(plan.get("primitives", [])) + len(plan.get("curves", [])) + len(plan.get("terrain", []))
    if count == 0:
        raise ValueError("El plan no contiene geometría")
    for primitive in plan.get("primitives", []):
        if primitive.get("op", "union") not in {"union", "difference"}:
            raise ValueError("Operación de primitiva inválida")
        if "kind" not in primitive:
            raise ValueError("Primitiva sin kind")
    for curve in plan.get("curves", []):
        points = curve.get("points_mm", [])
        radii = curve.get("radii_mm", [])
        if len(points) < 2 or len(radii) not in {1, len(points)}:
            raise ValueError("Curva inválida")
