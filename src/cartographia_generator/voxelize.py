"""Motor de fusión: mallas sueltas → una única carcasa cerrada.

Voxeliza cada elemento del plan en una rejilla booleana, aplica uniones y
sustracciones, añade detalle superficial, cierra morfológicamente y extrae la
superficie. Es donde vive el compromiso entre resolución y memoria: la rejilla
crece al cubo cuando baja `voxel_mm`, y hay un tope explícito de 180 millones de
celdas que aborta con un error claro en vez de agotar la máquina.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure

from .utils import derived_seed


from .export import mesh_report
from .shapes import (
    _curve_mesh,
    _instance_mesh,
    _primitive_mesh,
    _terrain_mesh,
)


def _voxel_points(mesh: trimesh.Trimesh, pitch: float) -> np.ndarray:
    try:
        vox = mesh.voxelized(pitch).fill()
        return np.asarray(vox.points)
    except Exception:
        # Fallback conservador: usar la superficie voxelizada.
        return np.asarray(mesh.voxelized(pitch).points)


def _add_mesh_to_grid(grid: np.ndarray, points: np.ndarray, origin: np.ndarray, pitch: float, value: bool) -> None:
    if len(points) == 0:
        return
    idx = np.rint((points - origin) / pitch).astype(np.int64)
    valid = np.all((idx >= 0) & (idx < np.asarray(grid.shape)), axis=1)
    idx = idx[valid]
    if len(idx):
        grid[idx[:,0], idx[:,1], idx[:,2]] = value


def _detail_field(shape: tuple[int, int, int], seed: int, sigma: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    field = rng.normal(0.0, 1.0, size=shape).astype(np.float32)
    field = ndimage.gaussian_filter(field, sigma=max(.4, sigma), mode="reflect")
    field -= float(field.mean())
    std = float(field.std())
    if std > 1e-8:
        field /= std
    return np.clip(field, -2.2, 2.2) / 2.2


def build_mesh(plan: dict[str, Any], *, voxel_override_mm: float | None = None) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    bounds = plan["bounds_mm"]
    width, depth, height = [float(bounds[k]) for k in ("width", "depth", "height")]
    finish = plan.get("finish", {})
    pitch = float(voxel_override_mm or finish.get("voxel_mm", .55))
    pad = pitch * 2.0
    origin = np.array([-width/2-pad, -depth/2-pad, -pad], dtype=float)
    max_corner = np.array([width/2+pad, depth/2+pad, height+pad], dtype=float)
    shape = tuple((np.ceil((max_corner-origin)/pitch).astype(int)+1).tolist())
    if np.prod(shape) > 180_000_000:
        raise MemoryError(f"La rejilla {shape} es demasiado grande; aumenta voxel_mm")
    union = np.zeros(shape, dtype=bool)
    subtract = np.zeros(shape, dtype=bool)
    source_meshes = 0

    for item in plan.get("instances", []):
        mesh = _instance_mesh(item, plan)
        target = subtract if item.get("op", "union") == "difference" else union
        _add_mesh_to_grid(target, _voxel_points(mesh, pitch), origin, pitch, True)
        source_meshes += 1
    for item in plan.get("terrain", []):
        mesh = _terrain_mesh(item)
        _add_mesh_to_grid(union, _voxel_points(mesh, pitch), origin, pitch, True)
        source_meshes += 1
    for item in plan.get("primitives", []):
        mesh = _primitive_mesh(item)
        target = subtract if item.get("op", "union") == "difference" else union
        _add_mesh_to_grid(target, _voxel_points(mesh, pitch), origin, pitch, True)
        source_meshes += 1
    for item in plan.get("curves", []):
        mesh = _curve_mesh(item)
        target = subtract if item.get("op", "union") == "difference" else union
        _add_mesh_to_grid(target, _voxel_points(mesh, pitch), origin, pitch, True)
        source_meshes += 1

    base_thickness = float(finish.get("base_thickness_mm", .8))
    if base_thickness > 0:
        # Disco elíptico/rectangular implícito que conecta la composición.
        xs = origin[0] + np.arange(shape[0]) * pitch
        ys = origin[1] + np.arange(shape[1]) * pitch
        zs = origin[2] + np.arange(shape[2]) * pitch
        xx, yy = np.meshgrid(xs, ys, indexing="ij")
        footprint = (xx/(width*.495))**2 + (yy/(depth*.495))**2 <= 1.0
        zmask = (zs >= 0.0) & (zs <= base_thickness)
        union |= footprint[:,:,None] & zmask[None,None,:]

    union &= ~subtract
    # Recortar el campo voxelizado antes de reconstruir la superficie. Esto conserva
    # una malla cerrada, a diferencia de recortar vértices después de marching cubes.
    xs_limit = origin[0] + np.arange(shape[0]) * pitch
    ys_limit = origin[1] + np.arange(shape[1]) * pitch
    zs_limit = origin[2] + np.arange(shape[2]) * pitch
    allowed = (
        (np.abs(xs_limit)[:, None, None] <= max(0.0, width * .5 - pitch * .55)) &
        (np.abs(ys_limit)[None, :, None] <= max(0.0, depth * .5 - pitch * .55)) &
        (zs_limit[None, None, :] >= 0.0) &
        (zs_limit[None, None, :] <= max(0.0, height - pitch * .55))
    )
    union &= allowed
    close_iter = int(finish.get("morphology_close", 1))
    if close_iter > 0:
        union = ndimage.binary_closing(union, iterations=close_iter)
    union = ndimage.binary_fill_holes(union)
    if not union.any():
        raise RuntimeError("El plan no produjo voxeles; aumenta tamaños o reduce voxel_mm")

    outside = ndimage.distance_transform_edt(~union).astype(np.float32) * pitch
    inside = ndimage.distance_transform_edt(union).astype(np.float32) * pitch
    sdf = outside - inside
    surface = dict(plan.get("surface", {}))
    medium_amp = float(surface.get("medium_detail_mm", finish.get("medium_detail_mm", .18)))
    micro_amp = float(surface.get("micro_detail_mm", finish.get("micro_detail_mm", .06)))
    detail_scale = float(surface.get("detail_scale_mm", finish.get("detail_scale_mm", 2.4)))
    micro_scale = float(surface.get("micro_scale_mm", finish.get("micro_scale_mm", .7)))
    seed = int(plan.get("seed", 0))
    zcoords = origin[2] + np.arange(shape[2]) * pitch
    bottom_mask = np.clip((zcoords - base_thickness*.65) / max(pitch, base_thickness*.8), 0, 1).astype(np.float32)
    if medium_amp > 0:
        sdf += _detail_field(shape, derived_seed(seed,"medium"), detail_scale/pitch*.28) * medium_amp * bottom_mask[None,None,:]
    if micro_amp > 0:
        sdf += _detail_field(shape, derived_seed(seed,"micro"), micro_scale/pitch*.22) * micro_amp * bottom_mask[None,None,:]
    strata_amp = float(surface.get("strata_amplitude_mm", 0.0))
    if strata_amp > 0:
        spacing = max(pitch*2, float(surface.get("strata_spacing_mm", 1.5)))
        stripes = np.sin((zcoords/spacing)*math.tau).astype(np.float32)
        sdf += stripes[None,None,:] * strata_amp * bottom_mask[None,None,:]

    # Borde externo siempre positivo para cerrar marching cubes.
    sdf[[0,-1],:,:] = abs(sdf[[0,-1],:,:]) + pitch
    sdf[:,[0,-1],:] = abs(sdf[:,[0,-1],:]) + pitch
    sdf[:,:,[0,-1]] = abs(sdf[:,:,[0,-1]]) + pitch
    verts, faces, normals, _ = measure.marching_cubes(sdf, level=0.0, spacing=(pitch,pitch,pitch), allow_degenerate=False)
    verts += origin
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, vertex_normals=normals, process=True)
    # Apoyar en Z=0 y ajustar suavemente si marching cubes excede unas milésimas.
    mesh.apply_translation([0.0, 0.0, -float(mesh.bounds[0, 2])])
    ext = np.maximum(mesh.extents, 1e-9)
    scale = [min(1.0, width / ext[0]), min(1.0, depth / ext[1]), min(1.0, height / ext[2])]
    if min(scale) < 1.0:
        center = mesh.bounding_box.centroid.copy()
        mesh.apply_translation(-center)
        mesh.apply_scale(scale)
        mesh.apply_translation(center)
        mesh.apply_translation([0.0, 0.0, -float(mesh.bounds[0, 2])])
    mesh.remove_unreferenced_vertices()
    mesh.merge_vertices()
    if bool(finish.get("single_shell", True)):
        components = mesh.split(only_watertight=False)
        if components:
            mesh = max(components, key=lambda m: abs(float(m.volume)) if m.is_volume else len(m.faces))
    try:
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_normals(mesh)
    except Exception:
        pass
    report = mesh_report(mesh, plan, pitch, source_meshes)
    return mesh, report


