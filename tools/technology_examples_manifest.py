"""Manifiesto puro (sin dependencia DCC) del banco de tecnologías 3D."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TechnologySpec:
    category: str
    builder: str
    technology: str
    algorithm: str
    seeds: tuple[int, int]


SPECS: tuple[TechnologySpec, ...] = (
    TechnologySpec(
        "rock_formation",
        "rock",
        "Houdini VDB + Mountain",
        "unión implícita de masas, erosión geométrica multioctava y cierre SDF",
        (1103, 1109),
    ),
    TechnologySpec(
        "temple_ruins",
        "temple",
        "Houdini RBD Material Fracture (Concrete)",
        "composición modular fracturada con el preset Concrete y reunida por VDB",
        (1201, 1213),
    ),
    TechnologySpec(
        "terrain",
        "terrain",
        "Houdini HeightField Erode",
        "heightfield con ruido, erosión hidráulica, extrusión y conversión poligonal",
        (1301, 1307),
    ),
    TechnologySpec(
        "roots",
        "roots",
        "Houdini L-system + VDB",
        "reescritura ramificada horizontal, tubos variables y unión implícita",
        (1409, 1423),
    ),
    TechnologySpec(
        "fungi",
        "fungi",
        "Houdini Copy to Points + VDB",
        "maestra paramétrica de seta distribuida por puntos con escala determinista",
        (1511, 1523),
    ),
    TechnologySpec(
        "plants",
        "plants",
        "Houdini L-system",
        "reescritura botánica tubular con ramificación y variación angular",
        (1601, 1613),
    ),
    TechnologySpec(
        "cactus",
        "cactus",
        "Houdini curves/sweep + VDB",
        "esqueleto paramétrico convertido con PolyWire y fusionado como sólido",
        (1709, 1721),
    ),
    TechnologySpec(
        "coral",
        "coral",
        "Houdini L-system + VDB",
        "crecimiento recursivo coralino, engrosado tubular y cierre implícito",
        (1801, 1811),
    ),
    TechnologySpec(
        "bones",
        "bones",
        "Houdini procedural master composition",
        "huesos paramétricos de diáfisis y epífisis compuestos sobre base",
        (1901, 1913),
    ),
    TechnologySpec(
        "crystals",
        "crystals",
        "Houdini Copy to Points",
        "maestra cristalina facetada instanciada con escala y orientación por punto",
        (2003, 2017),
    ),
    TechnologySpec(
        "industrial",
        "industrial",
        "Houdini RBD Material Fracture (Metal)",
        "módulos hard-surface con panel principal fracturado mediante preset Metal",
        (2111, 2129),
    ),
    TechnologySpec(
        "alien_organic",
        "alien",
        "Houdini implicit VDB growth",
        "masas y tentáculos solapados, deformación orgánica y cierre SDF",
        (2203, 2213),
    ),
)

EXPECTED_CATEGORIES = frozenset(
    {
        "rock_formation",
        "temple_ruins",
        "terrain",
        "roots",
        "fungi",
        "plants",
        "cactus",
        "coral",
        "bones",
        "crystals",
        "industrial",
        "alien_organic",
    }
)


def rows() -> list[dict[str, object]]:
    """Expande las dos variantes de cada categoría en filas serializables."""
    result: list[dict[str, object]] = []
    for spec in SPECS:
        for variant, seed in enumerate(spec.seeds, start=1):
            result.append(
                {
                    "category": spec.category,
                    "variant": variant,
                    "seed": seed,
                    "builder": spec.builder,
                    "technology": spec.technology,
                    "algorithm": spec.algorithm,
                    "filename": f"{spec.category}__v{variant:02d}.stl",
                }
            )
    return result
