# Render headless de una pieza en Blender (Workbench, con cavity para resaltar
# el detalle geometrico). Sirve para "antes/despues" al meter maestras.
#   blender --background --python tools/dcc_blender_render.py -- \
#       --input build/all_035/temple_ruins/CH_TempleRuins_8471.stl \
#       --out build/renders/temple_ruins --views 3
from __future__ import annotations
import argparse, sys, math
from pathlib import Path
import bpy
from mathutils import Vector


def args_after_dd():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--views", type=int, default=3)
    p.add_argument("--res", type=int, default=1200)
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        for b in list(block):
            block.remove(b)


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
    return [o for o in bpy.context.scene.objects if o.type == "MESH"][0]


def setup_render(res: int):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = res
    scene.render.resolution_y = int(res * 0.8)
    scene.render.film_transparent = False
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.cavity_ridge_factor = 1.5
    sh.cavity_valley_factor = 1.5
    sh.color_type = "SINGLE"
    sh.single_color = (0.7, 0.7, 0.72)
    if bpy.data.worlds:
        bpy.data.worlds[0].color = (0.05, 0.05, 0.06)


def frame_and_render(obj, out: Path, views: int, res: int):
    out.mkdir(parents=True, exist_ok=True)
    # centro y tamano
    bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    center = sum(bb, Vector()) / 8.0
    size = max((max(v[i] for v in bb) - min(v[i] for v in bb)) for i in range(3))
    radius = size * 2.4

    target = bpy.data.objects.new("target", None)
    target.location = center
    bpy.context.collection.objects.link(target)

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    elev = math.radians(28)
    for i in range(views):
        ang = math.radians(35 + i * (360.0 / max(views, 1)))
        cam.location = center + Vector((
            radius * math.cos(ang) * math.cos(elev),
            radius * math.sin(ang) * math.cos(elev),
            radius * math.sin(elev),
        ))
        bpy.context.view_layer.update()
        path = out / f"{Path(bpy.context.scene.render.filepath or 'view').name}view_{i+1}.png"
        bpy.context.scene.render.filepath = str(out / f"view_{i+1}.png")
        bpy.ops.render.render(write_still=True)
        print(f"CARTOGRAPHIA_RENDER {out / f'view_{i+1}.png'}")


def main():
    a = args_after_dd()
    clear_scene()
    obj = import_mesh(Path(a.input).resolve())
    setup_render(a.res)
    frame_and_render(obj, Path(a.out).resolve(), a.views, a.res)


if __name__ == "__main__":
    main()
