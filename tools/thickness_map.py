#!/usr/bin/env python
"""Mapa de color del grosor: ver **dónde** está el material fino, no solo cuánto.

    .venv/bin/python tools/thickness_map.py samples/generated/bones/*.obj \\
        -o build/heatmaps

`tools/printability.py` responde *cuánto* material está por debajo del umbral.
Esto responde la pregunta siguiente, que es la que permite decidir: **qué
partes**. Una pieza con las láminas finas por todas partes y otra con una sola
antena frágil dan la misma cifra y piden cosas distintas.

Escribe la malla con **color por vértice** en `.glb` y `.ply`. Los dos formatos
los abre Blender; el `.glb` además lo abre el visor 3D de Windows con doble clic.

Leyenda:

- **Rojo** — por debajo del umbral. Cuanto más oscuro, más fino.
- **Gris** — justo en el umbral.
- **Azul** — con margen. Cuanto más azul, más grueso.

El corte entre rojo y gris está exactamente en el umbral, así que "hay rojo" y
"no hay rojo" es una lectura binaria y sin interpretación.

**Aviso que va con el color:** el umbral no está calibrado contra impresiones
—no hay impresora—, así que el rojo señala *por debajo de una política
declarada*, no *roto*. Ver `docs/PRINTABILITY.md`.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from scipy import ndimage

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from cartographia_generator.printability import (  # noqa: E402
    DEFAULT_MIN_THICKNESS_MM,
    DEFAULT_VOXEL_MM,
    VOXEL_TO_THRESHOLD_RATIO,
    local_thickness,
    occupancy,
    thin_mask,
)

#: Grosor, en múltiplos del umbral, en el que el azul satura. Más allá no aporta:
#: distinguir 4 mm de 6 mm no cambia ninguna decisión, y estirar la escala hasta
#: el máximo de cada pieza haría que dos piezas no se pudieran comparar entre sí.
BLUE_SATURATION = 3.0

COLOR_THINNEST = np.array([110, 0, 0], dtype=float)
COLOR_AT_LIMIT_LOW = np.array([255, 60, 40], dtype=float)
COLOR_AT_LIMIT_HIGH = np.array([205, 205, 205], dtype=float)
COLOR_THICK = np.array([30, 80, 190], dtype=float)


def thickness_at_vertices(
    mesh: trimesh.Trimesh, solid: np.ndarray, thickness: np.ndarray,
    origin: np.ndarray, pitch: float, threshold: float,
) -> np.ndarray:
    """Grosor de la pared a la que pertenece cada vértice.

    Dos correcciones, y las dos vienen de ver el resultado, no de suponerlo.

    **Los vértices caen fuera del sólido.** Están sobre la superficie y el
    redondeo los manda a un vóxel vacío, así que no basta con indexar: se
    proyectan al vóxel sólido más cercano con el mapa de índices de la
    transformada de distancia. Sin esto la pieza salía roja por fuera entera.

    **La fracción de superficie no es la de volumen, y debe ser mayor.** El
    material fino tiene mucha piel para poca masa: en `industrial`, el 18 % de la
    superficie toca material fino mientras solo el 2,3 % de la masa lo es. Las dos
    cifras son ciertas y responden a preguntas distintas. Se probó suavizar con un
    entorno para acercarlas, y era peor: bajaba `industrial` al 1,1 % y **borraba
    del mapa justo lo que se quiere ver**.

    **Límite conocido:** en una esquina convexa la esfera inscrita es diminuta por
    definición, así que un cubo macizo de 10 mm sale rojo entero — tiene ocho
    vértices y los ocho son esquinas. No se corrige porque corregirlo cegaba el
    mapa, y porque este proyecto no genera cajas: sus mallas salen de marching
    cubes con miles de vértices, donde las esquinas son una fracción despreciable.
    """
    # El rojo/azul lo decide `thin_mask`, la misma función exacta que usa
    # `printability.py`. Si el color y el informe usaran criterios distintos, el
    # mapa contradiría al número y no habría forma de saber cuál creer. El
    # degradado sale del mapa de grosor, que está cuantizado — pero solo tiñe.
    thin = thin_mask(solid, pitch, threshold)
    indices = ndimage.distance_transform_edt(
        ~solid, return_distances=False, return_indices=True
    )
    voxel = np.rint((np.asarray(mesh.vertices) - origin) / pitch).astype(np.int64)
    for axis in range(3):
        voxel[:, axis] = np.clip(voxel[:, axis], 0, solid.shape[axis] - 1)
    nearest = indices[:, voxel[:, 0], voxel[:, 1], voxel[:, 2]]
    return (
        thickness[nearest[0], nearest[1], nearest[2]],
        ~thin[nearest[0], nearest[1], nearest[2]],
    )


def colorize(values: np.ndarray, threshold: float) -> np.ndarray:
    """Grosor → RGBA por vértice, con el corte exactamente en el umbral."""
    values = np.asarray(values, dtype=float)
    colors = np.zeros((len(values), 4), dtype=np.uint8)
    colors[:, 3] = 255

    thin = values < threshold
    if thin.any():
        ratio = np.clip(values[thin] / max(threshold, 1e-9), 0.0, 1.0)[:, None]
        colors[thin, :3] = (
            COLOR_THINNEST + (COLOR_AT_LIMIT_LOW - COLOR_THINNEST) * ratio
        ).astype(np.uint8)
    thick = ~thin
    if thick.any():
        span = max(threshold * (BLUE_SATURATION - 1.0), 1e-9)
        ratio = np.clip((values[thick] - threshold) / span, 0.0, 1.0)[:, None]
        colors[thick, :3] = (
            COLOR_AT_LIMIT_HIGH + (COLOR_THICK - COLOR_AT_LIMIT_HIGH) * ratio
        ).astype(np.uint8)
    return colors


def build(
    mesh: trimesh.Trimesh,
    *,
    voxel_mm: float = DEFAULT_VOXEL_MM,
    min_thickness_mm: float = DEFAULT_MIN_THICKNESS_MM,
) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    """Devuelve una copia coloreada de la malla y las cifras de superficie.

    La fracción que se informa aquí es **de superficie**, no de volumen: cuenta
    vértices, y `printability.py` cuenta material. Son dos preguntas distintas
    —cuánta piel se ve fina frente a cuánta masa lo es— y mezclarlas al leer un
    informe lleva a conclusiones equivocadas, así que el campo lo dice en su
    nombre.
    """
    solid, _, origin, _ = occupancy(mesh, voxel_mm)
    thickness = local_thickness(solid, voxel_mm)
    values, thick_enough = thickness_at_vertices(
        mesh, solid, thickness, origin, voxel_mm, min_thickness_mm
    )
    # Se fuerza la coherencia con el criterio exacto: un vértice que el informe
    # da por bueno no puede salir rojo, ni al revés.
    shown = np.where(thick_enough, np.maximum(values, min_thickness_mm),
                     np.minimum(values, min_thickness_mm * 0.999))

    painted = mesh.copy()
    painted.visual = trimesh.visual.ColorVisuals(
        mesh=painted, vertex_colors=colorize(shown, min_thickness_mm)
    )
    stats = {
        "vertices": int(len(values)),
        "thin_surface_fraction": round(float((~thick_enough).mean()), 6),
        "min_mm": round(float(shown.min()), 4),
        "median_mm": round(float(np.median(shown)), 4),
        "max_mm": round(float(shown.max()), 4),
        "threshold_mm": min_thickness_mm,
        "voxel_mm": voxel_mm,
        "declared_not_measured": True,
    }
    return painted, stats


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("meshes", nargs="+", type=Path)
    p.add_argument("-o", "--out", type=Path, default=REPO / "build" / "heatmaps")
    p.add_argument("--voxel", type=float, default=DEFAULT_VOXEL_MM)
    p.add_argument("--min-thickness", type=float, default=DEFAULT_MIN_THICKNESS_MM)
    p.add_argument("--formats", default="glb,ply")
    p.add_argument("--sheet", type=Path,
                   help="además, una hoja de contactos PNG con todas las piezas")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]

    if args.voxel * VOXEL_TO_THRESHOLD_RATIO > args.min_thickness:
        print(f"! aviso: vóxel {args.voxel} mm es grueso para un umbral de "
              f"{args.min_thickness} mm; el color heredará ese error")

    painted_meshes: list[tuple[str, "trimesh.Trimesh"]] = []
    print(f"{'pieza':<28}{'sup. fina %':>12}{'min':>8}{'mediana':>9}{'max':>8}")
    print("-" * 65)
    for path in args.meshes:
        try:
            mesh = trimesh.load(path, force="mesh", process=True)
            if mesh is None or not len(getattr(mesh, "faces", [])):
                raise ValueError("no contiene triángulos")
            painted, stats = build(
                mesh, voxel_mm=args.voxel, min_thickness_mm=args.min_thickness
            )
        except (OSError, ValueError, MemoryError) as exc:
            print(f"! {path.name}: {exc}")
            return 1
        for fmt in formats:
            painted.export(args.out / f"{path.stem}_grosor.{fmt}")
        painted_meshes.append((path.stem.replace("CH_", "").replace("_8471", ""), painted))
        print(f"{path.name:<28}{stats['thin_surface_fraction'] * 100:>11.1f}%"
              f"{stats['min_mm']:>8.2f}{stats['median_mm']:>9.2f}{stats['max_mm']:>8.2f}")

    if args.sheet and painted_meshes:
        _write_sheet(painted_meshes, args.sheet, args.min_thickness)
        print(f"\n  hoja    {args.sheet}")
    print(f"\n  salida  {args.out}")
    print(f"  leyenda rojo < {args.min_thickness} mm · gris = umbral · azul con margen")
    print("  el umbral es política declarada, no está calibrado contra impresiones")
    return 0




def _write_sheet(items, destination: Path, threshold: float) -> None:
    """Hoja de contactos PNG con todas las piezas coloreadas.

    Existe porque un `.glb` hay que descargarlo y abrirlo, y un PNG se ve en el
    navegador dentro del propio repositorio. Para decidir "¿hay rojo en esta
    categoría?" no hace falta girar la pieza.
    """
    import sys as _sys
    _sys.path.insert(0, str(REPO / "tools"))
    from PIL import Image, ImageDraw
    from preview_render import render_mesh

    size, columns = 320, 4
    rows = (len(items) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * size, rows * (size + 26)), (18, 18, 20))
    draw = ImageDraw.Draw(sheet)
    for index, (name, mesh) in enumerate(items):
        colours = np.asarray(mesh.visual.vertex_colors)[:, :3]
        face_rgb = colours[np.asarray(mesh.faces)].mean(axis=1)
        tile = render_mesh(mesh, size=size, cavity=0.6, face_rgb=face_rgb,
                           background_rgb=(18, 18, 20))
        x, y = (index % columns) * size, (index // columns) * (size + 26)
        sheet.paste(tile, (x, y))
        draw.text((x + 8, y + size + 6), name, fill=(215, 215, 220))
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination)

if __name__ == "__main__":
    raise SystemExit(main())
