"""Informe de malla y exportación a disco.

Última capa del núcleo: mide la malla resultante y la escribe en los formatos
pedidos. El informe es el contrato de verificación —watertight, componentes,
volumen, dimensiones— del que dependen el gate y los validadores.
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


def mesh_report(mesh: trimesh.Trimesh, plan: dict[str, Any], pitch: float, source_meshes: int) -> dict[str, Any]:
    extents = mesh.extents.tolist() if len(mesh.vertices) else [0,0,0]
    components = len(mesh.split(only_watertight=False)) if len(mesh.faces) else 0
    bounds = plan["bounds_mm"]
    return {
        "schema": "cartographia.mesh-report/2",
        "name": plan["name"],
        "category": plan["category"],
        "seed": plan["seed"],
        "voxel_mm": pitch,
        "source_elements": source_meshes,
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
        "dimensions_mm": {"width": float(extents[0]), "depth": float(extents[1]), "height": float(extents[2])},
        "target_bounds_mm": bounds,
        "components": components,
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "volume_mm3": float(abs(mesh.volume)) if mesh.is_volume else None,
        "bounds_ok": bool(extents[0] <= float(bounds["width"])+1e-3 and extents[1] <= float(bounds["depth"])+1e-3 and extents[2] <= float(bounds["height"])+1e-3),
    }


def export_mesh(mesh: trimesh.Trimesh, output_dir: str | Path, name: str, formats: list[str]) -> list[dict[str, Any]]:
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    results=[]
    for fmt in formats:
        fmt=fmt.lower()
        if fmt in {"plan","json"}: continue
        suffix = ".glb" if fmt == "glb" else f".{fmt}"
        path=out/f"{name}{suffix}"
        try:
            mesh.export(path)
            results.append({"format":fmt,"ok":True,"path":str(path.resolve()),"bytes":path.stat().st_size})
        except Exception as exc:
            results.append({"format":fmt,"ok":False,"error":str(exc)})
    return results
