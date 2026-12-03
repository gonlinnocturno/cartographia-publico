"""Prueba reproducible de asentamiento físico de escombros con Houdini Bullet.

Consume una carpeta de STL ya fracturados, simula su caída como cuerpos rígidos
y exporta tanto las piezas asentadas como una versión VDB fusionada e imprimible.

Ejemplo:
    hython tools/houdini_rbd_rubble_test.py -- \
        --bits build/fracture_sol \
        --out build/rbd_rubble_test \
        --frame 96 --seed 7
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

import hou


REPO = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(
        description="Simula con Bullet una tanda de bits fracturados."
    )
    parser.add_argument("--bits", default="build/fracture_sol")
    parser.add_argument("--out", default="build/rbd_rubble_test")
    parser.add_argument("--frame", type=int, default=144)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--drop-height", type=float, default=0.35)
    parser.add_argument("--impulse", type=float, default=0.08)
    parser.add_argument("--spin", type=float, default=0.5)
    parser.add_argument("--density", type=float, default=2400.0)
    parser.add_argument("--friction", type=float, default=0.85)
    parser.add_argument("--bounce", type=float, default=0.06)
    parser.add_argument("--substeps", type=int, default=5)
    parser.add_argument("--fuse-voxel", type=float, default=0.025)
    parser.add_argument("--close-voxels", type=int, default=2)
    parser.add_argument("--base-thickness", type=float, default=0.12)
    parser.add_argument("--base-margin", type=float, default=0.08)
    parser.add_argument(
        "--export-scale-mm",
        type=float,
        default=8.0,
        help="Escala final aplicada a las unidades del OBJ antes de exportar.",
    )
    return parser.parse_args(argv)


def resolve_repo_path(value: str) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else REPO / path).resolve()


def prepare_output(value: str) -> Path:
    output = resolve_repo_path(value)
    build_root = (REPO / "build").resolve()
    if output == build_root or build_root not in output.parents:
        raise ValueError("--out debe ser una subcarpeta de build/")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    return output


def set_parm(node: hou.Node, name: str, value: object) -> None:
    parm = node.parm(name)
    if parm is None:
        raise RuntimeError(f"{node.type().name()}: no existe el parámetro {name}")
    parm.set(value)


def cook_geometry(node: hou.Node) -> hou.Geometry:
    try:
        node.cook(force=True)
    except hou.OperationFailed as exc:
        errors = [
            f"{child.path()}: {'; '.join(child.errors())}"
            for child in node.parent().children()
            if child.errors()
        ]
        raise RuntimeError(
            f"No se pudo cocinar {node.path()}: "
            + (" | ".join(errors) if errors else str(exc))
        ) from exc
    geometry = node.geometry()
    if geometry is None:
        raise RuntimeError(f"{node.path()} no produjo geometría")
    return geometry


def load_named_bits(geo: hou.Node, files: list[Path]) -> hou.Node:
    named_nodes: list[hou.Node] = []
    for index, source in enumerate(files):
        file_sop = geo.createNode("file", f"BIT_FILE_{index:02d}")
        set_parm(file_sop, "file", str(source))

        name_sop = geo.createNode("python", f"BIT_NAME_{index:02d}")
        name_sop.setInput(0, file_sop)
        piece_name = f"piece_{index:02d}"
        set_parm(
            name_sop,
            "python",
            "geo = hou.pwd().geometry()\n"
            "attrib = geo.findPrimAttrib('name')\n"
            "if attrib is None:\n"
            "    attrib = geo.addAttrib(hou.attribType.Prim, 'name', '')\n"
            f"for prim in geo.prims(): prim.setAttribValue(attrib, {piece_name!r})\n",
        )
        named_nodes.append(name_sop)

    merge = geo.createNode("merge", "MERGE_BITS")
    for index, node in enumerate(named_nodes):
        merge.setInput(index, node)
    return merge


def build_simulation(geo: hou.Node, source: hou.Node, args: argparse.Namespace) -> hou.Node:
    # Cartographia usa Z-up; Bullet/Houdini trabaja naturalmente con Y-up.
    to_y_up = geo.createNode("xform", "TO_Y_UP")
    to_y_up.setInput(0, source)
    set_parm(to_y_up, "rx", -90.0)

    lift = geo.createNode("xform", "DROP_HEIGHT")
    lift.setInput(0, to_y_up)
    set_parm(lift, "ty", args.drop_height)

    configure = geo.createNode("rbdconfigure", "RBD_STONE")
    configure.setInput(0, lift)
    set_parm(configure, "createpackedfragments", 1)
    set_parm(configure, "nameprefix", "rubble")
    set_parm(configure, "addactive1", 1)
    set_parm(configure, "active1", 1)
    set_parm(configure, "addgeorep1", 1)
    set_parm(configure, "georep1", "convexhull")
    set_parm(configure, "adddensity1", 0)
    set_parm(configure, "adduserdensity1", 1)
    set_parm(configure, "userdensity1", args.density)
    set_parm(configure, "addfriction1", 0)
    set_parm(configure, "adduserfriction1", 1)
    set_parm(configure, "userfriction1", args.friction)
    set_parm(configure, "addbounce1", 0)
    set_parm(configure, "adduserbounce1", 1)
    set_parm(configure, "userbounce1", args.bounce)

    kick = geo.createNode("attribwrangle", "INITIAL_IMPULSE")
    kick.setInput(0, configure)
    set_parm(kick, "class", "point")
    set_parm(
        kick,
        "snippet",
        "float seed = chf('seed');\n"
        "float impulse = chf('impulse');\n"
        "float spin = chf('spin');\n"
        "float rx = fit01(rand(@ptnum * 17.17 + seed), -1, 1);\n"
        "float rz = fit01(rand(@ptnum * 31.31 + seed * 3), -1, 1);\n"
        "v@v = set(rx * impulse, 0, rz * impulse);\n"
        "v@w = set(\n"
        "    fit01(rand(@ptnum * 11.11 + seed), -spin, spin),\n"
        "    fit01(rand(@ptnum * 13.13 + seed), -spin, spin),\n"
        "    fit01(rand(@ptnum * 19.19 + seed), -spin, spin));\n",
    )
    kick.addSpareParmTuple(
        hou.FloatParmTemplate("seed", "Seed", 1, default_value=(float(args.seed),))
    )
    kick.addSpareParmTuple(
        hou.FloatParmTemplate(
            "impulse", "Impulse", 1, default_value=(args.impulse,)
        )
    )
    kick.addSpareParmTuple(
        hou.FloatParmTemplate("spin", "Spin", 1, default_value=(args.spin,))
    )

    solver = geo.createNode("rbdbulletsolver", "BULLET_SETTLE")
    solver.setInput(0, kick)
    set_parm(solver, "startframe", 1)
    set_parm(solver, "solvefirstframe", 1)
    set_parm(solver, "substep", 2)
    set_parm(solver, "substeps", args.substeps)
    set_parm(solver, "useground", "1")
    set_parm(solver, "ground_bounce", args.bounce)
    set_parm(solver, "ground_friction", args.friction)
    set_parm(solver, "addgravity", 1)
    set_parm(solver, "gravityx", 0.0)
    set_parm(solver, "gravityy", -9.80665)
    set_parm(solver, "gravityz", 0.0)
    return solver


def build_outputs(
    geo: hou.Node,
    solver: hou.Node,
    args: argparse.Namespace,
) -> tuple[hou.Node, hou.Node, dict[str, object]]:
    unpack = geo.createNode("unpack", "UNPACK_SETTLED")
    unpack.setInput(0, solver)
    set_parm(unpack, "dotransform", 1)
    set_parm(unpack, "transfer_attributes", "name")

    to_z_up = geo.createNode("xform", "BACK_TO_Z_UP")
    to_z_up.setInput(0, unpack)
    set_parm(to_z_up, "rx", 90.0)

    raw_geometry = cook_geometry(to_z_up)
    bounds = raw_geometry.boundingBox()
    size = bounds.sizevec()
    minimum = bounds.minvec()
    maximum = bounds.maxvec()

    base = geo.createNode("box", "PRINT_BASE")
    set_parm(base, "sizex", float(size[0]) + 2.0 * args.base_margin)
    set_parm(base, "sizey", float(size[1]) + 2.0 * args.base_margin)
    set_parm(base, "sizez", args.base_thickness)
    set_parm(base, "tx", 0.5 * (float(minimum[0]) + float(maximum[0])))
    set_parm(base, "ty", 0.5 * (float(minimum[1]) + float(maximum[1])))
    set_parm(
        base,
        "tz",
        float(minimum[2]) - 0.5 * args.base_thickness
        + 2.0 * args.fuse_voxel,
    )

    with_base = geo.createNode("merge", "RUBBLE_PLUS_BASE")
    with_base.setInput(0, to_z_up)
    with_base.setInput(1, base)

    sdf = geo.createNode("vdbfrompolygons", "FUSE_TO_SDF")
    sdf.setInput(0, with_base)
    set_parm(sdf, "voxelsize", args.fuse_voxel)
    set_parm(sdf, "fillinterior", 1)
    set_parm(sdf, "unsigneddist", 0)
    set_parm(sdf, "preserveholes", 0)
    set_parm(sdf, "exteriorbandvoxels", 4)
    set_parm(sdf, "interiorbandvoxels", 4)

    close = geo.createNode("vdbreshapesdf", "CLOSE_CONTACT_GAPS")
    close.setInput(0, sdf)
    set_parm(close, "mask", 0)
    set_parm(close, "operation", "close")
    set_parm(close, "radius", args.close_voxels)
    set_parm(close, "iterations", 1)

    polygons = geo.createNode("convertvdb", "PRINTABLE_POLYGONS")
    polygons.setInput(0, close)
    set_parm(polygons, "conversion", "poly")
    set_parm(polygons, "isovalue", 0.0)
    set_parm(polygons, "adaptivity", 0.005)
    set_parm(polygons, "computenormals", 1)

    connectivity = geo.createNode("connectivity", "PRINT_COMPONENTS")
    connectivity.setInput(0, polygons)
    set_parm(connectivity, "connecttype", "prim")
    set_parm(connectivity, "attribname", "class")
    set_parm(connectivity, "attribtype", "int")

    largest = geo.createNode("python", "KEEP_PRINTABLE_COMPONENT")
    largest.setInput(0, connectivity)
    set_parm(
        largest,
        "python",
        "from collections import Counter\n"
        "geo = hou.pwd().geometry()\n"
        "counts = Counter(p.intAttribValue('class') for p in geo.prims())\n"
        "if not counts:\n"
        "    raise hou.NodeError('La fusión VDB no produjo polígonos')\n"
        "keep = max(counts, key=lambda key: (counts[key], -key))\n"
        "geo.deletePrims("
        "[p for p in geo.prims() if p.intAttribValue('class') != keep], True)\n",
    )

    raw_scaled = geo.createNode("xform", "RAW_EXPORT_MM")
    raw_scaled.setInput(0, to_z_up)
    set_parm(raw_scaled, "scale", args.export_scale_mm)

    print_scaled = geo.createNode("xform", "PRINT_EXPORT_MM")
    print_scaled.setInput(0, largest)
    set_parm(print_scaled, "scale", args.export_scale_mm)
    print_scaled.setDisplayFlag(True)
    print_scaled.setRenderFlag(True)

    metrics = {
        "settled_bounds_source_units": {
            "min": [float(value) for value in minimum],
            "max": [float(value) for value in maximum],
            "dimensions": [float(value) for value in size],
        }
    }
    return raw_scaled, print_scaled, metrics


def export_geometry(
    geo: hou.Node,
    source: hou.Node,
    target: Path,
    node_name: str,
) -> None:
    rop = geo.createNode("rop_geometry", node_name)
    rop.setInput(0, source)
    set_parm(rop, "sopoutput", str(target))
    rop.render()
    if not target.is_file() or target.stat().st_size <= 100:
        raise RuntimeError(f"Exportación vacía o incompleta: {target}")


def point_speed_metrics(geometry: hou.Geometry) -> dict[str, float]:
    velocity = geometry.findPointAttrib("v")
    angular = geometry.findPointAttrib("w")
    speeds = (
        [hou.Vector3(point.attribValue(velocity)).length() for point in geometry.points()]
        if velocity is not None
        else []
    )
    spins = (
        [hou.Vector3(point.attribValue(angular)).length() for point in geometry.points()]
        if angular is not None
        else []
    )
    stationary = sum(
        linear <= 1e-6 and rotation <= 1e-6
        for linear, rotation in zip(speeds, spins)
    )
    return {
        "max_linear_speed": max(speeds, default=math.nan),
        "mean_linear_speed": sum(speeds) / len(speeds) if speeds else math.nan,
        "max_angular_speed": max(spins, default=math.nan),
        "mean_angular_speed": sum(spins) / len(spins) if spins else math.nan,
        "stationary_points": stationary,
        "points_measured": min(len(speeds), len(spins)),
    }


def main() -> int:
    args = parse_args()
    if args.frame < 2:
        raise ValueError("--frame debe ser al menos 2")
    if args.substeps < 1:
        raise ValueError("--substeps debe ser al menos 1")
    if args.export_scale_mm <= 0 or args.fuse_voxel <= 0:
        raise ValueError("Las escalas y el voxel deben ser positivos")

    bits_dir = resolve_repo_path(args.bits)
    files = sorted(bits_dir.glob("*.stl"))
    if len(files) < 2:
        raise FileNotFoundError(f"Se esperaban al menos 2 STL en {bits_dir}")

    output = prepare_output(args.out)

    started = time.perf_counter()
    object_context = hou.node("/obj")
    previous = object_context.node("CARTOGRAPHIA_RBD_RUBBLE")
    if previous is not None:
        previous.destroy()
    geo = object_context.createNode("geo", "CARTOGRAPHIA_RBD_RUBBLE")
    for child in geo.children():
        child.destroy()

    merged = load_named_bits(geo, files)
    solver = build_simulation(geo, merged, args)

    hou.playbar.setFrameRange(1, args.frame)
    hou.playbar.setPlaybackRange(1, args.frame)
    hou.setFrame(args.frame)
    simulated = cook_geometry(solver)
    speed_metrics = point_speed_metrics(simulated)

    raw, printable, bounds_metrics = build_outputs(geo, solver, args)
    raw_obj = output / "rubble_settled_raw.obj"
    printable_stl = output / "rubble_settled_print.stl"
    packed_cache = output / "rubble_settled_packed.bgeo.sc"
    hip_file = output / "rbd_rubble_test.hipnc"

    export_geometry(geo, raw, raw_obj, "EXPORT_RAW_OBJ")
    export_geometry(geo, printable, printable_stl, "EXPORT_PRINT_STL")
    export_geometry(geo, solver, packed_cache, "EXPORT_PACKED_CACHE")
    geo.layoutChildren()
    hou.hipFile.save(str(hip_file))

    printable_geometry = cook_geometry(printable)
    elapsed = time.perf_counter() - started
    report = {
        "schema": "cartographia.houdini-rbd-rubble/1",
        "bits_directory": str(bits_dir),
        "input_pieces": len(files),
        "frame": args.frame,
        "fps": hou.fps(),
        "seconds": elapsed,
        "seed": args.seed,
        "drop_height": args.drop_height,
        "initial_impulse": args.impulse,
        "initial_spin": args.spin,
        "density_kg_m3": args.density,
        "friction": args.friction,
        "bounce": args.bounce,
        "substeps": args.substeps,
        "fuse_voxel_source_units": args.fuse_voxel,
        "close_voxels": args.close_voxels,
        "export_scale_mm": args.export_scale_mm,
        "simulated_points": len(simulated.points()),
        "simulated_packed_primitives": len(simulated.prims()),
        "print_points": len(printable_geometry.points()),
        "print_primitives": len(printable_geometry.prims()),
        "motion_at_export": speed_metrics,
        **bounds_metrics,
        "outputs": {
            "raw_obj": str(raw_obj),
            "print_stl": str(printable_stl),
            "packed_cache": str(packed_cache),
            "hip": str(hip_file),
        },
    }
    report_file = output / "rbd_report.json"
    report_file.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )
    print(
        "CARTOGRAPHIA_RBD_RUBBLE "
        f"pieces={len(files)} frame={args.frame} "
        f"max_speed={speed_metrics['max_linear_speed']:.6f} "
        f"print_prims={len(printable_geometry.prims())} "
        f"seconds={elapsed:.2f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
