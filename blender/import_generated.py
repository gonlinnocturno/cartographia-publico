# Ejecutar con Blender:
# blender --background --python blender/import_generated.py -- --input build/.../piece.stl --output piece.blend
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import bpy


def args_after_double_dash():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser(); p.add_argument("--input",required=True); p.add_argument("--output",required=True); p.add_argument("--export-stl"); p.add_argument("--smooth",action="store_true")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)


def import_mesh(path: Path):
    ext=path.suffix.lower()
    if ext==".stl":
        if hasattr(bpy.ops.wm,"stl_import"): bpy.ops.wm.stl_import(filepath=str(path))
        else: bpy.ops.import_mesh.stl(filepath=str(path))
    elif ext==".obj":
        if hasattr(bpy.ops.wm,"obj_import"): bpy.ops.wm.obj_import(filepath=str(path))
        else: bpy.ops.import_scene.obj(filepath=str(path))
    elif ext in {".glb",".gltf"}: bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext==".ply":
        if hasattr(bpy.ops.wm,"ply_import"): bpy.ops.wm.ply_import(filepath=str(path))
        else: bpy.ops.import_mesh.ply(filepath=str(path))
    else: raise ValueError(f"Formato no soportado: {ext}")


def main():
    a=args_after_double_dash(); source=Path(a.input).resolve(); output=Path(a.output).resolve(); output.parent.mkdir(parents=True,exist_ok=True)
    clear_scene(); import_mesh(source)
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    if not meshes: raise RuntimeError("No se importó ninguna malla")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    if len(meshes)>1: bpy.ops.object.join()
    obj=bpy.context.view_layer.objects.active; obj.name=source.stem
    if a.smooth:
        for poly in obj.data.polygons: poly.use_smooth=True
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"; scene.unit_settings.length_unit="MILLIMETERS"; scene.unit_settings.scale_length=.001
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    if a.export_stl:
        stl=Path(a.export_stl).resolve(); stl.parent.mkdir(parents=True,exist_ok=True)
        if hasattr(bpy.ops.wm,"stl_export"): bpy.ops.wm.stl_export(filepath=str(stl), export_selected_objects=True)
        else: bpy.ops.export_mesh.stl(filepath=str(stl), use_selection=True)
    report={"input":str(source),"blend":str(output),"object":obj.name,"dimensions_units":list(obj.dimensions),"vertices":len(obj.data.vertices),"faces":len(obj.data.polygons)}
    output.with_suffix(".blender_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__": main()
