"""Proveedor de fractura sin dependencias externas.

Es la implementación de referencia del puerto. No necesita Houdini, ni Blender,
ni un backend de booleanas (`manifold3d` no está instalado y esto no lo pide):
solo numpy, scipy, scikit-image y trimesh, que ya son dependencias del núcleo.

Cómo funciona, en cuatro pasos (el cálculo está en `grid.py`):

1. **Solidificar.** La fuente típica —un templo descargado— es una *sopa de
   superficies*: ni cerrada ni de una sola pieza. Se voxeliza, se cierra
   morfológicamente y se rellenan huecos. Equivale al VDB de Houdini, con menos
   control y ninguna licencia.
2. **Sembrar.** N semillas repartidas por el interior con muestreo del punto más
   lejano, determinista a partir de `seed`. Repartir bien importa: semillas al
   azar dan piezas de tamaños muy dispares.
3. **Repartir.** Cada vóxel ocupado va a su semilla más cercana (KD-tree). Eso
   es una teselación de Voronoi discreta, que es lo que hace un nodo de fractura.
4. **Reconstruir.** Cada región se convierte en malla con marching cubes sobre
   su campo de distancia, se queda con la componente mayor y se exporta.

Lo que **no** hace: cortes planos limpios ni control artístico fino de la
fractura. Para eso están los adaptadores DCC. Este proveedor existe para que el
pipeline nunca dependa de que una aplicación de escritorio esté instalada.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from scipy import spatial

from ..utils import derived_seed
from .contract import FracturePiece, FractureRequest, FractureResult
from .grid import load_source, region_mesh, seed_indices, signed_field, solid_grid

def _export(mesh: trimesh.Trimesh, out: Path, name: str, formats: tuple[str, ...]) -> Path:
    """Escribe la pieza en todos los formatos y devuelve la ruta del primero."""
    first: Path | None = None
    for fmt in formats:
        suffix = ".glb" if fmt.lower() == "glb" else f".{fmt.lower()}"
        path = out / f"{name}{suffix}"
        mesh.export(path)
        if first is None:
            first = path
    assert first is not None  # `formats` no vacío lo garantiza `validated()`
    return first


class VoxelFractureProvider:
    """Proveedor nativo. Ver el docstring del módulo para el algoritmo."""

    name = "voxel"

    def available(self) -> bool:
        return True

    def fracture(self, request: FractureRequest) -> FractureResult:
        req = request.validated()
        source = Path(req.source)
        out = Path(req.output_dir)
        out.mkdir(parents=True, exist_ok=True)

        mesh = load_source(source)
        grid, origin = solid_grid(mesh, req.voxel)
        # Se calcula una vez para todas las piezas: es lo que permite distinguir
        # la superficie original de las caras de corte (ver `region_mesh`).
        solid_field = signed_field(grid, req.voxel)
        occupied = np.argwhere(grid)
        seeds = seed_indices(occupied, req.pieces, req.seed)

        tree = spatial.cKDTree(seeds)
        _, labels = tree.query(occupied.astype(np.float64), k=1)

        pieces: list[FracturePiece] = []
        for index in range(req.pieces):
            selected = occupied[labels == index]
            if len(selected) < req.min_piece_voxels:
                pieces.append(
                    FracturePiece(
                        index=index,
                        error=f"región con {len(selected)} vóxeles, por debajo del mínimo",
                    )
                )
                continue
            mask = np.zeros_like(grid)
            mask[selected[:, 0], selected[:, 1], selected[:, 2]] = True
            piece = region_mesh(
                mask, solid_field, origin, req.voxel, req.detail,
                derived_seed(req.seed, f"bit-{index}"),
            )
            if piece is None:
                pieces.append(
                    FracturePiece(index=index, error="marching cubes no devolvió superficie")
                )
                continue
            path = _export(piece, out, f"bit_{index:02d}", req.formats)
            pieces.append(
                FracturePiece(
                    index=index,
                    path=path,
                    ok=True,
                    watertight=bool(piece.is_watertight),
                    components=len(piece.split(only_watertight=False)),
                    triangles=int(len(piece.faces)),
                    volume=float(abs(piece.volume)) if piece.is_volume else 0.0,
                    dimensions=tuple(float(v) for v in piece.extents),
                )
            )

        notes: dict[str, Any] = {
            "grid_shape": list(int(v) for v in grid.shape),
            "occupied_voxels": int(len(occupied)),
            "source_watertight": bool(mesh.is_watertight),
            "source_triangles": int(len(mesh.faces)),
        }
        return FractureResult(
            provider=self.name, request=req, pieces=tuple(pieces), notes=notes
        )
