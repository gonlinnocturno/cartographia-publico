"""Fachada del motor de geometría.

El módulo se dividió el 2026-08-08 en tres responsabilidades —`shapes`
(construir mallas), `voxelize` (fundirlas en una carcasa) y `export` (medir y
escribir)— porque acumulaba 383 líneas y era el fichero más caro de modificar
sin romper algo.

Se mantiene como fachada a propósito: `cli.py`, `selection.py`, el orquestador y
los tests importan `build_mesh`, `mesh_report` y `export_mesh` desde aquí. La
división es interna y no cambia la API pública.
"""
from __future__ import annotations

from .export import export_mesh, mesh_report
from .shapes import (
    _crystal_mesh,
    _curve_mesh,
    _euler_transform,
    _instance_mesh,
    _leaf_mesh,
    _primitive_mesh,
    _segment_mesh,
    _smooth_noise_2d,
    _terrain_mesh,
)
from .voxelize import _add_mesh_to_grid, _detail_field, _voxel_points, build_mesh

__all__ = [
    "build_mesh",
    "export_mesh",
    "mesh_report",
]
