from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

import numpy as np
import trimesh

from . import printability
from .geometry import build_mesh
from .plan import generate_plan
from .recipe import normalize_recipe
from .utils import clamp, derived_seed


@dataclass
class CandidateEvaluation:
    index: int
    seed: int
    name: str
    plan: dict[str, Any]
    mesh: trimesh.Trimesh
    report: dict[str, Any]
    metrics: dict[str, float | bool]
    quality_score: float
    descriptor: list[float]

    @property
    def eligible(self) -> bool:
        """Criterios de descarte. Todos son binarios y ninguno admite matices.

        `printable` se añadió el 2026-08-09 (ROADMAP 4.5). Hasta entonces un
        candidato con resina atrapada o islas sin apoyo podía ganar la selección
        con buena nota: el `thickness_score` que ya existía es un **proxy**
        —volumen partido por área— que no distingue una pieza maciza de una con
        una cavidad cerrada dentro. Aquí se mide de verdad.
        """
        return bool(
            self.report.get("watertight")
            and self.report.get("bounds_ok")
            and int(self.report.get("components", 0)) == 1
            and self.metrics.get("triangle_budget_ok")
            and self.metrics.get("printable", True)
        )


def candidate_recipe(recipe: dict[str, Any], index: int) -> dict[str, Any]:
    """Crea una variante determinista sin modificar la receta original."""
    if index < 0:
        raise ValueError("El índice de candidato no puede ser negativo")
    variant = normalize_recipe(deepcopy(recipe))
    base_seed = int(variant["seed"])
    seed = base_seed if index == 0 else derived_seed(base_seed, "candidate", index)
    base_name = str(variant["name"])
    variant["seed"] = seed
    variant["name"] = f"{base_name}_C{index + 1:02d}_S{seed}"
    return variant


def _bottom_contact_area(mesh: trimesh.Trimesh, tolerance_mm: float) -> float:
    if not len(mesh.faces):
        return 0.0
    triangles = np.asarray(mesh.triangles)
    z_min = float(mesh.bounds[0, 2])
    bottom = triangles[np.max(triangles[:, :, 2], axis=1) <= z_min + tolerance_mm]
    if not len(bottom):
        return 0.0
    a = bottom[:, 1, :2] - bottom[:, 0, :2]
    b = bottom[:, 2, :2] - bottom[:, 0, :2]
    return float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() * 0.5)


def _plan_descriptor(plan: dict[str, Any]) -> list[float]:
    bounds = plan["bounds_mm"]
    scale = np.asarray(
        [float(bounds["width"]), float(bounds["depth"]), float(bounds["height"])],
        dtype=float,
    )
    positions: list[list[float]] = []
    sizes: list[list[float]] = []
    for item in plan.get("primitives", []):
        if "center_mm" in item:
            positions.append([float(x) for x in item["center_mm"]])
        if "size_mm" in item:
            size = [float(x) for x in item["size_mm"]]
            if len(size) == 3:
                sizes.append(size)
    for item in plan.get("curves", []):
        points = item.get("points_mm", [])
        if points:
            positions.extend([[float(x) for x in point] for point in points])
    position_array = np.asarray(positions, dtype=float) if positions else np.zeros((1, 3))
    size_array = np.asarray(sizes, dtype=float) if sizes else np.zeros((1, 3))
    mean_position = position_array.mean(axis=0) / scale
    spread_position = position_array.std(axis=0) / scale
    mean_size = size_array.mean(axis=0) / scale
    counts = [
        len(plan.get("instances", [])),
        len(plan.get("primitives", [])),
        len(plan.get("curves", [])),
        len(plan.get("terrain", [])),
    ]
    return [
        *mean_position.tolist(),
        *spread_position.tolist(),
        *mean_size.tolist(),
        *[float(x) for x in counts],
    ]


def evaluate_mesh(
    mesh: trimesh.Trimesh,
    report: dict[str, Any],
    plan: dict[str, Any],
    voxel_mm: float,
) -> tuple[dict[str, float | bool], float, list[float]]:
    bounds = plan["bounds_mm"]
    width = float(bounds["width"])
    depth = float(bounds["depth"])
    height = float(bounds["height"])
    extents = np.asarray(mesh.extents, dtype=float)
    volume = float(abs(mesh.volume)) if mesh.is_volume else 0.0
    area = float(mesh.area) if len(mesh.faces) else 0.0
    target_volume = max(width * depth * height, 1e-9)
    target_base_area = max(math.pi * width * depth * 0.25, 1e-9)
    contact_area = _bottom_contact_area(mesh, max(voxel_mm * 0.55, 1e-4))
    support_ratio = clamp(contact_area / target_base_area, 0.0, 1.0)
    height_ratio = clamp(float(extents[2]) / height, 0.0, 1.0)
    volume_ratio = clamp(volume / target_volume, 0.0, 1.0)
    thickness_proxy = (2.0 * volume / area) if area > 1e-9 else 0.0
    thickness_score = clamp(thickness_proxy / max(voxel_mm * 4.0, 1e-9), 0.0, 1.0)
    support_score = clamp(support_ratio / 0.35, 0.0, 1.0)
    height_score = clamp(height_ratio / 0.75, 0.0, 1.0)
    volume_score = clamp(volume_ratio / 0.25, 0.0, 1.0)
    watertight = bool(report.get("watertight"))
    one_component = int(report.get("components", 0)) == 1
    bounds_ok = bool(report.get("bounds_ok"))
    triangle_budget = int(plan.get("finish", {}).get("max_triangles", 600000))
    triangle_budget_ok = int(report.get("triangles", 0)) <= triangle_budget
    quality = 100.0 * (
        0.22 * float(watertight)
        + 0.13 * float(one_component)
        + 0.15 * float(bounds_ok)
        + 0.05 * float(triangle_budget_ok)
        + 0.15 * support_score
        + 0.10 * thickness_score
        + 0.10 * height_score
        + 0.10 * volume_score
    )
    metrics: dict[str, float | bool] = {
        "watertight": watertight,
        "one_component": one_component,
        "bounds_ok": bounds_ok,
        "triangle_budget_ok": triangle_budget_ok,
        "support_area_mm2": round(contact_area, 6),
        "support_ratio": round(support_ratio, 6),
        "mean_thickness_proxy_mm": round(thickness_proxy, 6),
        "height_ratio": round(height_ratio, 6),
        "volume_ratio": round(volume_ratio, 6),
        "support_score": round(support_score, 6),
        "thickness_score": round(thickness_score, 6),
        "height_score": round(height_score, 6),
        "volume_score": round(volume_score, 6),
    }
    mesh_descriptor = [
        float(extents[0] / width),
        float(extents[1] / depth),
        height_ratio,
        volume_ratio,
        support_ratio,
        float(thickness_proxy / max(voxel_mm, 1e-9)),
        float(mesh.center_mass[0] / width) if mesh.is_volume else 0.0,
        float(mesh.center_mass[1] / depth) if mesh.is_volume else 0.0,
        float(mesh.center_mass[2] / height) if mesh.is_volume else 0.0,
    ]
    return metrics, round(quality, 6), mesh_descriptor + _plan_descriptor(plan)


def printability_metrics(mesh: trimesh.Trimesh) -> dict[str, float | bool]:
    """Cribado de imprimibilidad de un candidato, en el formato de `metrics`.

    Se usa `screen()` y no `analyse()` a propósito: aquí no se examina una pieza,
    se comparan veinte candidatos, y el mapa de grosor —la parte cara— no aporta
    nada a esa comparación. Medido sobre el templo: 0,34 s frente a 16 s.

    Si el cribado falla por lo que sea, el candidato **no** se descarta: se marca
    como no evaluado. Descartar por un error de la herramienta sería peor que no
    cribar, porque el candidato desaparecería sin que nadie supiera por qué.
    """
    try:
        result = printability.screen(mesh)
    except (ValueError, MemoryError) as exc:
        return {"printable": True, "printability_screened": False,
                "printability_error": str(exc)}
    return {
        "printable": bool(result["printable"]),
        "printability_screened": True,
        "thin_fraction": float(result["thin_fraction"]),
        "trapped_mm3": float(result["trapped_mm3"]),
        "islands": int(result["islands"]),
        "printability_reasons": "; ".join(result["reasons"]),
    }


def evaluate_candidate(
    recipe: dict[str, Any], index: int, evaluation_voxel_mm: float,
    *, screen_printability: bool = True,
) -> CandidateEvaluation:
    if evaluation_voxel_mm <= 0:
        raise ValueError("evaluation_voxel_mm debe ser positivo")
    variant = candidate_recipe(recipe, index)
    plan = generate_plan(variant)
    mesh, report = build_mesh(plan, voxel_override_mm=evaluation_voxel_mm)
    metrics, quality, descriptor = evaluate_mesh(mesh, report, plan, evaluation_voxel_mm)
    if screen_printability:
        metrics.update(printability_metrics(mesh))
    return CandidateEvaluation(
        index=index,
        seed=int(variant["seed"]),
        name=str(variant["name"]),
        plan=plan,
        mesh=mesh,
        report=report,
        metrics=metrics,
        quality_score=quality,
        descriptor=descriptor,
    )


def select_candidates(
    evaluations: list[CandidateEvaluation], keep: int
) -> list[tuple[CandidateEvaluation, float, float]]:
    """Selecciona calidad primero y después diversidad mínima respecto al conjunto."""
    if keep <= 0:
        raise ValueError("keep debe ser positivo")
    if not evaluations:
        return []
    pool = [item for item in evaluations if item.eligible]
    if len(pool) < min(keep, len(evaluations)):
        pool.extend(item for item in evaluations if not item.eligible)
    descriptors = np.asarray([item.descriptor for item in pool], dtype=float)
    spread = np.ptp(descriptors, axis=0)
    spread[spread < 1e-9] = 1.0
    normalized = (descriptors - descriptors.min(axis=0)) / spread
    max_distance = max(math.sqrt(normalized.shape[1]), 1.0)

    first = max(range(len(pool)), key=lambda i: (pool[i].quality_score, -pool[i].index))
    chosen = [first]
    result: list[tuple[CandidateEvaluation, float, float]] = [
        (pool[first], pool[first].quality_score / 100.0, 1.0)
    ]
    limit = min(keep, len(pool))
    while len(chosen) < limit:
        best_index = -1
        best_combined = -1.0
        best_distance = 0.0
        for index, item in enumerate(pool):
            if index in chosen:
                continue
            distance = min(
                float(np.linalg.norm(normalized[index] - normalized[selected]))
                for selected in chosen
            ) / max_distance
            combined = 0.65 * (item.quality_score / 100.0) + 0.35 * distance
            key = (combined, item.quality_score, -item.index)
            best_key = (
                best_combined,
                pool[best_index].quality_score if best_index >= 0 else -1.0,
                -pool[best_index].index if best_index >= 0 else 0,
            )
            if key > best_key:
                best_index = index
                best_combined = combined
                best_distance = distance
        chosen.append(best_index)
        result.append((pool[best_index], round(best_combined, 6), round(best_distance, 6)))
    return result
