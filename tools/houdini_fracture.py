# Fabrica de bits: fractura Voronoi en Houdini (hython) -> cada trozo un STL suelto.
# PoC de la Fase 2 "fabrica de escombros". Cada pieza sale como malla individual,
# como un pack de bits (p. ej. "Temple Rubble x25 STL").
#
# Ejecutar:
#   "<Houdini>/bin/hython.exe" tools/houdini_fracture.py -- --out build/fracture_demo --pieces 18 --seed 7
#   ... --source assets/masters/_source/temple.obj   (si tienes un modelo real)
from __future__ import annotations
import sys, os, argparse, json
from pathlib import Path
import hou

REPO = Path(__file__).resolve().parent.parent


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="", help="malla a fracturar; vacio = bloque de prueba")
    p.add_argument("--out", default="build/fracture_demo")
    p.add_argument("--pieces", type=int, default=18)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--detail", action="store_true",
                   help="pase de erosion por bit: remesh + ruido + bevel de aristas")
    p.add_argument("--erosion", type=float, default=0.06, help="amplitud de ruido (unidades)")
    return p.parse_args(argv)


def _set_first(node, names, value):
    """Fija el primer parametro que exista de una lista (defensivo entre versiones)."""
    for n in names:
        if node.parm(n):
            node.parm(n).set(value)
            return True
    return False


def build_detail(geo, upstream, i, seed, erosion):
    """remesh (resolucion) -> mountain (erosion) -> polybevel (astillado)."""
    rem = geo.createNode("remesh", f"remesh_{i}")
    rem.setInput(0, upstream)
    _set_first(rem, ["targetsize", "edgelength", "sizing"], 0.12)
    _set_first(rem, ["iterations"], 2)
    mnt = geo.createNode("mountain", f"erode_{i}")
    mnt.setInput(0, rem)
    _set_first(mnt, ["height"], erosion)
    _set_first(mnt, ["elementsize", "size"], 0.5)
    _set_first(mnt, ["seed", "offset", "offsetx"], float(seed + i))
    bev = geo.createNode("polybevel", f"chip_{i}")
    bev.setInput(0, mnt)
    _set_first(bev, ["offset"], 0.02)
    _set_first(bev, ["segments"], 2)
    return bev


def build_source(geo, source: str):
    if source:
        n = geo.createNode("file", "SRC")
        n.parm("file").set(str((REPO / source).resolve()))
        return n
    # Bloque de prueba tipo sillar/muro (ancho x fondo x alto)
    box = geo.createNode("box", "SRC")
    box.parmTuple("size").set((6.0, 2.0, 3.0))
    return box


def main():
    a = parse()
    out = (REPO / a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    obj = hou.node("/obj")
    old = obj.node("FRACTURE")
    if old:
        old.destroy()
    geo = obj.createNode("geo", "FRACTURE")

    src = build_source(geo, a.source)
    # normales y triangulacion consistente
    normal = geo.createNode("normal", "NORMALS"); normal.setInput(0, src)

    # puntos de celda (centros Voronoi) por scatter, con semilla
    scatter = geo.createNode("scatter", "CELLS"); scatter.setInput(0, normal)
    for pname, val in (("npts", a.pieces), ("seed", a.seed)):
        if scatter.parm(pname):
            scatter.parm(pname).set(val)
    # forzar recuento total si existe el toggle
    if scatter.parm("forcetotal"):
        scatter.parm("forcetotal").set(1)
        if scatter.parm("npoints"):
            scatter.parm("npoints").set(a.pieces)

    vf = geo.createNode("voronoifracture", "FRACTURE_SOP")
    vf.setInput(0, normal)
    vf.setInput(1, scatter)

    # assemble: garantiza atributo 'name' por trozo conexo (piece0, piece1, ...)
    asm = geo.createNode("assemble", "ASSEMBLE"); asm.setInput(0, vf)
    for pname in ("createname", "createnamesfromconnectivity", "docreatename"):
        if asm.parm(pname):
            asm.parm(pname).set(1)
    asm.setDisplayFlag(True)
    asm.setRenderFlag(True)

    geom = asm.geometry()
    if geom.findPrimAttrib("name"):
        names = sorted({p.attribValue("name") for p in geom.prims()})
    else:
        names = []

    results = []
    for i, name in enumerate(names):
        blast = geo.createNode("blast", f"iso_{i}")
        blast.setInput(0, asm)
        blast.parm("group").set(f"@name={name}")
        blast.parm("grouptype").set(4)  # primitives
        blast.parm("negate").set(1)      # borra lo NO seleccionado -> deja solo la pieza
        tail = build_detail(geo, blast, i, a.seed, a.erosion) if a.detail else blast
        rop = geo.createNode("rop_geometry", f"exp_{i}")
        rop.setInput(0, tail)
        target = out / f"bit_{i:02d}.stl"
        rop.parm("sopoutput").set(str(target))
        try:
            rop.render()
            size = target.stat().st_size if target.exists() else 0
            results.append({"bit": i, "name": name, "ok": size > 100, "bytes": size})
        except Exception as e:
            results.append({"bit": i, "name": name, "ok": False, "error": str(e)})
        blast.destroy(); rop.destroy()

    ok = sum(1 for r in results if r.get("ok"))
    (out / "fracture_report.json").write_text(
        json.dumps({"source": a.source or "bloque_prueba", "seed": a.seed,
                    "requested": a.pieces, "exported_ok": ok, "results": results},
                   indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CARTOGRAPHIA_FRACTURE bits_ok={ok}/{len(names)} (pedidos {a.pieces})")


if __name__ == "__main__":
    main()
