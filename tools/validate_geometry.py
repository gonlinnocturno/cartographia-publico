from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

import trimesh

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from cartographia_generator import SUPPORTED_CATEGORIES
from cartographia_generator.recipe import load_recipe


def _portable_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def validate_stl(stl_path: str | Path, recipe_path: str | Path) -> dict[str, Any]:
    stl = Path(stl_path).resolve()
    recipe_source = Path(recipe_path).resolve()
    recipe = load_recipe(recipe_source)
    mesh = trimesh.load_mesh(stl, process=True)
    components = len(mesh.split(only_watertight=False))
    dimensions = [float(value) for value in mesh.extents]
    target = recipe["bounds_mm"]
    target_dimensions = [
        float(target["width"]),
        float(target["depth"]),
        float(target["height"]),
    ]
    dimensions_ok = all(
        actual <= maximum + 1e-6
        for actual, maximum in zip(dimensions, target_dimensions)
    )
    result = {
        "category": recipe["category"],
        "name": recipe["name"],
        "recipe": _portable_path(recipe_source),
        "stl": _portable_path(stl),
        "bytes": stl.stat().st_size,
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
        "components": int(components),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "volume_mm3": float(mesh.volume),
        "dimensions_mm": {
            "width": dimensions[0],
            "depth": dimensions[1],
            "height": dimensions[2],
        },
        "target_bounds_mm": {
            "width": target_dimensions[0],
            "depth": target_dimensions[1],
            "height": target_dimensions[2],
        },
        "dimensions_ok": bool(dimensions_ok),
    }
    result["ok"] = bool(
        result["watertight"]
        and result["components"] == 1
        and result["dimensions_ok"]
    )
    return result


def _recipe_index(recipe_directory: Path) -> dict[str, Path]:
    recipes: dict[str, Path] = {}
    for recipe_path in sorted(recipe_directory.glob("*.json")):
        recipe = load_recipe(recipe_path)
        recipes[recipe["category"]] = recipe_path
    return recipes


def _stl_index(
    input_roots: Iterable[Path],
    recipes: dict[str, Path],
) -> dict[str, Path]:
    categories_by_name = {
        load_recipe(recipe_path)["name"]: category
        for category, recipe_path in recipes.items()
    }
    files: dict[str, Path] = {}
    for root in input_roots:
        for stl in sorted(root.rglob("*.stl")):
            category = stl.parent.name
            if category not in SUPPORTED_CATEGORIES:
                category = categories_by_name.get(stl.stem, "")
            if category in SUPPORTED_CATEGORIES:
                if category in files:
                    raise ValueError(
                        f"Más de un STL para {category}: {files[category]} y {stl}"
                    )
                files[category] = stl
    return files


def validate_categories(
    recipe_directory: str | Path,
    input_roots: Iterable[str | Path],
    categories: Iterable[str] = SUPPORTED_CATEGORIES,
) -> dict[str, Any]:
    requested = tuple(categories)
    unknown = sorted(set(requested) - set(SUPPORTED_CATEGORIES))
    if unknown:
        raise ValueError(f"Categorías desconocidas: {unknown}")
    recipes = _recipe_index(Path(recipe_directory).resolve())
    stls = _stl_index(
        (Path(root).resolve() for root in input_roots),
        recipes,
    )
    missing_recipes = [category for category in requested if category not in recipes]
    missing_stls = [category for category in requested if category not in stls]
    if missing_recipes or missing_stls:
        raise FileNotFoundError(
            f"Faltan recetas={missing_recipes or 'ninguna'}, "
            f"STL={missing_stls or 'ninguno'}"
        )
    items = [
        validate_stl(stls[category], recipes[category])
        for category in requested
    ]
    return {
        "schema": "cartographia.geometry-validation/1",
        "categories": list(requested),
        "ok": all(item["ok"] for item in items),
        "items": items,
    }


def print_table(report: dict[str, Any]) -> None:
    header = (
        f"{'categoría':<18} {'water':>5} {'comp':>4} {'dims mm':>28} "
        f"{'triángulos':>10} {'volumen mm³':>13} {'ok':>4}"
    )
    print(header)
    print("-" * len(header))
    for item in report["items"]:
        dims = item["dimensions_mm"]
        dims_text = (
            f"{dims['width']:.3f}×{dims['depth']:.3f}×{dims['height']:.3f}"
        )
        print(
            f"{item['category']:<18} {str(item['watertight']):>5} "
            f"{item['components']:>4} {dims_text:>28} "
            f"{item['triangles']:>10} {item['volume_mm3']:>13.3f} "
            f"{str(item['ok']):>4}"
        )


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Valida STL de Cartographia contra sus recetas."
    )
    command.add_argument(
        "--recipes",
        type=Path,
        default=ROOT / "recipes",
        help="Directorio de recetas JSON.",
    )
    command.add_argument(
        "--input",
        type=Path,
        action="append",
        required=True,
        help="Raíz de salidas; se puede repetir.",
    )
    command.add_argument(
        "--categories",
        default=",".join(SUPPORTED_CATEGORIES),
        help="Categorías separadas por comas.",
    )
    command.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Ruta del informe JSON agregado.",
    )
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    categories = tuple(
        category.strip()
        for category in args.categories.split(",")
        if category.strip()
    )
    try:
        report = validate_categories(args.recipes, args.input, categories)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print_table(report)
        print(f"\nInforme: {args.output.resolve()}")
        return 0 if report["ok"] else 2
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
