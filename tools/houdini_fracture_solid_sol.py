"""Solidifica y fractura un asset de superficies en bits STL con Houdini.

Ejemplo:
    hython tools/houdini_fracture_solid_sol.py -- \
        --source assets/masters/_source/objTemple.obj \
        --out build/fracture_sol --pieces 25 --seed 7 --detail
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import hou

REPO = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        default="assets/masters/_source/objTemple.obj",
    )
    parser.add_argument("--out", default="build/fracture_sol")
    parser.add_argument("--pieces", type=int, default=25)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--detail", action="store_true")
    parser.add_argument("--voxel", type=float, default=0.035)
    parser.add_argument("--close-voxels", type=int, default=12)
    parser.add_argument("--erosion", type=float, default=0.018)
    parser.add_argument("--bevel", type=float, default=0.008)
    return parser.parse_args(argv)


def set_first(node: hou.Node, names: list[str], value: object) -> str:
    for name in names:
        parm = node.parm(name)
        if parm is not None:
            parm.set(value)
            return name
    raise RuntimeError(f"{node.type().name()}: no existe ninguno de {names}")


def resolve_repo_path(value: str) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else REPO / path).resolve()


def build_solid(
    geo: hou.Node,
    source: Path,
    voxel: float,
    close_voxels: int,
) -> tuple[hou.Node, hou.Node]:
    file_sop = geo.createNode("file", "SOURCE_OBJ")
    file_sop.parm("file").set(str(source))

    clean = geo.createNode("clean", "CLEAN_SOURCE")
    clean.setInput(0, file_sop)
    set_first(clean, ["fusepts", "consolidatepts"], 1)
    set_first(clean, ["fixoverlap"], 1)

    sdf = geo.createNode("vdbfrompolygons", "SOLIDIFY_SDF")
    sdf.setInput(0, clean)
    sdf.parm("voxelsize").set(voxel)
    sdf.parm("fillinterior").set(1)
    sdf.parm("unsigneddist").set(0)
    sdf.parm("preserveholes").set(0)
    sdf.parm("exteriorbandvoxels").set(4)
    sdf.parm("interiorbandvoxels").set(4)

    close = geo.createNode("vdbreshapesdf", "CLOSE_SDF_GAPS")
    close.setInput(0, sdf)
    close.parm("mask").set(0)
    close.parm("operation").set("close")
    close.parm("radius").set(close_voxels)
    close.parm("iterations").set(1)

    convert = geo.createNode("convertvdb", "SDF_TO_POLYGONS")
    convert.setInput(0, close)
    convert.parm("conversion").set("poly")
    convert.parm("isovalue").set(0.0)
    convert.parm("adaptivity").set(0.01)
    convert.parm("computenormals").set(1)

    solid_clean = geo.createNode("clean", "CLEAN_SOLID")
    solid_clean.setInput(0, convert)
    set_first(solid_clean, ["fusepts", "consolidatepts"], 1)

    connectivity = geo.createNode("connectivity", "SOLID_COMPONENTS")
    connectivity.setInput(0, solid_clean)
    connectivity.parm("connecttype").set("prim")
    connectivity.parm("attribname").set("class")
    connectivity.parm("attribtype").set("int")

    largest = geo.createNode("python", "KEEP_LARGEST_SOLID")
    largest.setInput(0, connectivity)
    largest.parm("python").set(
        "from collections import Counter\n"
        "geo = hou.pwd().geometry()\n"
        "counts = Counter(p.intAttribValue('class') for p in geo.prims())\n"
        "if not counts:\n"
        "    raise hou.NodeError('VDB solidify no produjo polígonos')\n"
        "keep = max(counts, key=lambda key: (counts[key], -key))\n"
        "geo.deletePrims("
        "[p for p in geo.prims() if p.intAttribValue('class') != keep], True)\n"
    )
    return close, largest


def build_fracture(
    geo: hou.Node,
    sdf: hou.Node,
    solid: hou.Node,
    pieces: int,
    seed: int,
) -> hou.Node:
    scatter = geo.createNode("scatter", "VORONOI_CENTERS")
    scatter.setInput(0, sdf)
    scatter.parm("forcetotal").set(1)
    scatter.parm("npts").set(pieces)
    scatter.parm("seed").set(seed)
    scatter.parm("relaxpoints").set(1)
    scatter.parm("relaxiterations").set(2)

    fracture = geo.createNode("voronoifracture", "VORONOI_FRACTURE")
    fracture.setInput(0, solid)
    fracture.setInput(1, scatter)
    fracture.parm("createinteriorsurfaces").set(1)
    fracture.parm("outputpieceattrib").set(1)
    fracture.parm("pieceattrib").set("name")
    fracture.parm("nameprefix").set("piece")
    fracture.parm("computeinteriornormals").set(1)
    fracture.parm("computeexteriornormals").set(1)

    return fracture


def piece_names(node: hou.Node, requested: int) -> tuple[list[str], int]:
    try:
        node.cook(force=True)
    except hou.OperationFailed as exc:
        details = [
            f"{child.path()}: {'; '.join(child.errors())}"
            for child in node.parent().children()
            if child.errors()
        ]
        raise RuntimeError(
            f"No se pudo cocinar {node.path()}: "
            + (" | ".join(details) if details else str(exc))
        ) from exc
    geometry = node.geometry()
    if geometry is None:
        raise RuntimeError(
            f"No se pudo cocinar {node.path()}: {'; '.join(node.errors())}"
        )
    attribute = geometry.findPrimAttrib("name")
    if attribute is None:
        raise RuntimeError("La fractura no produjo el atributo primitivo 'name'")
    counts: dict[str, int] = {}
    for primitive in geometry.prims():
        name = str(primitive.attribValue(attribute))
        counts[name] = counts.get(name, 0) + 1
    ranked = sorted(counts, key=lambda name: (-counts[name], name))
    if len(ranked) < requested:
        raise RuntimeError(
            f"Voronoi produjo {len(ranked)} fragmentos; se pidieron {requested}"
        )
    return ranked[:requested], len(ranked)


def build_piece_detail(
    geo: hou.Node,
    source: hou.Node,
    index: int,
    seed: int,
    erosion: float,
    bevel: float,
) -> hou.Node:
    normal = geo.createNode("normal", f"NORMAL_{index:02d}")
    normal.setInput(0, source)

    mountain = geo.createNode("mountain", f"EROSION_{index:02d}")
    mountain.setInput(0, normal)
    mountain.parm("height").set(erosion)
    mountain.parm("elementsize").set(0.18)
    mountain.parm("offsetx").set(float(seed * 17 + index * 31))
    mountain.parm("offsety").set(float(seed * 11 + index * 19))
    mountain.parm("offsetz").set(float(seed * 7 + index * 13))
    mountain.parm("oct").set(3)
    mountain.parm("rough").set(0.55)
    mountain.parm("updatenmls").set(1)

    polybevel = geo.createNode("polybevel", f"BEVEL_{index:02d}")
    polybevel.setInput(0, mountain)
    polybevel.parm("offset").set(bevel)
    polybevel.parm("divisions").set(1)
    polybevel.parm("detectcollisions").set(1)
    polybevel.parm("stopatcollisions").set(1)

    seal_sdf = geo.createNode("vdbfrompolygons", f"SEAL_SDF_{index:02d}")
    seal_sdf.setInput(0, polybevel)
    seal_sdf.parm("voxelsize").set(0.012)
    seal_sdf.parm("fillinterior").set(1)
    seal_sdf.parm("unsigneddist").set(0)
    seal_sdf.parm("preserveholes").set(0)
    seal_sdf.parm("exteriorbandvoxels").set(4)
    seal_sdf.parm("interiorbandvoxels").set(4)

    seal_convert = geo.createNode("convertvdb", f"SEAL_POLY_{index:02d}")
    seal_convert.setInput(0, seal_sdf)
    seal_convert.parm("conversion").set("poly")
    seal_convert.parm("isovalue").set(0.0)
    seal_convert.parm("adaptivity").set(0.005)
    seal_convert.parm("computenormals").set(1)

    connectivity = geo.createNode("connectivity", f"BIT_COMPONENTS_{index:02d}")
    connectivity.setInput(0, seal_convert)
    connectivity.parm("connecttype").set("prim")
    connectivity.parm("attribname").set("class")
    connectivity.parm("attribtype").set("int")

    largest = geo.createNode("python", f"KEEP_BIT_{index:02d}")
    largest.setInput(0, connectivity)
    largest.parm("python").set(
        "from collections import Counter\n"
        "geo = hou.pwd().geometry()\n"
        "counts = Counter(p.intAttribValue('class') for p in geo.prims())\n"
        "if not counts:\n"
        "    raise hou.NodeError('El sellado del bit no produjo polígonos')\n"
        "keep = max(counts, key=lambda key: (counts[key], -key))\n"
        "geo.deletePrims("
        "[p for p in geo.prims() if p.intAttribValue('class') != keep], True)\n"
    )

    return largest


def export_piece(
    geo: hou.Node,
    assembled: hou.Node,
    name: str,
    index: int,
    output: Path,
    args: argparse.Namespace,
) -> dict[str, object]:
    blast = geo.createNode("blast", f"ISOLATE_{index:02d}")
    blast.setInput(0, assembled)
    blast.parm("group").set(f'@name="{name}"')
    blast.parm("grouptype").set(4)
    blast.parm("negate").set(1)

    tail = (
        build_piece_detail(
            geo,
            blast,
            index,
            args.seed,
            args.erosion,
            args.bevel,
        )
        if args.detail
        else blast
    )
    geometry = tail.geometry()
    if not geometry.prims():
        raise RuntimeError(f"La selección de {name} quedó vacía")

    target = output / f"bit_{index:02d}.stl"
    rop = geo.createNode("rop_geometry", f"EXPORT_{index:02d}")
    rop.setInput(0, tail)
    rop.parm("sopoutput").set(str(target))
    rop.render()
    size = target.stat().st_size if target.exists() else 0
    if size <= 100:
        raise RuntimeError(f"Exportación vacía o incompleta: {target}")
    return {
        "bit": index,
        "piece_name": name,
        "stl": str(target),
        "bytes": size,
        "points": len(geometry.points()),
        "primitives": len(geometry.prims()),
    }


def main() -> int:
    args = parse_args()
    if args.pieces < 2:
        raise ValueError("--pieces debe ser al menos 2")
    source = resolve_repo_path(args.source)
    if not source.is_file():
        raise FileNotFoundError(source)
    output = resolve_repo_path(args.out)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    started = time.perf_counter()
    object_context = hou.node("/obj")
    previous = object_context.node("FRACTURE_SOL")
    if previous:
        previous.destroy()
    geo = object_context.createNode("geo", "FRACTURE_SOL")
    for child in geo.children():
        child.destroy()

    sdf, solid = build_solid(geo, source, args.voxel, args.close_voxels)
    assembled = build_fracture(geo, sdf, solid, args.pieces, args.seed)

    solid_geometry = solid.geometry()
    names, raw_fragments = piece_names(assembled, args.pieces)

    results = [
        export_piece(geo, assembled, name, index, output, args)
        for index, name in enumerate(names)
    ]
    elapsed = time.perf_counter() - started
    report = {
        "schema": "cartographia.houdini-fracture-sol/1",
        "source": str(source),
        "output": str(output),
        "requested_pieces": args.pieces,
        "exported_pieces": len(results),
        "raw_voronoi_fragments": raw_fragments,
        "seed": args.seed,
        "detail": bool(args.detail),
        "voxel_size": args.voxel,
        "close_voxels": args.close_voxels,
        "erosion": args.erosion,
        "bevel": args.bevel,
        "solid_points": len(solid_geometry.points()),
        "solid_primitives": len(solid_geometry.prims()),
        "seconds": elapsed,
        "bits": results,
    }
    (output / "fracture_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        "CARTOGRAPHIA_FRACTURE_SOL "
        f"bits_ok={len(results)}/{args.pieces} "
        f"solid_prims={len(solid_geometry.prims())} "
        f"seconds={elapsed:.2f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
