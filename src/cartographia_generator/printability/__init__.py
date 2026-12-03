"""Análisis de imprimibilidad: los modos de fallo de una impresora de resina.

Puerto de medida del núcleo. No depende de ninguna aplicación externa —solo
numpy, scipy y trimesh— así que corre en la CI igual que en un portátil.

Dos entradas, para dos usos distintos:

- `analyse()` — el informe completo, con el mapa de grosor incluido. Es lo que
  usa `tools/printability.py` cuando se examina una pieza a mano.
- `screen()` — solo lo que sirve para **descartar**, sin el mapa de grosor, que
  es la parte cara. Medido sobre el templo: 0,34 s a vóxel 0,45 frente a 16 s
  con el mapa a vóxel 0,2. Es lo que permite meterlo dentro de `select` sin que
  generar veinte candidatos se vuelva insoportable.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import trimesh

from .grid import (
    MAX_CELLS,
    contains,
    occupancy,
    rasterize,
    thin_mask,
    threshold_radius,
)
from .metrics import (
    DEFAULT_MIN_THICKNESS_MM,
    DEFAULT_MIN_NECK_MM2,
    DEFAULT_OVERHANG_DEG,
    DEFAULT_VOXEL_MM,
    LOAD_BEARING_FRACTION,
    MIN_TRAPPED_MM3,
    VOXEL_TO_THRESHOLD_RATIO,
    layer_analysis,
    local_thickness,
    overhangs,
    trapped_volume,
)

REPORT_SCHEMA = "cartographia.printability-report/1"

#: Vóxel del cribado rápido. Más grueso que el del informe a propósito: aquí no
#: se juzga una pieza, se comparan candidatos entre sí, y lo que hace falta es
#: que el criterio sea **el mismo para todos** y barato. Un cribado que tardara
#: cinco segundos por candidato haría que nadie lo usara, y un criterio que no se
#: usa no descarta nada.
SCREEN_VOXEL_MM = 0.45

#: Fracción de material fino a partir de la cual un candidato se descarta.
#: Política declarada como todo lo demás de este módulo.
SCREEN_MAX_THIN_FRACTION = 0.05


def analyse(
    mesh: trimesh.Trimesh,
    *,
    voxel_mm: float = DEFAULT_VOXEL_MM,
    min_thickness_mm: float = DEFAULT_MIN_THICKNESS_MM,
    overhang_deg: float = DEFAULT_OVERHANG_DEG,
    min_neck_mm2: float = DEFAULT_MIN_NECK_MM2,
) -> dict[str, Any]:
    """Informe completo de una malla. No la modifica."""
    solid, trapped_grid, origin, reliable = occupancy(mesh, voxel_mm)
    if not solid.any():
        raise ValueError("la malla no produjo vóxeles; reduce --voxel")

    # La decisión, exacta. El mapa de grosor solo se usa para describir.
    thin = float(thin_mask(solid, voxel_mm, min_thickness_mm).sum() / solid.sum())
    thickness = local_thickness(solid, voxel_mm)
    inside = thickness[solid]

    layers = layer_analysis(solid, origin, voxel_mm)
    trapped = trapped_volume(trapped_grid, voxel_mm, reliable)
    over = overhangs(mesh, overhang_deg)

    problems: list[str] = []
    if voxel_mm * VOXEL_TO_THRESHOLD_RATIO > min_thickness_mm:
        # No es un hallazgo de la pieza: es un aviso sobre la medida. Con el vóxel
        # demasiado grueso frente al umbral, el resultado de grosor no distingue.
        problems.append(
            f"resolución insuficiente: vóxel {voxel_mm} mm para un umbral de "
            f"{min_thickness_mm} mm; usa {min_thickness_mm / VOXEL_TO_THRESHOLD_RATIO:.2f} mm o menos"
        )
    if thin > 0.02:
        problems.append(
            f"{thin:.1%} del material por debajo de {min_thickness_mm} mm de grosor"
        )
    if trapped["volume_mm3"] >= MIN_TRAPPED_MM3:
        problems.append(
            f"{trapped['count']} cavidad(es) cerrada(s), {trapped['volume_mm3']} mm3 "
            "de resina atrapada"
        )
    if layers["islands"]["count"]:
        problems.append(f"{layers['islands']['count']} isla(s) sin apoyo debajo")
    if 0 < layers["min_cross_section"]["area_mm2"] < min_neck_mm2:
        problems.append(
            f"cuello de {layers['min_cross_section']['area_mm2']} mm2 en "
            f"z={layers['min_cross_section']['z_mm']} mm, con "
            f"{layers['min_cross_section']['volume_above_mm3']} mm3 encima"
        )
    if over["area_fraction"] > 0.35:
        problems.append(
            f"{over['area_fraction']:.1%} de la superficie es voladizo por debajo "
            f"de {overhang_deg}°"
        )

    return {
        "schema": REPORT_SCHEMA,
        "thresholds": {
            "voxel_mm": voxel_mm,
            "min_thickness_mm": min_thickness_mm,
            "overhang_deg": overhang_deg,
            "min_neck_mm2": min_neck_mm2,
            "declared_not_measured": True,
        },
        "mesh": {
            "watertight": bool(mesh.is_watertight),
            "components": len(mesh.split(only_watertight=False)),
            "triangles": int(len(mesh.faces)),
            "dimensions_mm": [round(float(v), 4) for v in mesh.extents],
        },
        "thickness": {
            # `thin_fraction` viene de `thin_mask()` y es exacta; `min` y
            # `median` vienen del mapa, que está cuantizado por la lista de
            # radios. Se informan como descripción, no como criterio.
            "thin_fraction": round(thin, 6),
            "min_mm": round(float(inside.min()), 4) if inside.size else 0.0,
            "median_mm": round(float(np.median(inside)), 4) if inside.size else 0.0,
            "min_median_are_quantised": True,
        },
        "overhangs": over,
        "trapped": trapped,
        "islands": layers["islands"],
        "min_cross_section": layers["min_cross_section"],
        "worst_section": layers["worst_section"],
        "problems": problems,
        "verdict": "revisar" if problems else "sin hallazgos",
    }




def screen(
    mesh: trimesh.Trimesh,
    *,
    voxel_mm: float = SCREEN_VOXEL_MM,
    min_thickness_mm: float = DEFAULT_MIN_THICKNESS_MM,
    max_thin_fraction: float = SCREEN_MAX_THIN_FRACTION,
) -> dict[str, Any]:
    """Cribado rápido para descartar candidatos. Sin mapa de grosor.

    Devuelve las tres cosas que un candidato puede tener mal y se pueden medir
    barato: material fino, resina atrapada e islas sin apoyo. No incluye
    voladizos —dependen de la orientación de impresión, que aquí no se decide— ni
    el mapa de grosor, que es la parte cara y solo sirve para describir.

    `printable` es la respuesta binaria: `False` descarta.
    """
    solid, trapped_grid, origin, reliable = occupancy(mesh, voxel_mm)
    if not solid.any():
        raise ValueError("la malla no produjo vóxeles; reduce el vóxel")
    thin = float(thin_mask(solid, voxel_mm, min_thickness_mm).sum() / solid.sum())
    trapped = trapped_volume(trapped_grid, voxel_mm, reliable)
    layers = layer_analysis(solid, origin, voxel_mm)
    reasons: list[str] = []
    if thin > max_thin_fraction:
        reasons.append(f"material fino {thin:.1%} > {max_thin_fraction:.0%}")
    if trapped["volume_mm3"] >= MIN_TRAPPED_MM3:
        reasons.append(f"{trapped['volume_mm3']} mm3 de resina atrapada")
    if layers["islands"]["count"]:
        reasons.append(f"{layers['islands']['count']} isla(s) sin apoyo")
    return {
        "voxel_mm": voxel_mm,
        "thin_fraction": round(thin, 6),
        "trapped_mm3": trapped["volume_mm3"],
        "islands": layers["islands"]["count"],
        "printable": not reasons,
        "reasons": reasons,
        "declared_not_measured": True,
    }


__all__ = [
    "DEFAULT_MIN_NECK_MM2",
    "DEFAULT_MIN_THICKNESS_MM",
    "DEFAULT_OVERHANG_DEG",
    "DEFAULT_VOXEL_MM",
    "LOAD_BEARING_FRACTION",
    "MAX_CELLS",
    "MIN_TRAPPED_MM3",
    "REPORT_SCHEMA",
    "SCREEN_MAX_THIN_FRACTION",
    "SCREEN_VOXEL_MM",
    "VOXEL_TO_THRESHOLD_RATIO",
    "analyse",
    "contains",
    "layer_analysis",
    "local_thickness",
    "occupancy",
    "overhangs",
    "rasterize",
    "screen",
    "thin_mask",
    "threshold_radius",
    "trapped_volume",
]
