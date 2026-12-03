#!/usr/bin/env python
"""Valida si un modelo fuente es apto para la fábrica de bits (fractura).

    .venv/Scripts/python.exe tools/check_source_mesh.py <modelo.obj|.fbx|.glb|.stl>

Informa de: nº de piezas, triángulos, dimensiones, orientación (eje más alto),
estanqueidad y componentes; y da un veredicto APTO / APTO CON AVISOS / NO APTO
con qué arreglar. No modifica nada. Exit 0 si carga; 1 si no puede cargar.
"""
from __future__ import annotations
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 2:
        print("uso: check_source_mesh.py <ruta_modelo>")
        return 2
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"NO existe: {path}")
        return 1
    try:
        import trimesh
    except ImportError:
        print("! trimesh no instalado (usa el .venv del proyecto)")
        return 1

    try:
        scene = trimesh.load(path, force="scene")
        parts = len(scene.geometry)
        mesh = trimesh.load(path, force="mesh")  # combinado
    except Exception as e:
        print(f"NO se pudo cargar ({e})")
        return 1

    ext = [float(x) for x in mesh.extents]
    axes = ["X", "Y", "Z"]
    tallest = axes[max(range(3), key=lambda i: ext[i])]
    comps = len(mesh.split(only_watertight=False))
    tris = len(mesh.faces)
    maxdim = max(ext)

    print("=" * 56)
    print(f"  {path.name}")
    print("=" * 56)
    print(f"  piezas en el archivo   {parts}")
    print(f"  triángulos             {tris:,}")
    print(f"  vértices               {len(mesh.vertices):,}")
    print(f"  dimensiones (X,Y,Z)    {[round(x,2) for x in ext]}")
    print(f"  eje más alto           {tallest}")
    print(f"  componentes conexas    {comps}")
    print(f"  watertight (cerrado)   {mesh.is_watertight}")
    print("-" * 56)

    avisos = []
    if tallest != "Z":
        avisos.append(f"eje alto = {tallest}, no Z. Rota a Z-up antes de fracturar "
                      f"(o el resultado saldrá tumbado).")
    if not mesh.is_watertight:
        avisos.append("no es cerrado/manifold. Voronoi igual da trozos, pero el "
                      "interior puede salir sucio; considera cerrarlo (remesh/close) "
                      "o revisa los bits resultantes con el gate --geometry.")
    if tris > 2_000_000:
        avisos.append(f"muy pesado ({tris:,} tri). Decima antes o la fractura irá lenta.")
    if maxdim < 0.01:
        avisos.append("escala diminuta; revísala (aunque la fractura es indiferente "
                      "a la escala, el import puede fallar).")
    if comps > 50:
        avisos.append(f"{comps} componentes sueltas: el modelo ya viene troceado; "
                      "puede que no necesite fractura, o fractura solo alguna parte.")

    if not avisos:
        print("  VEREDICTO: APTO — adelante con la fractura.")
    else:
        print("  VEREDICTO: APTO CON AVISOS")
        for a in avisos:
            print(f"    · {a}")
    print("=" * 56)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
