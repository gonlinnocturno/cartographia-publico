#!/usr/bin/env python
"""Fractura una malla en bits, con el proveedor que haya o el que se pida.

    .venv/bin/python tools/fracture.py --source assets/x.obj -o build/bits \
        --pieces 25 --seed 7 --voxel 0.6

    .venv/bin/python tools/fracture.py --list        # qué proveedores hay

El proveedor por defecto es `voxel`: no necesita ninguna aplicación instalada,
es determinista y no arrastra restricción de licencia. `--provider auto` elige
el primero disponible de `--prefer`, cuyo orden por defecto pone delante las
opciones sin restricción comercial (ver R-01 en `docs/RISKS.md`).

Sea cual sea el proveedor, la salida es la misma: las piezas y un
`fracture_report.json` con el esquema `cartographia.fracture-report/1`. Ese es
el punto: cambiar de herramienta no cambia lo que lee el resto del sistema.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

import fracture_adapters  # noqa: E402,F401  (registra los adaptadores DCC)
from cartographia_generator.fracture import (  # noqa: E402
    FractureError,
    FractureRequest,
    available,
    check_report,
    get,
    names,
    resolve,
)

DEFAULT_PREFERENCE = "voxel,blender,houdini"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", help="malla de entrada (.obj/.stl/.glb/.ply)")
    p.add_argument("-o", "--out", default="build/fracture", help="carpeta de salida")
    p.add_argument("--provider", default="voxel", help="nombre del proveedor, o `auto`")
    p.add_argument("--prefer", default=DEFAULT_PREFERENCE, help="orden para `auto`")
    p.add_argument("--pieces", type=int, default=25)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--voxel", type=float, default=0.6)
    p.add_argument("--detail", type=float, default=0.0, help="amplitud de erosión, 0 = sin detalle")
    p.add_argument("--formats", default="stl", help="lista separada por comas")
    p.add_argument("--list", action="store_true", help="lista proveedores y sale")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.list:
        usable = set(available())
        for name in names():
            mark = "disponible" if name in usable else "no disponible aquí"
            print(f"  {name:<10} {mark}")
        return 0

    if not args.source:
        print("! falta --source (o usa --list)")
        return 2

    request = FractureRequest(
        source=(REPO / args.source).resolve() if not Path(args.source).is_absolute() else Path(args.source),
        output_dir=(REPO / args.out).resolve() if not Path(args.out).is_absolute() else Path(args.out),
        pieces=args.pieces,
        seed=args.seed,
        voxel=args.voxel,
        detail=args.detail,
        formats=tuple(f.strip() for f in args.formats.split(",") if f.strip()),
    )

    try:
        provider = (
            resolve([n.strip() for n in args.prefer.split(",") if n.strip()])
            if args.provider == "auto"
            else get(args.provider)
        )
        result = provider.fracture(request)
    except FractureError as exc:
        print(f"! {exc}")
        return 1

    report = result.as_report()
    check_report(report)
    report_path = Path(request.output_dir) / "fracture_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"  proveedor           {report['provider']}")
    print(f"  piezas exportadas   {report['pieces_exported']}/{report['pieces_requested']}")
    print(f"  watertight          {report['watertight_pct']}%")
    print(f"  una componente      {report['one_component_pct']}%")
    print(f"  informe             {report_path}")
    print(
        f"CARTOGRAPHIA_FRACTURE provider={report['provider']} "
        f"bits_ok={report['pieces_exported']}/{report['pieces_requested']} "
        f"watertight={report['watertight_pct']}%"
    )
    return 0 if report["pieces_exported"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
