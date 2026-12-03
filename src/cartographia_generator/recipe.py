from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from . import SUPPORTED_CATEGORIES

DEFAULT_FINISH = {
    "voxel_mm": 0.55,
    "base_thickness_mm": 0.8,
    "medium_detail_mm": 0.18,
    "micro_detail_mm": 0.06,
    "detail_scale_mm": 2.4,
    "micro_scale_mm": 0.7,
    "flat_bottom": True,
    "single_shell": True,
    "max_triangles": 600000,
    "morphology_close": 1,
}


def load_recipe(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    raw = json.loads(source.read_text(encoding="utf-8"))
    raw["_source_path"] = str(source.resolve())
    return normalize_recipe(raw)


def normalize_recipe(raw: dict[str, Any]) -> dict[str, Any]:
    recipe = dict(raw)
    recipe.setdefault("schema", "cartographia.recipe/2")
    recipe.setdefault("name", f"CH_{recipe.get('category', 'Generated')}")
    recipe.setdefault("category", "rock_formation")
    recipe.setdefault("seed", 8471)
    recipe.setdefault("bounds_mm", {"width": 32.0, "depth": 28.0, "height": 24.0})
    recipe.setdefault("rules", {})
    recipe.setdefault("surface", {})
    finish = dict(DEFAULT_FINISH)
    finish.update(recipe.get("finish", {}))
    recipe["finish"] = finish
    recipe.setdefault("output", {"directory": "build", "formats": ["stl", "obj", "glb", "plan"]})
    validate_recipe(recipe)
    return recipe


def validate_recipe(recipe: dict[str, Any]) -> None:
    category = str(recipe.get("category", ""))
    if category not in SUPPORTED_CATEGORIES:
        raise ValueError(f"Categoría no soportada: {category}")
    name = str(recipe.get("name", "")).strip()
    if not name:
        raise ValueError("La receta necesita name")
    bounds = recipe.get("bounds_mm", {})
    dims = [float(bounds.get(k, 0.0)) for k in ("width", "depth", "height")]
    if min(dims) <= 0 or max(dims) > 500:
        raise ValueError("bounds_mm debe contener dimensiones positivas y menores de 500 mm")
    voxel = float(recipe.get("finish", {}).get("voxel_mm", 0.0))
    if not 0.08 <= voxel <= 3.0:
        raise ValueError("finish.voxel_mm debe estar entre 0.08 y 3.0 mm")
    if float(recipe.get("finish", {}).get("base_thickness_mm", 0.0)) < 0:
        raise ValueError("base_thickness_mm no puede ser negativo")
    formats = [str(x).lower() for x in recipe.get("output", {}).get("formats", [])]
    allowed = {"stl", "obj", "ply", "glb", "plan", "json"}
    unknown = sorted(set(formats) - allowed)
    if unknown:
        raise ValueError(f"Formatos desconocidos: {unknown}")
