#!/usr/bin/env python
"""Juez objetivo para una carpeta de bits STL (benchmark de fractura).

    .venv/Scripts/python.exe tools/score_bits.py <dir_con_stl> [--label NOMBRE]

Aplica las MISMAS métricas a cualquier salida (la de Sol o la de Opus), para
comparar sin sesgo: nº de bits, % watertight, % una componente, rango de
triángulos y de dimensiones. Imprime una línea-resumen y una tabla. No modifica nada.
"""
from __future__ import annotations
import argparse, glob, json, os
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("directory")
    ap.add_argument("--label", default="")
    ap.add_argument("--json", action="store_true", help="salida JSON")
    a = ap.parse_args()

    try:
        import trimesh
    except ImportError:
        print("! trimesh no instalado (usa el .venv)")
        return 1

    stls = sorted(glob.glob(os.path.join(a.directory, "*.stl")))
    label = a.label or Path(a.directory).name
    if not stls:
        print(f"[{label}] sin STL en {a.directory}")
        return 1

    rows, wt, one = [], 0, 0
    tris_all, maxdims = [], []
    for s in stls:
        m = trimesh.load(s, process=True)
        w = bool(m.is_watertight)
        c = len(m.split(only_watertight=False))
        if w:
            wt += 1
        if c == 1:
            one += 1
        tris_all.append(len(m.faces))
        maxdims.append(round(float(max(m.extents)), 2))
        rows.append({"bit": os.path.basename(s), "watertight": w, "components": c,
                     "tris": len(m.faces), "maxdim": round(float(max(m.extents)), 2)})

    n = len(stls)
    summary = {
        "label": label, "bits": n,
        "watertight_pct": round(100 * wt / n, 1),
        "one_component_pct": round(100 * one / n, 1),
        "tris_min": min(tris_all), "tris_max": max(tris_all),
        "maxdim_min": min(maxdims), "maxdim_max": max(maxdims),
    }
    if a.json:
        print(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False))
        return 0

    print("=" * 60)
    print(f"  BENCHMARK [{label}]")
    print("=" * 60)
    print(f"  bits generados      {n}")
    print(f"  watertight          {wt}/{n}  ({summary['watertight_pct']}%)")
    print(f"  una componente      {one}/{n}  ({summary['one_component_pct']}%)")
    print(f"  triángulos/bit      {summary['tris_min']} – {summary['tris_max']}")
    print(f"  dim máx/bit (mm)    {summary['maxdim_min']} – {summary['maxdim_max']}")
    print("=" * 60)
    print(f"  PUNTUACIÓN CLAVE: {wt}/{n} imprimibles ({summary['watertight_pct']}%)")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
