"""Valida con trimesh los 24 STL del banco de tecnologías."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh

from technology_examples_manifest import EXPECTED_CATEGORIES, rows


REPO = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", default="build/technology_examples")
    parser.add_argument("--report", default=None)
    return parser.parse_args()


def recipe_bounds(category: str) -> np.ndarray:
    data = json.loads((REPO / "recipes" / f"{category}.json").read_text(encoding="utf-8"))
    bounds = data["bounds_mm"]
    return np.array([bounds["width"], bounds["depth"], bounds["height"]], dtype=float)


def validate(directory: Path) -> dict[str, object]:
    expected = rows()
    failures: list[str] = []
    examples: list[dict[str, object]] = []
    counts = Counter()
    for row in expected:
        category = str(row["category"])
        path = directory / str(row["filename"])
        counts[category] += 1
        if not path.is_file():
            failures.append(f"falta {path.name}")
            continue
        loaded = trimesh.load_mesh(path, process=True)
        if not isinstance(loaded, trimesh.Trimesh):
            failures.append(f"{path.name}: no es Trimesh")
            continue
        components = loaded.split(only_watertight=False)
        dimensions = np.asarray(loaded.extents, dtype=float)
        limits = recipe_bounds(category)
        tolerance = 0.40
        watertight = bool(loaded.is_watertight)
        one_component = len(components) == 1
        dimensions_ok = bool(np.all(dimensions <= limits + tolerance))
        positive_volume = bool(np.isfinite(loaded.volume) and loaded.volume > 0)
        if not watertight:
            failures.append(f"{path.name}: no watertight")
        if not one_component:
            failures.append(f"{path.name}: {len(components)} componentes")
        if not dimensions_ok:
            failures.append(
                f"{path.name}: dims {dimensions.tolist()} exceden {limits.tolist()}"
            )
        if not positive_volume:
            failures.append(f"{path.name}: volumen no positivo")
        examples.append(
            {
                **row,
                "stl": str(path.relative_to(REPO)).replace("\\", "/"),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
                "vertices": int(len(loaded.vertices)),
                "triangles": int(len(loaded.faces)),
                "components": len(components),
                "watertight": watertight,
                "winding_consistent": bool(loaded.is_winding_consistent),
                "volume_mm3": float(loaded.volume),
                "dimensions_mm": [float(value) for value in dimensions],
                "recipe_limits_mm": [float(value) for value in limits],
                "dimensions_ok": dimensions_ok,
                "z_min_mm": float(loaded.bounds[0, 2]),
                "z_max_mm": float(loaded.bounds[1, 2]),
            }
        )
        print(
            f"OK {category:15s} v{row['variant']:02d} "
            f"watertight={watertight} comps={len(components)} "
            f"tris={len(loaded.faces):7d} dims="
            + "x".join(f"{value:.2f}" for value in dimensions)
        )

    categories_ok = set(counts) == EXPECTED_CATEGORIES and all(
        counts[category] == 2 for category in EXPECTED_CATEGORIES
    )
    if not categories_ok:
        failures.append(f"cobertura incorrecta: {dict(counts)}")
    report: dict[str, object] = {
        "schema": "cartographia.technology-examples-validation/1",
        "directory": str(directory.relative_to(REPO)).replace("\\", "/"),
        "expected_examples": 24,
        "validated_examples": len(examples),
        "category_count": len(counts),
        "two_per_category": categories_ok,
        "watertight_count": sum(bool(item["watertight"]) for item in examples),
        "single_component_count": sum(item["components"] == 1 for item in examples),
        "dimensions_ok_count": sum(bool(item["dimensions_ok"]) for item in examples),
        "triangle_total": sum(int(item["triangles"]) for item in examples),
        "volume_total_mm3": sum(float(item["volume_mm3"]) for item in examples),
        "failures": failures,
        "examples": examples,
    }
    return report


def main() -> None:
    args = parse_args()
    directory = Path(args.directory)
    if not directory.is_absolute():
        directory = (REPO / directory).resolve()
    report = validate(directory)
    output = (
        Path(args.report).resolve()
        if args.report
        else directory / "trimesh_report.json"
    )
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "validated_examples",
                    "category_count",
                    "two_per_category",
                    "watertight_count",
                    "single_component_count",
                    "dimensions_ok_count",
                    "triangle_total",
                    "volume_total_mm3",
                    "failures",
                )
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    if report["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
