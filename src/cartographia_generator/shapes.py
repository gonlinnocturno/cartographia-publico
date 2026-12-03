"""Constructores de malla: de una entrada del plan a una malla trimesh.

Nivel 3 del C4 (`docs/ARCHITECTURE.md`). Esta capa **no** voxeliza ni exporta:
solo convierte descripciones geométricas en mallas. Aislarla permite añadir una
primitiva nueva sin tocar el motor de fusión.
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


def _euler_transform(rotation_deg: list[float] | tuple[float, float, float], translation: list[float] | tuple[float, float, float]) -> np.ndarray:
    rx, ry, rz = [math.radians(float(x)) for x in rotation_deg]
    matrix = trimesh.transformations.euler_matrix(rx, ry, rz, axes="sxyz")
    matrix[:3, 3] = np.asarray(translation, dtype=float)
    return matrix


def _segment_mesh(a: np.ndarray, b: np.ndarray, radius_a: float, radius_b: float, sections: int = 12) -> trimesh.Trimesh:
    direction = b - a
    length = float(np.linalg.norm(direction))
    if length < 1e-6:
        mesh = trimesh.creation.icosphere(subdivisions=1, radius=max(radius_a, radius_b))
        mesh.apply_translation(a)
        return mesh
    # Frustum gives variable thickness; joint spheres prevent gaps.
    if abs(radius_a - radius_b) < 1e-5:
        body = trimesh.creation.cylinder(radius=radius_a, height=length, sections=sections)
    else:
        angles = np.linspace(0.0, math.tau, sections, endpoint=False)
        lower = np.column_stack([np.cos(angles) * radius_a, np.sin(angles) * radius_a, np.full(sections, -length * .5)])
        upper = np.column_stack([np.cos(angles) * radius_b, np.sin(angles) * radius_b, np.full(sections, length * .5)])
        vertices = np.vstack([lower, upper, [[0,0,-length*.5],[0,0,length*.5]]])
        faces = []
        for i in range(sections):
            j = (i + 1) % sections
            faces.extend([[i,j,sections+j],[i,sections+j,sections+i]])
            faces.append([2*sections,i,j])
            faces.append([2*sections+1,sections+j,sections+i])
        body = trimesh.Trimesh(vertices=vertices, faces=np.asarray(faces), process=True)
    align = trimesh.geometry.align_vectors([0.0, 0.0, 1.0], direction / length)
    body.apply_transform(align)
    body.apply_translation((a + b) * 0.5)
    sa = trimesh.creation.icosphere(subdivisions=1, radius=radius_a); sa.apply_translation(a)
    sb = trimesh.creation.icosphere(subdivisions=1, radius=radius_b); sb.apply_translation(b)
    return trimesh.util.concatenate([body, sa, sb])


def _crystal_mesh(radius: float, height: float, sections: int, tip_ratio: float) -> trimesh.Trimesh:
    body_h = height * (1.0 - tip_ratio)
    body = trimesh.creation.cylinder(radius=radius, height=body_h, sections=max(4, sections))
    body.apply_translation([0, 0, -height * tip_ratio * 0.5])
    tip = trimesh.creation.cone(radius=radius, height=height * tip_ratio, sections=max(4, sections))
    tip.apply_translation([0, 0, body_h * 0.5])
    return trimesh.util.concatenate([body, tip])


def _leaf_mesh(size: list[float]) -> trimesh.Trimesh:
    length, width, thickness = [float(x) for x in size]
    mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    # Desplaza el centro hacia la base para crear una punta más visible.
    vertices = mesh.vertices.copy()
    vertices[:, 0] *= length * 0.5
    vertices[:, 1] *= width * 0.5 * (0.72 + 0.28 * (1.0 - np.clip(vertices[:, 0] / max(length * .5, 1e-6), -1, 1) ** 2))
    vertices[:, 2] *= thickness * 0.5
    # Estrechar el extremo distal.
    distal = np.clip((vertices[:, 0] / max(length * .5, 1e-6) + 1.0) * .5, 0, 1)
    vertices[:, 1] *= (1.0 - .55 * distal**2)
    mesh.vertices = vertices
    return mesh


def _primitive_mesh(item: dict[str, Any]) -> trimesh.Trimesh:
    kind = item["kind"]
    center = item.get("center_mm", [0.0, 0.0, 0.0])
    rotation = item.get("rotation_deg", [0.0, 0.0, 0.0])
    if kind == "sphere":
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=float(item["radius_mm"]))
    elif kind == "ellipsoid":
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        sx, sy, sz = [float(x) for x in item["size_mm"]]
        mesh.apply_scale([sx * .5, sy * .5, sz * .5])
    elif kind == "box":
        mesh = trimesh.creation.box(extents=[float(x) for x in item["size_mm"]])
    elif kind == "cylinder":
        mesh = trimesh.creation.cylinder(radius=float(item["radius_mm"]), height=float(item["height_mm"]), sections=int(item.get("sections", 16)))
    elif kind == "cone":
        mesh = trimesh.creation.cone(radius=float(item["radius_mm"]), height=float(item["height_mm"]), sections=int(item.get("sections", 16)))
    elif kind == "torus":
        mesh = trimesh.creation.torus(major_radius=float(item["major_radius_mm"]), minor_radius=float(item["minor_radius_mm"]), major_sections=24, minor_sections=10)
    elif kind == "crystal":
        mesh = _crystal_mesh(float(item["radius_mm"]), float(item["height_mm"]), int(item.get("sections", 6)), float(item.get("tip_ratio", .25)))
    elif kind == "leaf":
        mesh = _leaf_mesh(item["size_mm"])
    else:
        raise ValueError(f"Primitiva no soportada: {kind}")
    mesh.apply_transform(_euler_transform(rotation, center))
    return mesh


def _curve_mesh(item: dict[str, Any]) -> trimesh.Trimesh:
    points = [np.asarray(p, dtype=float) for p in item["points_mm"]]
    radii_raw = [float(x) for x in item["radii_mm"]]
    radii = radii_raw * len(points) if len(radii_raw) == 1 else radii_raw
    parts = [_segment_mesh(points[i], points[i+1], radii[i], radii[i+1]) for i in range(len(points)-1)]
    return trimesh.util.concatenate(parts)


def _smooth_noise_2d(nx: int, ny: int, seed: int, sigma: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    field = rng.normal(0.0, 1.0, size=(nx, ny))
    field = ndimage.gaussian_filter(field, sigma=max(.5, sigma), mode="reflect")
    field -= field.mean()
    std = field.std()
    if std > 1e-8:
        field /= std
    return np.clip(field, -2.5, 2.5) / 2.5


def _terrain_mesh(item: dict[str, Any]) -> trimesh.Trimesh:
    width, depth = [float(x) for x in item["size_mm"]]
    resolution = max(.25, float(item.get("resolution_mm", .75)))
    nx = max(4, int(math.ceil(width / resolution)) + 1)
    ny = max(4, int(math.ceil(depth / resolution)) + 1)
    xs = np.linspace(-width/2, width/2, nx)
    ys = np.linspace(-depth/2, depth/2, ny)
    xx, yy = np.meshgrid(xs, ys, indexing="ij")
    feature = max(resolution, float(item.get("feature_mm", 5.0)))
    sigma = max(.5, feature / resolution * .24)
    seed = int(item.get("seed", 0))
    low = _smooth_noise_2d(nx, ny, seed, sigma)
    high = _smooth_noise_2d(nx, ny, seed+991, max(.5, sigma*.32))
    style = str(item.get("style", "rocky"))
    amplitude = float(item.get("amplitude_mm", 1.5))
    if style in {"desert", "cracked_desert"}:
        top = amplitude * (.38 + .28 * low + .10 * high)
    elif style in {"paving", "temple_floor"}:
        top = amplitude * (.55 + .10 * low + .04 * high)
    elif style in {"forest", "soil"}:
        top = amplitude * (.45 + .32 * low + .16 * high)
    elif style == "volcanic":
        top = amplitude * (.55 + .46 * low + .24 * high)
    else:
        top = amplitude * (.45 + .42 * low + .16 * high)
    top = np.clip(top, .05, max(amplitude, .1))
    bottom = np.zeros_like(top)
    vertices_top = np.column_stack([xx.ravel(), yy.ravel(), top.ravel()])
    vertices_bottom = np.column_stack([xx.ravel(), yy.ravel(), bottom.ravel()])
    vertices = np.vstack([vertices_top, vertices_bottom])
    n = nx * ny
    faces: list[list[int]] = []
    for i in range(nx-1):
        for j in range(ny-1):
            a=i*ny+j; b=(i+1)*ny+j; c=(i+1)*ny+j+1; d=i*ny+j+1
            faces.extend([[a,b,c],[a,c,d]])
            faces.extend([[n+a,n+c,n+b],[n+a,n+d,n+c]])
    # Sides.
    for i in range(nx-1):
        for j in (0, ny-1):
            a=i*ny+j; b=(i+1)*ny+j
            faces.extend([[a,n+b,b],[a,n+a,n+b]])
    for j in range(ny-1):
        for i in (0, nx-1):
            a=i*ny+j; b=i*ny+j+1
            faces.extend([[a,b,n+b],[a,n+b,n+a]])
    return trimesh.Trimesh(vertices=vertices, faces=np.asarray(faces), process=True)


def _instance_mesh(item: dict[str, Any], plan: dict[str, Any]) -> trimesh.Trimesh:
    source = Path(str(item["source_file"]))
    if not source.is_absolute():
        recipe_source = plan.get("metadata", {}).get("recipe_source")
        base = Path(recipe_source).parent if recipe_source else Path.cwd()
        source = (base / source).resolve()
    if not source.exists():
        raise FileNotFoundError(f"No existe el asset maestro: {source}")
    loaded = trimesh.load(source, force="scene")
    if isinstance(loaded, trimesh.Scene):
        meshes = [g.copy() for g in loaded.geometry.values()]
        if not meshes:
            raise ValueError(f"El asset no contiene mallas: {source}")
        mesh = trimesh.util.concatenate(meshes)
    else:
        mesh = loaded.copy()
    nominal = item.get("nominal_size_mm")
    if nominal:
        target = np.asarray(nominal, dtype=float)
        ext = np.maximum(mesh.extents, 1e-6)
        mesh.apply_scale(target / ext)
    scale = item.get("scale_xyz", [1,1,1])
    mesh.apply_scale([float(x) for x in scale])
    mesh.apply_transform(_euler_transform(item.get("rotation_deg", [0,0,0]), item.get("center_mm", [0,0,0])))
    return mesh

