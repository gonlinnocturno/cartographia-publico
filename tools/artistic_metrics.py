#!/usr/bin/env python
"""Métricas de calidad artística de una malla (ROADMAP 2.5).

`watertight` + `una componente` + `dentro de límites` solo miden **si la pieza
se puede imprimir**. Una losa plana y vacía pasa esos tres filtros. Estas
métricas miden si la pieza además **tiene algo que mirar**, y están calibradas
contra fallos reales observados en el banco de 24 ejemplos:

- `terrain` v01/v02 salieron como losas planas sin relieve → `relief_*` ≈ 0.
- `plants` / `roots` salieron como placas casi desnudas → `feature_coverage` ≈ 0.
- v01 y v02 de casi todas las categorías salieron indistinguibles → sirve
  `variant_divergence` entre dos mallas.
- `rock_formation` se lee como dos esferas con ruido → `convexity` alta y
  `silhouette_complexity` baja.

    python tools/artistic_metrics.py samples/generated --json
    python tools/artistic_metrics.py build/technology_examples --min-score 35

No sustituye el juicio artístico humano: señala piezas sospechosas de ser
genéricas o vacías, que es un problema objetivable. No dictamina buen gusto.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage

from preview_render import _load_mesh, _mesh_sources, silhouette_mask

SILHOUETTE_AZIMUTHS = (35.0, 125.0, 215.0, 305.0)
AXIS_TOLERANCE_DEG = 6.0
SHARP_EDGE_DEG = 32.0
# Pesos del compuesto: provisionales, documentados en docs/ARTISTIC_METRICS.md.
SCORE_WEIGHTS = {
    "relief_volume_ratio": 0.26,
    "feature_coverage": 0.22,
    "silhouette_complexity_norm": 0.20,
    "detail_richness": 0.16,
    "non_convexity": 0.16,
}


def _occupancy(mesh: trimesh.Trimesh, levels: int = 64) -> tuple[np.ndarray, float]:
    """Rejilla booleana de ocupación y su paso, con altura en el eje Z."""
    extents = np.asarray(mesh.extents, dtype=float)
    pitch = max(float(extents.max()) / max(levels, 8), 1e-6)
    grid = np.asarray(mesh.voxelized(pitch).fill().matrix, dtype=bool)
    if grid.ndim != 3 or not grid.any():
        raise ValueError("La voxelización no produjo ocupación")
    return grid, pitch


def _surface_relief(grid: np.ndarray) -> float:
    """Ondulación de la superficie superior, para piezas de cobertura total.

    Necesario porque `_relief` mide relieve como "lo que sobresale de una peana
    estrecha", y una categoría tipo `terrain` cubre toda la huella a cada altura:
    su relieve legítimo es la variación del mapa de alturas, no un saliente.
    """
    occupied = grid.any(axis=2)
    if not occupied.any() or grid.shape[2] < 2:
        return 0.0
    # Último nivel ocupado por columna = mapa de alturas.
    top = grid.shape[2] - 1 - np.argmax(grid[:, :, ::-1], axis=2)
    heights = top[occupied].astype(float)
    return round(float(heights.std()) / float(grid.shape[2]), 6)


def _relief(grid: np.ndarray) -> dict[str, float]:
    """Separa la peana del relieve: la peana es la franja basal más ancha."""
    per_level = grid.reshape(-1, grid.shape[2]).sum(axis=0).astype(float)
    if not per_level.any():
        return {
            "relief_volume_ratio": 0.0,
            "relief_height_ratio": 0.0,
            "feature_coverage": 0.0,
            "surface_relief_ratio": 0.0,
        }
    widest = float(per_level.max())
    # Primer nivel (subiendo desde abajo) cuya sección cae a menos de la mitad
    # de la más ancha: por encima ya no es peana, es relieve.
    threshold = widest * 0.5
    base_top = 0
    for level in range(len(per_level)):
        if per_level[level] < threshold:
            base_top = level
            break
    else:
        base_top = len(per_level)  # todo el volumen es peana: relieve nulo

    total = float(per_level.sum())
    relief_cells = float(per_level[base_top:].sum())
    height_levels = int((per_level > 0).sum())
    relief_levels = int((per_level[base_top:] > 0).sum())

    footprint = grid.any(axis=2).sum()
    feature_footprint = grid[:, :, base_top:].any(axis=2).sum() if base_top < grid.shape[2] else 0
    return {
        "relief_volume_ratio": round(relief_cells / total, 6) if total else 0.0,
        "relief_height_ratio": round(relief_levels / height_levels, 6) if height_levels else 0.0,
        "feature_coverage": round(float(feature_footprint) / float(footprint), 6)
        if footprint
        else 0.0,
        "surface_relief_ratio": _surface_relief(grid),
    }


def _silhouette(mesh: trimesh.Trimesh, resolution: int) -> dict[str, float]:
    """Complejidad de silueta y cuánto cambia al girar la pieza."""
    complexities: list[float] = []
    masks: list[np.ndarray] = []
    for azim in SILHOUETTE_AZIMUTHS:
        mask = silhouette_mask(mesh, resolution=resolution, azim_deg=azim)
        area = float(mask.sum())
        if area < 4.0:
            continue
        border = mask & ~ndimage.binary_erosion(mask)
        perimeter = float(border.sum())
        # Cociente isoperimétrico: 1.0 = círculo. Mayor = contorno más recortado.
        complexities.append(perimeter * perimeter / (4.0 * math.pi * area))
        masks.append(mask)
    if not complexities:
        return {"silhouette_complexity": 0.0, "silhouette_view_variance": 0.0}

    variance = 0.0
    if len(masks) > 1:
        reference = masks[0]
        overlaps = [
            float((mask & reference).sum()) / float((mask | reference).sum())
            for mask in masks[1:]
        ]
        variance = 1.0 - float(np.mean(overlaps))  # 0 = idéntica desde todo ángulo
    return {
        "silhouette_complexity": round(float(np.mean(complexities)), 6),
        "silhouette_view_variance": round(variance, 6),
    }


def _surface(mesh: trimesh.Trimesh) -> dict[str, float]:
    """Convexidad, desarrollo de superficie y riqueza de aristas."""
    normals = np.asarray(mesh.face_normals, dtype=float)
    areas = np.asarray(mesh.area_faces, dtype=float)
    total_area = float(areas.sum()) or 1.0
    aligned = (np.abs(normals) > math.cos(math.radians(AXIS_TOLERANCE_DEG))).any(axis=1)
    axis_fraction = float(areas[aligned].sum()) / total_area

    convexity = 0.0
    area_development = 0.0
    try:
        hull = mesh.convex_hull
        if mesh.is_volume and hull.volume > 1e-9:
            convexity = float(abs(mesh.volume) / hull.volume)
        if hull.area > 1e-9:
            area_development = float(mesh.area / hull.area)
    except Exception:  # cascos degenerados: se informa 0, no se rompe el lote
        pass

    angles = np.degrees(np.asarray(mesh.face_adjacency_angles, dtype=float))
    if len(angles):
        sharp_fraction = float((angles > SHARP_EDGE_DEG).mean())
        histogram, _ = np.histogram(angles, bins=18, range=(0.0, 90.0))
        probability = histogram / max(histogram.sum(), 1)
        nonzero = probability[probability > 0]
        entropy = float(-(nonzero * np.log(nonzero)).sum() / math.log(len(histogram)))
    else:
        sharp_fraction = 0.0
        entropy = 0.0
    return {
        "convexity": round(convexity, 6),
        "area_development": round(area_development, 6),
        "axis_aligned_area_fraction": round(axis_fraction, 6),
        "sharp_edge_fraction": round(sharp_fraction, 6),
        "dihedral_entropy": round(entropy, 6),
    }


def metrics_for(mesh: trimesh.Trimesh, *, resolution: int = 224) -> dict[str, float]:
    """Todas las métricas de una malla, más el compuesto provisional 0-100."""
    grid, pitch = _occupancy(mesh)
    values: dict[str, float] = {"voxel_probe_mm": round(pitch, 6)}
    values.update(_relief(grid))
    values.update(_silhouette(mesh, resolution))
    values.update(_surface(mesh))

    # Normalizaciones acotadas para el compuesto (ver docs/ARTISTIC_METRICS.md).
    # El relieve se puede ganar de dos formas legítimas y excluyentes según la
    # categoría: salientes sobre una peana (roca, templo) u ondulación de una
    # superficie de cobertura total (terreno). Se toma la mejor de las dos.
    relief_credit = max(
        values["relief_volume_ratio"] / 0.45,
        values["surface_relief_ratio"] / 0.22,
    )
    normalized = {
        "relief_volume_ratio": min(relief_credit, 1.0),
        "feature_coverage": min(values["feature_coverage"] / 0.55, 1.0),
        "silhouette_complexity_norm": min(
            max(values["silhouette_complexity"] - 1.0, 0.0) / 1.6, 1.0
        ),
        "detail_richness": min(
            0.5 * values["sharp_edge_fraction"] / 0.35 + 0.5 * values["dihedral_entropy"] / 0.75,
            1.0,
        ),
        "non_convexity": min(max(1.0 - values["convexity"], 0.0) / 0.55, 1.0),
    }
    values["artistic_score"] = round(
        100.0 * sum(SCORE_WEIGHTS[key] * normalized[key] for key in SCORE_WEIGHTS), 3
    )
    return values


def variant_divergence(first: dict[str, float], second: dict[str, float]) -> float:
    """Cuánto se diferencian dos variantes: 0 = clones, 1 = muy distintas."""
    keys = (
        "relief_volume_ratio",
        "feature_coverage",
        "silhouette_complexity",
        "convexity",
        "area_development",
        "sharp_edge_fraction",
    )
    a = np.asarray([float(first.get(key, 0.0)) for key in keys])
    b = np.asarray([float(second.get(key, 0.0)) for key in keys])
    scale = np.maximum(np.abs(a) + np.abs(b), 1e-9)
    return round(float(np.mean(np.abs(a - b) / scale) * 2.0), 6)


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Métricas de calidad artística de mallas (más allá de watertight)."
    )
    command.add_argument("target", type=Path, help="archivo de malla o carpeta")
    command.add_argument("--resolution", type=int, default=224)
    command.add_argument("--json", action="store_true", help="volcado JSON completo")
    command.add_argument(
        "--min-score",
        type=float,
        default=None,
        help="devuelve código 1 si alguna pieza baja de este compuesto",
    )
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    sources = _mesh_sources(args.target)

    rows: list[dict[str, object]] = []
    for source in sources:
        mesh = _load_mesh(source)
        label = source.parent.name if source.parent != args.target else source.stem
        values = metrics_for(mesh, resolution=args.resolution)
        rows.append({"label": label, "file": source.name, **values})

    if args.json:
        print(json.dumps({"items": rows}, indent=2, ensure_ascii=False))
    else:
        header = f"{'pieza':<18}{'score':>7}{'relieve':>9}{'cobertura':>11}{'silueta':>9}{'convex':>8}"
        print(header)
        print("-" * len(header))
        for row in sorted(rows, key=lambda item: float(item["artistic_score"])):
            print(
                f"{str(row['label']):<18}"
                f"{float(row['artistic_score']):>7.1f}"
                f"{float(row['relief_volume_ratio']):>9.3f}"
                f"{float(row['feature_coverage']):>11.3f}"
                f"{float(row['silhouette_complexity']):>9.2f}"
                f"{float(row['convexity']):>8.3f}"
            )

    if args.min_score is not None:
        below = [row for row in rows if float(row["artistic_score"]) < args.min_score]
        if below:
            names = ", ".join(str(row["label"]) for row in below)
            print(f"\n! {len(below)} pieza(s) por debajo de {args.min_score}: {names}")
            return 1
        print(f"\nok todas las piezas alcanzan {args.min_score}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
