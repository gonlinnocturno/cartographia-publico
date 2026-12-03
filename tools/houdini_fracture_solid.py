# Benchmark (Opus): sopa de superficies -> SOLIDO cerrado (VDB) -> fractura -> detalle
# -> cada bit un STL. Para modelos reales tipo templo (no watertight, multi-parte).
#   "<Houdini>/bin/hython.exe" tools/houdini_fracture_solid.py -- \
#       --source assets/masters/_source/objTemple.obj --out build/fracture_opus \
#       --pieces 25 --seed 7 --voxel 0.03 --detail
from __future__ import annotations
import sys, os, argparse, json
from pathlib import Path
import hou

REPO = Path(__file__).resolve().parent.parent


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True)
    p.add_argument("--out", default="build/fracture_opus")
    p.add_argument("--pieces", type=int, default=25)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--voxel", type=float, default=0.03, help="voxel del VDB de solidificado")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--erosion", type=float, default=0.05)
    return p.parse_args(argv)


def _set_first(node, names, value):
    for n in names:
        if node.parm(n):
            node.parm(n).set(value); return True
    return False


def build_detail(geo, upstream, i, seed, erosion):
    rem = geo.createNode("remesh", f"remesh_{i}"); rem.setInput(0, upstream)
    _set_first(rem, ["targetsize", "edgelength", "sizing"], max(erosion * 1.5, 0.03))
    _set_first(rem, ["iterations"], 2)
    mnt = geo.createNode("mountain", f"erode_{i}"); mnt.setInput(0, rem)
    _set_first(mnt, ["height"], erosion)
    _set_first(mnt, ["elementsize", "size"], 0.5)
    _set_first(mnt, ["seed", "offset", "offsetx"], float(seed + i))
    bev = geo.createNode("polybevel", f"chip_{i}"); bev.setInput(0, mnt)
    _set_first(bev, ["offset"], erosion * 0.3)
    _set_first(bev, ["segments"], 2)
    return bev


def main():
    a = parse()
    out = (REPO / a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    obj = hou.node("/obj")
    if obj.node("FRAC_SOLID"):
        obj.node("FRAC_SOLID").destroy()
    geo = obj.createNode("geo", "FRAC_SOLID")

    src = geo.createNode("file", "SRC")
    src.parm("file").set(str((REPO / a.source).resolve()))

    # --- SOLIDIFICAR: polys -> VDB SDF -> polys cerrados ---
    vdb = geo.createNode("vdbfrompolygons", "SOLIDIFY")
    vdb.setInput(0, src)
    _set_first(vdb, ["voxelsize"], a.voxel)
    # queremos SDF (distancia) para tener interior solido
    _set_first(vdb, ["builddistance"], 1)
    _set_first(vdb, ["distancename"], "surface")
    _set_first(vdb, ["fillinterior"], 1)
    conv = geo.createNode("convertvdb", "TO_POLY"); conv.setInput(0, vdb)
    _set_first(conv, ["conversion"], 0)      # 0 = Polygons
    _set_first(conv, ["adaptivity"], 0.1)
    normal = geo.createNode("normal", "NORMALS"); normal.setInput(0, conv)

    # --- puntos de celda y fractura ---
    scatter = geo.createNode("scatter", "CELLS"); scatter.setInput(0, normal)
    _set_first(scatter, ["npts"], a.pieces)
    _set_first(scatter, ["seed"], a.seed)
    if scatter.parm("forcetotal"):
        scatter.parm("forcetotal").set(1)
        _set_first(scatter, ["npoints"], a.pieces)

    vf = geo.createNode("voronoifracture", "FRAC"); vf.setInput(0, normal); vf.setInput(1, scatter)
    asm = geo.createNode("assemble", "ASM"); asm.setInput(0, vf)
    for pn in ("createname", "createnamesfromconnectivity", "docreatename"):
        if asm.parm(pn):
            asm.parm(pn).set(1)
    asm.setDisplayFlag(True); asm.setRenderFlag(True)

    geom = asm.geometry()
    names = sorted({p.attribValue("name") for p in geom.prims()}) if geom.findPrimAttrib("name") else []

    results = []
    for i, name in enumerate(names):
        blast = geo.createNode("blast", f"iso_{i}"); blast.setInput(0, asm)
        blast.parm("group").set(f"@name={name}")
        blast.parm("grouptype").set(4); blast.parm("negate").set(1)
        tail = build_detail(geo, blast, i, a.seed, a.erosion) if a.detail else blast
        rop = geo.createNode("rop_geometry", f"exp_{i}"); rop.setInput(0, tail)
        target = out / f"bit_{i:02d}.stl"; rop.parm("sopoutput").set(str(target))
        try:
            rop.render()
            sz = target.stat().st_size if target.exists() else 0
            results.append({"bit": i, "ok": sz > 100, "bytes": sz})
        except Exception as e:
            results.append({"bit": i, "ok": False, "error": str(e)})

    ok = sum(1 for r in results if r.get("ok"))
    (out / "fracture_report.json").write_text(json.dumps(
        {"source": a.source, "voxel": a.voxel, "seed": a.seed, "pieces": a.pieces,
         "exported_ok": ok, "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CARTOGRAPHIA_FRACTURE_SOLID bits_ok={ok}/{len(names)} (pedidos {a.pieces})")


if __name__ == "__main__":
    main()
