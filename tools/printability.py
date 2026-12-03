#!/usr/bin/env python
"""Análisis de imprimibilidad sobre la malla, sin impresora. ROADMAP 4.3.

    .venv/bin/python tools/printability.py samples/generated/bones/*.stl
    .venv/bin/python tools/printability.py pieza.stl --voxel 0.25 --json

**Qué problema resuelve, y cuál no.** El usuario no tiene impresora (R-02 en
`docs/RISKS.md`, restricción declarada y no descuido), así que todo el juicio de
calidad es sobre pantalla. Eso deja abierto el riesgo de llevar meses optimizando
contra un criterio que no predice el resultado físico. Esto no lo cierra —solo
imprimir lo cerraría— pero acerca el criterio de pantalla a los **modos de fallo
reales de una impresora de resina**, que sí se pueden medir sobre la malla:

1. **Paredes finas.** Se rompen al despegar de la FEP o al manipular la pieza.
2. **Voladizos.** Superficie que empieza en el aire, sin nada debajo que la
   sostenga.
3. **Volumen atrapado.** Una cavidad cerrada retiene resina y genera succión al
   subir la plataforma: arranca la pieza o la deforma. Es el fallo más caro
   porque no se ve en pantalla.
4. **Islas.** Material que aparece flotando en una capa sin contacto con la
   anterior. Sin soportes, se queda pegado a la película.
5. **Cuellos.** Sección mínima a lo largo de Z: por donde la pieza se parte.

**Los umbrales son política declarada, no medición.** Sin impresora no hay forma
de calibrarlos contra resultados reales: son valores de partida razonables para
resina, y están puestos como constantes con nombre para que se puedan discutir y
cambiar. Igual que `CROSS_HARNESS_MARGIN` en el benchmark, se marcan como lo que
son.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import trimesh

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

# La medida vive en el núcleo: `selection.py` la necesita y el núcleo no puede
# importar de `tools/`. Aquí queda solo la interfaz de línea de comandos.
from cartographia_generator.printability import (  # noqa: E402
    DEFAULT_MIN_NECK_MM2,
    DEFAULT_MIN_THICKNESS_MM,
    DEFAULT_OVERHANG_DEG,
    DEFAULT_VOXEL_MM,
    analyse,
)

def analyse_path(path: Path, **kwargs) -> dict[str, Any]:
    mesh = trimesh.load(path, force="mesh", process=True)
    if mesh is None or not len(getattr(mesh, "faces", [])):
        raise ValueError(f"{path.name} no contiene triángulos")
    report = analyse(mesh, **kwargs)
    report["source"] = str(path)
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("meshes", nargs="+", type=Path)
    p.add_argument("--voxel", type=float, default=DEFAULT_VOXEL_MM)
    p.add_argument("--min-thickness", type=float, default=DEFAULT_MIN_THICKNESS_MM)
    p.add_argument("--overhang-deg", type=float, default=DEFAULT_OVERHANG_DEG)
    p.add_argument("--min-neck", type=float, default=DEFAULT_MIN_NECK_MM2)
    p.add_argument("--json", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    reports = []
    for path in args.meshes:
        try:
            reports.append(analyse_path(
                path, voxel_mm=args.voxel, min_thickness_mm=args.min_thickness,
                overhang_deg=args.overhang_deg, min_neck_mm2=args.min_neck,
            ))
        except (OSError, ValueError, MemoryError) as exc:
            print(f"! {path.name}: {exc}")
            return 1

    if args.json:
        print(json.dumps(reports, indent=2, ensure_ascii=False))
        return 0

    print(f"{'pieza':<28}{'fino%':>7}{'volad%':>8}{'atrap':>7}{'islas':>7}"
          f"{'cuello':>9}{'carga':>8}  veredicto")
    print("-" * 92)
    for row in reports:
        print(
            f"{Path(row['source']).name:<28}"
            f"{row['thickness']['thin_fraction'] * 100:>6.1f}%"
            f"{row['overhangs']['area_fraction'] * 100:>7.1f}%"
            f"{row['trapped']['count']:>7}"
            f"{row['islands']['count']:>7}"
            f"{row['min_cross_section']['area_mm2']:>9.2f}"
            f"{row['worst_section']['load_ratio_mm']:>8.1f}  "
            f"{row['verdict']}"
        )
    flagged = [r for r in reports if r["problems"]]
    for row in flagged:
        print(f"\n{Path(row['source']).name}:")
        for problem in row["problems"]:
            print(f"  · {problem}")
    print(f"\nCARTOGRAPHIA_PRINTABILITY piezas={len(reports)} con_hallazgos={len(flagged)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
