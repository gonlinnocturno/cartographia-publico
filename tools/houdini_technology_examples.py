"""Genera 2 ejemplos por categoría con tecnologías nativas de Houdini.

Ejemplo:
    hython tools/houdini_technology_examples.py -- \
        --out build/technology_examples --voxel 0.35
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

import hou

from technology_examples_manifest import rows


REPO = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="build/technology_examples")
    parser.add_argument("--voxel", type=float, default=0.35)
    parser.add_argument("--only", choices=sorted({r["category"] for r in rows()}))
    parser.add_argument("--keep-output", action="store_true")
    return parser.parse_args(argv)


def set_parm(node: hou.Node, name: str, value: object) -> None:
    parm = node.parm(name)
    if parm is None:
        raise RuntimeError(f"{node.type().name()}: falta parámetro {name}")
    parm.set(value)


def set_tuple(node: hou.Node, name: str, values: tuple[float, ...]) -> None:
    parm = node.parmTuple(name)
    if parm is None:
        raise RuntimeError(f"{node.type().name()}: falta parámetro tuple {name}")
    parm.set(values)


def unique(prefix: str) -> str:
    unique.counter += 1
    return f"{prefix}_{unique.counter:04d}"


unique.counter = 0


def merge(geo: hou.Node, nodes: list[hou.Node], label: str) -> hou.Node:
    node = geo.createNode("merge", unique(label))
    for index, source in enumerate(nodes):
        node.setInput(index, source)
    return node


def box(
    geo: hou.Node,
    size: tuple[float, float, float],
    pos: tuple[float, float, float],
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    label: str = "BOX",
) -> hou.Node:
    node = geo.createNode("box", unique(label))
    set_tuple(node, "size", size)
    set_tuple(node, "t", pos)
    set_tuple(node, "r", rot)
    return node


def sphere(
    geo: hou.Node,
    radius: tuple[float, float, float],
    pos: tuple[float, float, float],
    label: str = "SPHERE",
) -> hou.Node:
    node = geo.createNode("sphere", unique(label))
    set_parm(node, "type", 1)
    set_tuple(node, "rad", radius)
    set_tuple(node, "t", pos)
    set_parm(node, "rows", 18)
    set_parm(node, "cols", 28)
    return node


def tube(
    geo: hou.Node,
    radius: tuple[float, float],
    height: float,
    pos: tuple[float, float, float],
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    cols: int = 16,
    label: str = "TUBE",
) -> hou.Node:
    node = geo.createNode("tube", unique(label))
    set_parm(node, "type", 1)
    set_parm(node, "orient", 2)
    set_parm(node, "cap", 1)
    set_tuple(node, "rad", radius)
    set_parm(node, "height", height)
    set_tuple(node, "t", pos)
    set_tuple(node, "r", rot)
    set_parm(node, "cols", cols)
    return node


def platonic(
    geo: hou.Node,
    kind: int,
    radius: float,
    pos: tuple[float, float, float],
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    label: str = "PLATONIC",
) -> hou.Node:
    node = geo.createNode("platonic", unique(label))
    set_parm(node, "type", kind)
    set_parm(node, "radius", radius)
    set_tuple(node, "t", pos)
    set_tuple(node, "r", rot)
    return node


def wire_between(
    geo: hou.Node,
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    radius: float,
    label: str = "WIRE",
) -> hou.Node:
    delta = tuple(end[i] - start[i] for i in range(3))
    distance = math.sqrt(sum(value * value for value in delta))
    direction = tuple(value / distance for value in delta)
    line = geo.createNode("line", unique(f"{label}_LINE"))
    set_tuple(line, "origin", start)
    set_tuple(line, "dir", direction)
    set_parm(line, "dist", distance)
    set_parm(line, "points", max(3, int(distance / 1.5)))
    polywire = geo.createNode("polywire", unique(f"{label}_SWEEP"))
    polywire.setInput(0, line)
    set_parm(polywire, "radius", radius)
    set_parm(polywire, "div", 8)
    set_parm(polywire, "segs", 2)
    return polywire


def points_node(
    geo: hou.Node,
    points: list[tuple[float, float, float, float, float]],
    label: str,
) -> hou.Node:
    """Crea puntos P, pscale y rotación Z en radianes."""
    node = geo.createNode("python", unique(label))
    script = (
        "geo = hou.pwd().geometry()\n"
        "pscale = geo.addAttrib(hou.attribType.Point, 'pscale', 1.0)\n"
        "orient = geo.addAttrib(hou.attribType.Point, 'orient', hou.Quaternion())\n"
        f"rows = {points!r}\n"
        "for x, y, z, scale, angle in rows:\n"
        "    point = geo.createPoint()\n"
        "    point.setPosition((x, y, z))\n"
        "    point.setAttribValue(pscale, scale)\n"
        "    point.setAttribValue(orient, hou.Quaternion(hou.hmath.buildRotate((0, 0, angle))))\n"
    )
    set_parm(node, "python", script)
    return node


def build_rock(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    masses: list[hou.Node] = []
    for index in range(7):
        angle = 2.0 * math.pi * index / 7.0 + rng.uniform(-0.25, 0.25)
        distance = 3.0 + rng.uniform(0.0, 6.5)
        x, y = distance * math.cos(angle), distance * math.sin(angle)
        radius = rng.uniform(3.8, 6.2)
        z = 1.5 + radius * rng.uniform(0.55, 0.85)
        if index % 2:
            masses.append(
                platonic(
                    geo,
                    3,
                    radius,
                    (x, y, z),
                    (rng.uniform(0, 40), rng.uniform(0, 40), rng.uniform(0, 90)),
                    "ROCK_FACET",
                )
            )
        else:
            masses.append(
                sphere(
                    geo,
                    (radius, radius * rng.uniform(0.65, 0.9), radius * rng.uniform(0.7, 1.25)),
                    (x, y, z),
                    "ROCK_MASS",
                )
            )
    normal = geo.createNode("normal", unique("ROCK_NORMAL"))
    normal.setInput(0, merge(geo, masses, "ROCK_CLUSTER"))
    mountain = geo.createNode("mountain", unique("ROCK_EROSION"))
    mountain.setInput(0, normal)
    set_parm(mountain, "height", 0.55 + variant * 0.12)
    set_parm(mountain, "elementsize", 2.7)
    set_parm(mountain, "oct", 4)
    set_parm(mountain, "rough", 0.62)
    set_tuple(mountain, "offset", (seed * 0.17, seed * 0.11, seed * 0.07))
    set_parm(mountain, "updatenmls", 1)
    return mountain


def build_terrain(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    heightfield = geo.createNode("heightfield", unique("HEIGHTFIELD"))
    set_tuple(heightfield, "size", (30.0, 26.0))
    set_parm(heightfield, "gridspacing", 0.55)
    noise = geo.createNode("heightfield_noise", unique("HF_NOISE"))
    noise.setInput(0, heightfield)
    set_parm(noise, "amp", 5.0 + variant)
    set_parm(noise, "elementsize", 5.5 - variant * 0.4)
    set_tuple(noise, "offset", (seed * 0.13, seed * 0.07, seed * 0.03))
    set_parm(noise, "oct", 4)
    set_parm(noise, "rough", 0.58)
    erode = geo.createNode("heightfield_erode::3.0", unique("HF_ERODE"))
    erode.setInput(0, noise)
    set_parm(erode, "seed", seed)
    set_parm(erode, "iterations", 3 + variant)
    set_parm(erode, "freezeframe", 4 + variant)
    set_parm(erode, "erosionscale", 1.0)
    convert = geo.createNode("convertheightfield", unique("HF_TO_POLYGONS"))
    convert.setInput(0, erode)
    set_parm(convert, "conversion", 0)
    set_parm(convert, "surftype", 4)
    set_parm(convert, "doextrude", 1)
    set_parm(convert, "depth", -2.0)
    rotate = geo.createNode("xform", unique("HF_Z_UP"))
    rotate.setInput(0, convert)
    set_parm(rotate, "rx", 90.0)
    return rotate


def offset_fracture_pieces(geo: hou.Node, source: hou.Node, seed: int, label: str) -> hou.Node:
    node = geo.createNode("python", unique(label))
    node.setInput(0, source)
    script = (
        "import random\n"
        "geo = hou.pwd().geometry()\n"
        "name_attrib = geo.findPrimAttrib('name')\n"
        "if name_attrib is None:\n"
        "    raise hou.NodeError('RBD Material Fracture no produjo name')\n"
        "pieces = {}\n"
        "for prim in geo.prims():\n"
        "    pieces.setdefault(str(prim.attribValue(name_attrib)), set()).update(prim.points())\n"
        f"rng = random.Random({seed})\n"
        "for index, name in enumerate(sorted(pieces)):\n"
        "    if index == 0: continue\n"
        "    dx = rng.uniform(-0.45, 0.45)\n"
        "    dy = rng.uniform(-0.45, 0.45)\n"
        "    dz = rng.uniform(0.0, 0.35)\n"
        "    for point in pieces[name]: point.setPosition(point.position() + hou.Vector3(dx, dy, dz))\n"
    )
    set_parm(node, "python", script)
    return node


def build_temple(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    column = tube(geo, (3.4, 3.1), 19.0, (-5.0, 1.0, 10.0), cols=20, label="COLUMN")
    slab = box(geo, (18.0, 5.0, 3.2), (1.5, 0.0, 14.0), (0, 12 + variant * 3, -18), "SLAB")
    wall = box(geo, (13.0, 3.5, 10.0), (4.0, 4.0, 5.5), (0, -8, 6), "WALL")
    fracture_source = merge(geo, [column, slab, wall], "TEMPLE_MODULES")
    fracture = geo.createNode("rbdmaterialfracture::4.0", unique("RBD_CONCRETE"))
    fracture.setInput(0, fracture_source)
    set_parm(fracture, "materialtype", 0)
    set_parm(fracture, "randomseed", float(seed))
    set_parm(fracture, "concrete_scatterpts1", 7 + variant * 2)
    set_parm(fracture, "concrete_enablefracture2", 0)
    set_parm(fracture, "concrete_enablechipping", 1)
    set_parm(fracture, "concrete_chippingratio", 0.18)
    shifted = offset_fracture_pieces(geo, fracture, seed, "OFFSET_CONCRETE_BITS")
    rubble = [
        platonic(
            geo,
            0 if i % 2 else 1,
            rng.uniform(1.5, 2.6),
            (rng.uniform(-10, 10), rng.uniform(-8, 8), rng.uniform(1.0, 2.8)),
            (rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)),
            "RUBBLE",
        )
        for i in range(5)
    ]
    return merge(geo, [shifted, *rubble], "TEMPLE_RUIN")


def build_lsystem(
    geo: hou.Node,
    seed: int,
    variant: int,
    mode: str,
) -> hou.Node:
    node = geo.createNode("lsystem", unique(f"LSYS_{mode.upper()}"))
    set_parm(node, "type", 1)
    set_parm(node, "randseed", seed)
    set_parm(node, "generations", 3 if mode == "plants" else 4)
    set_parm(node, "premise", "F")
    set_parm(node, "numrules", 1)
    set_parm(node, "userule1", 1)
    rules = {
        "roots": "F=F[+F][-F]F",
        "plants": "F=F[+F]F[-F][&F]",
        "coral": "F=F[+F][-F][&F][^F]",
    }
    set_parm(node, "rule1", rules[mode])
    set_parm(node, "angleinit", 22.0 + variant * 4.0)
    set_parm(node, "stepinit", 2.0 if mode == "coral" else 2.4)
    set_parm(node, "thickinit", 0.65 if mode == "roots" else 0.55)
    set_parm(node, "thickscale", 0.78)
    set_parm(node, "pointwidth", 1)
    set_parm(node, "contAngl", 8.0 + variant * 2.0)
    set_parm(node, "randscale", 0.12)
    transform = geo.createNode("xform", unique(f"{mode.upper()}_ORIENT"))
    transform.setInput(0, node)
    if mode == "roots":
        set_tuple(transform, "r", (82.0, 0.0, seed % 360))
        set_tuple(transform, "s", (0.7, 0.25, 0.7))
        set_tuple(transform, "t", (0.0, 0.0, 1.2))
    elif mode == "plants":
        set_tuple(transform, "r", (90.0, 0.0, seed % 360))
        set_tuple(transform, "s", (0.7, 0.35, 0.7))
        set_tuple(transform, "t", (0.0, 0.0, 1.0))
    else:
        set_tuple(transform, "r", (0.0, 0.0, seed % 360))
        set_tuple(transform, "t", (0.0, 0.0, 1.0))
    return transform


def build_roots(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    return build_lsystem(geo, seed, variant, "roots")


def build_plants(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    return build_lsystem(geo, seed, variant, "plants")


def build_coral(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    return build_lsystem(geo, seed, variant, "coral")


def build_fungi(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    stem = tube(geo, (0.8, 1.0), 4.8, (0, 0, 2.4), cols=12, label="MUSHROOM_STEM")
    cap = sphere(geo, (2.4, 2.4, 0.9), (0, 0, 5.0), "MUSHROOM_CAP")
    master = merge(geo, [stem, cap], "MUSHROOM_MASTER")
    locations: list[tuple[float, float, float, float, float]] = []
    for index in range(6 + variant):
        angle = 2 * math.pi * index / (6 + variant) + rng.uniform(-0.3, 0.3)
        distance = 3.5 + rng.uniform(0.0, 7.0)
        locations.append(
            (
                distance * math.cos(angle),
                distance * math.sin(angle),
                1.0,
                rng.uniform(0.65, 1.25),
                rng.uniform(0, 360),
            )
        )
    targets = points_node(geo, locations, "FUNGI_POINTS")
    copy = geo.createNode("copytopoints", unique("COPY_FUNGI"))
    copy.setInput(0, master)
    copy.setInput(1, targets)
    return copy


def build_cactus(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    nodes = [
        tube(geo, (2.5, 2.2), 15.0 + variant, (0, 0, 8.0), cols=18, label="CACTUS_TRUNK"),
        sphere(geo, (2.5, 2.2, 2.4), (0, 0, 15.5 + variant), "CACTUS_TOP"),
    ]
    for side in (-1, 1):
        x = side * (3.0 + rng.uniform(0.0, 1.2))
        z = 6.0 + rng.uniform(-1.0, 2.0)
        nodes.append(wire_between(geo, (0, 0, z), (x, 0, z), 1.25, "CACTUS_ARM"))
        nodes.append(wire_between(geo, (x, 0, z), (x, 0, z + 5.0 + variant), 1.25, "CACTUS_ARM"))
        nodes.append(sphere(geo, (1.25, 1.25, 1.3), (x, 0, z + 5.0 + variant), "CACTUS_TIP"))
    return merge(geo, nodes, "CACTUS_SWEEPS")


def build_bones(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    nodes: list[hou.Node] = []
    for index in range(3 + variant):
        y = -7.0 + index * 4.5
        angle = rng.uniform(-28, 28)
        length = rng.uniform(11.0, 15.0)
        shaft = tube(
            geo,
            (0.75, 1.05),
            length,
            (0, y, 2.0),
            (0, 90, angle),
            cols=12,
            label="BONE_SHAFT",
        )
        half = length * 0.46
        dx, dy = half * math.cos(math.radians(angle)), half * math.sin(math.radians(angle))
        nodes.extend(
            [
                shaft,
                sphere(geo, (1.6, 1.25, 1.25), (dx, y + dy, 2.0), "EPIPHYSIS"),
                sphere(geo, (1.6, 1.25, 1.25), (-dx, y - dy, 2.0), "EPIPHYSIS"),
            ]
        )
    compact = geo.createNode("xform", unique("BONE_COMPACT_DEPTH"))
    compact.setInput(0, merge(geo, nodes, "BONE_COMPOSITION"))
    set_tuple(compact, "s", (1.0, 0.80, 1.0))
    return compact


def build_crystals(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    master = tube(geo, (1.7, 0.45), 8.0, (0, 0, 4.0), cols=6, label="CRYSTAL_MASTER")
    locations = []
    for index in range(7 + variant):
        angle = 2.0 * math.pi * index / (7 + variant) + rng.uniform(-0.2, 0.2)
        distance = rng.uniform(2.0, 9.0)
        locations.append(
            (
                distance * math.cos(angle),
                distance * math.sin(angle),
                1.0,
                rng.uniform(0.65, 1.35),
                rng.uniform(0, 360),
            )
        )
    targets = points_node(geo, locations, "CRYSTAL_POINTS")
    copy = geo.createNode("copytopoints", unique("COPY_CRYSTALS"))
    copy.setInput(0, master)
    copy.setInput(1, targets)
    return copy


def build_industrial(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    panel = box(geo, (20.0, 12.0, 3.0), (0, 0, 3.0), (0, variant * 4, seed % 14 - 7), "METAL_PANEL")
    to_meters = geo.createNode("xform", unique("METAL_TO_METERS"))
    to_meters.setInput(0, panel)
    set_tuple(to_meters, "s", (0.001, 0.001, 0.001))
    fracture = geo.createNode("rbdmaterialfracture::4.0", unique("RBD_METAL"))
    fracture.setInput(0, to_meters)
    set_parm(fracture, "materialtype", 4)
    set_parm(fracture, "randomseed", float(seed))
    set_parm(fracture, "metal_scatterpts", 5 + variant * 2)
    set_parm(fracture, "metal_enablesecondaryfracture", 0)
    # RBD Material Fracture trabaja en metros. El panel entra convertido a
    # metros, se fractura con celdas de 3 mm y vuelve después a milímetros.
    set_parm(fracture, "metal_targetsize", 0.003)
    set_parm(fracture, "metal_brickersize", 0.003)
    set_parm(fracture, "metal_edgedetail", 0)
    set_parm(fracture, "metal_thickness", 0.0008)
    set_parm(fracture, "constraintsenable", 0)
    to_millimeters = geo.createNode("xform", unique("METAL_TO_MILLIMETERS"))
    to_millimeters.setInput(0, fracture)
    set_tuple(to_millimeters, "s", (1000.0, 1000.0, 1000.0))
    shifted = offset_fracture_pieces(
        geo, to_millimeters, seed, "OFFSET_METAL_BITS"
    )
    modules = [shifted]
    for x in (-8.0, 0.0, 8.0):
        modules.append(tube(geo, (1.5, 1.5), 7.0 + variant, (x, 5.0, 4.0), cols=12, label="PIPE"))
    modules.append(torus_part(geo, (-6.0, -3.0, 3.0), variant))
    modules.append(box(geo, (8.0, 5.0, 5.0), (7.0, -4.0, 3.0), (0, 0, 12), "MODULE"))
    return merge(geo, modules, "INDUSTRIAL_ASSEMBLY")


def torus_part(geo: hou.Node, pos: tuple[float, float, float], variant: int) -> hou.Node:
    node = geo.createNode("torus", unique("GEAR_RING"))
    set_parm(node, "type", 1)
    set_parm(node, "orient", 2)
    set_tuple(node, "rad", (3.3 + variant * 0.3, 0.75))
    set_tuple(node, "t", pos)
    set_parm(node, "rows", 10)
    set_parm(node, "cols", 28)
    return node


def build_alien(geo: hou.Node, seed: int, variant: int) -> hou.Node:
    rng = random.Random(seed)
    masses: list[hou.Node] = []
    for index in range(6 + variant):
        angle = 2 * math.pi * index / (6 + variant)
        distance = rng.uniform(1.0, 8.5)
        x, y = distance * math.cos(angle), distance * math.sin(angle)
        radius = rng.uniform(2.5, 4.5)
        masses.append(sphere(geo, (radius, radius * 0.8, radius * 0.65), (x, y, 2.5 + radius * 0.4), "ALIEN_MASS"))
    for index in range(4 + variant):
        angle = 2 * math.pi * index / (4 + variant) + 0.3
        end = (12 * math.cos(angle), 10 * math.sin(angle), 1.6 + index % 2)
        masses.append(wire_between(geo, (0, 0, 3.0), end, 0.8 + 0.1 * variant, "TENTACLE"))
    normal = geo.createNode("normal", unique("ALIEN_NORMAL"))
    normal.setInput(0, merge(geo, masses, "ALIEN_GROWTH"))
    mountain = geo.createNode("mountain", unique("ALIEN_FOLDS"))
    mountain.setInput(0, normal)
    set_parm(mountain, "height", 0.35)
    set_parm(mountain, "elementsize", 1.8)
    set_parm(mountain, "oct", 3)
    set_tuple(mountain, "offset", (seed * 0.05, seed * 0.09, seed * 0.13))
    return mountain


BUILDERS = {
    "rock": build_rock,
    "temple": build_temple,
    "terrain": build_terrain,
    "roots": build_roots,
    "fungi": build_fungi,
    "plants": build_plants,
    "cactus": build_cactus,
    "coral": build_coral,
    "bones": build_bones,
    "crystals": build_crystals,
    "industrial": build_industrial,
    "alien": build_alien,
}


def final_printable(geo: hou.Node, source: hou.Node, voxel: float, category: str) -> hou.Node:
    base = box(geo, (30.0, 26.0, 1.5), (0.0, 0.0, 0.75), label="PRINT_BASE")
    combined = merge(geo, [base, source], "SOURCE_PLUS_BASE")
    sdf = geo.createNode("vdbfrompolygons", unique("FUSE_SDF"))
    sdf.setInput(0, combined)
    set_parm(sdf, "voxelsize", voxel)
    set_parm(sdf, "fillinterior", 1)
    set_parm(sdf, "unsigneddist", 0)
    set_parm(sdf, "preserveholes", 0)
    set_parm(sdf, "exteriorbandvoxels", 4)
    set_parm(sdf, "interiorbandvoxels", 4)
    close = geo.createNode("vdbreshapesdf", unique("CLOSE_SDF"))
    close.setInput(0, sdf)
    set_parm(close, "mask", 0)
    set_parm(close, "operation", "close")
    set_parm(close, "radius", 1)
    set_parm(close, "iterations", 1)
    polygons = geo.createNode("convertvdb", unique("PRINTABLE_POLYGONS"))
    polygons.setInput(0, close)
    set_parm(polygons, "conversion", "poly")
    set_parm(polygons, "isovalue", 0.0)
    set_parm(polygons, "adaptivity", 0.015)
    set_parm(polygons, "computenormals", 1)
    connectivity = geo.createNode("connectivity", unique("COMPONENTS"))
    connectivity.setInput(0, polygons)
    set_parm(connectivity, "connecttype", "prim")
    set_parm(connectivity, "attribname", "class")
    keep = geo.createNode("python", unique("KEEP_LARGEST"))
    keep.setInput(0, connectivity)
    set_parm(
        keep,
        "python",
        "from collections import Counter\n"
        "geo = hou.pwd().geometry()\n"
        "counts = Counter(p.intAttribValue('class') for p in geo.prims())\n"
        "if not counts: raise hou.NodeError('sin polígonos tras VDB')\n"
        "winner = max(counts, key=lambda key: (counts[key], -key))\n"
        "geo.deletePrims([p for p in geo.prims() if p.intAttribValue('class') != winner], True)\n",
    )
    keep.cook(force=True)
    bbox = keep.geometry().boundingBox()
    shift = geo.createNode("xform", unique("FLAT_Z_ZERO"))
    shift.setInput(0, keep)
    set_parm(shift, "tz", -float(bbox.minvec()[2]))
    outward = geo.createNode("reverse", unique("OUTWARD_WINDING"))
    outward.setInput(0, shift)
    set_parm(outward, "vtxsort", 2)
    normal = geo.createNode("normal", unique("FINAL_NORMALS"))
    normal.setInput(0, outward)
    return normal


def export_stl(geo: hou.Node, source: hou.Node, target: Path) -> dict[str, object]:
    source.cook(force=True)
    geometry = source.geometry()
    if geometry is None or not geometry.prims():
        raise RuntimeError(f"{source.path()} no produjo geometría")
    rop = geo.createNode("rop_geometry", unique("EXPORT_STL"))
    rop.setInput(0, source)
    set_parm(rop, "sopoutput", str(target))
    rop.render()
    if not target.is_file() or target.stat().st_size <= 100:
        raise RuntimeError(f"exportación vacía: {target}")
    bbox = geometry.boundingBox()
    size = bbox.sizevec()
    return {
        "bytes": target.stat().st_size,
        "houdini_points": len(geometry.points()),
        "houdini_primitives": len(geometry.prims()),
        "houdini_dimensions_mm": [float(size[i]) for i in range(3)],
    }


def main() -> None:
    args = parse_args()
    if args.voxel <= 0:
        raise ValueError("--voxel debe ser positivo")
    output = (REPO / args.out).resolve() if not Path(args.out).is_absolute() else Path(args.out).resolve()
    build_root = (REPO / "build").resolve()
    if output == build_root or build_root not in output.parents:
        raise ValueError("--out debe estar dentro de build/")
    if output.exists() and not args.keep_output:
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    selected = [row for row in rows() if not args.only or row["category"] == args.only]
    started = time.perf_counter()
    results: list[dict[str, object]] = []
    for index, row in enumerate(selected, start=1):
        item_started = time.perf_counter()
        category = str(row["category"])
        variant = int(row["variant"])
        seed = int(row["seed"])
        print(f"[{index:02d}/{len(selected):02d}] {category} v{variant:02d} seed={seed}", flush=True)
        container = hou.node("/obj").createNode("geo", unique(f"EX_{category}"))
        for child in container.children():
            child.destroy()
        source = BUILDERS[str(row["builder"])](container, seed, variant)
        final = final_printable(container, source, args.voxel, category)
        target = output / str(row["filename"])
        dcc_metrics = export_stl(container, final, target)
        container.layoutChildren()
        result = {
            **row,
            "stl": str(target.relative_to(REPO)).replace("\\", "/"),
            "voxel_mm": args.voxel,
            "elapsed_seconds": round(time.perf_counter() - item_started, 3),
            **dcc_metrics,
        }
        results.append(result)
        print(f"  -> {target.name}: {dcc_metrics['houdini_primitives']} prims", flush=True)
        container.destroy()

    hip = output / "technology_examples.hiplc"
    hou.hipFile.save(str(hip))
    report = {
        "schema": "cartographia.technology-examples/1",
        "houdini_version": hou.applicationVersionString(),
        "voxel_mm": args.voxel,
        "example_count": len(results),
        "category_count": len({str(item["category"]) for item in results}),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "examples": results,
    }
    report_path = output / "houdini_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("houdini_version", "example_count", "category_count", "elapsed_seconds")}, indent=2))
    print(f"REPORT {report_path}")


if __name__ == "__main__":
    main()
