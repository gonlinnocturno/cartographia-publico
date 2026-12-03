# Smoke test real de assets en Blender (headless) para TODAS las categorias.
# Ejecutar:
#   blender --background --python tools/dcc_blender_smoketest.py -- --samples samples/generated --out build/dcc_smoketest
#
# Para cada categoria toma el primer mesh disponible (prioridad stl > obj > glb),
# lo importa en una escena limpia y registra dimensiones, vertices, caras y si es
# manifold cerrado. Escribe un informe consolidado JSON. No modifica el repo.
from __future__ import annotations
import argparse, json, sys, os
from pathlib import Path
import bpy


def argv_after_dd():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--samples", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def import_mesh(path: Path):
    ext = path.suffix.lower()
    if ext == ".stl":
        bpy.ops.wm.stl_import(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        raise ValueError(f"formato no soportado: {ext}")


def active_mesh_stats():
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objs:
        return None
    o = objs[0]
    me = o.data
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    dims = [round(float(x), 3) for x in o.dimensions]
    return {
        "object": o.name,
        "vertices": len(me.vertices),
        "faces": len(me.polygons),
        "dimensions_units": dims,
        "non_manifold_edges": non_manifold,
        "closed_manifold": non_manifold == 0,
    }


def pick_mesh(cat_dir: Path):
    for ext in (".stl", ".obj", ".glb"):
        found = sorted(cat_dir.glob(f"*{ext}"))
        if found:
            return found[0]
    return None


def main():
    args = argv_after_dd()
    samples = Path(args.samples).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    results = []
    cats = sorted([d for d in samples.iterdir() if d.is_dir()])
    for cat in cats:
        mesh = pick_mesh(cat)
        entry = {"category": cat.name}
        if mesh is None:
            entry.update({"ok": False, "error": "sin mesh importable"})
            results.append(entry)
            continue
        try:
            clear_scene()
            import_mesh(mesh)
            stats = active_mesh_stats()
            if stats is None:
                entry.update({"ok": False, "error": "no se creo objeto mesh", "source": mesh.name})
            else:
                entry.update({"ok": True, "source": mesh.name, **stats})
        except Exception as e:
            entry.update({"ok": False, "error": str(e), "source": mesh.name})
        results.append(entry)

    ok = sum(1 for r in results if r.get("ok"))
    report = {"tool": "blender", "blender": bpy.app.version_string,
              "total": len(results), "ok": ok, "results": results}
    (out / "blender_smoketest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CARTOGRAPHIA_SMOKETEST ok={ok}/{len(results)}")
    for r in results:
        flag = "OK " if r.get("ok") else "FAIL"
        extra = r.get("dimensions_units") if r.get("ok") else r.get("error")
        print(f"  [{flag}] {r['category']:<15} {extra}")


if __name__ == "__main__":
    main()
