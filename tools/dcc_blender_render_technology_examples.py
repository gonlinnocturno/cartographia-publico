"""Renderiza los 24 ejemplos tecnológicos en una sola sesión de Blender.

Ejemplo:
    blender --background --python tools/dcc_blender_render_technology_examples.py -- \
        --input build/technology_examples --out build/technology_examples/png
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from technology_examples_manifest import rows


COLORS = {
    "rock_formation": (0.33, 0.29, 0.24, 1.0),
    "temple_ruins": (0.52, 0.47, 0.38, 1.0),
    "terrain": (0.29, 0.40, 0.24, 1.0),
    "roots": (0.30, 0.20, 0.12, 1.0),
    "fungi": (0.55, 0.24, 0.25, 1.0),
    "plants": (0.18, 0.44, 0.20, 1.0),
    "cactus": (0.19, 0.48, 0.33, 1.0),
    "coral": (0.72, 0.31, 0.25, 1.0),
    "bones": (0.72, 0.67, 0.53, 1.0),
    "crystals": (0.27, 0.48, 0.70, 1.0),
    "industrial": (0.32, 0.36, 0.40, 1.0),
    "alien_organic": (0.43, 0.25, 0.57, 1.0),
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="build/technology_examples")
    parser.add_argument("--out", default="build/technology_examples/png")
    parser.add_argument("--res", type=int, default=720)
    return parser.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        for block in list(collection):
            collection.remove(block)


def setup_render(resolution: int) -> tuple[bpy.types.Object, bpy.types.Object]:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = resolution
    scene.render.resolution_y = int(resolution * 0.80)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "paint.sl"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 1.7
    scene.display.shading.cavity_valley_factor = 1.5
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_specular_highlight = True
    scene.display.shading.background_type = "VIEWPORT"
    scene.display.shading.background_color = (0.025, 0.03, 0.04)

    camera_data = bpy.data.cameras.new("TechnologyCamera")
    camera = bpy.data.objects.new("TechnologyCamera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens = 52

    target = bpy.data.objects.new("TechnologyTarget", None)
    bpy.context.collection.objects.link(target)
    constraint = camera.constraints.new("TRACK_TO")
    constraint.target = target
    constraint.track_axis = "TRACK_NEGATIVE_Z"
    constraint.up_axis = "UP_Y"
    return camera, target


def import_stl(path: Path) -> bpy.types.Object:
    before = set(bpy.context.scene.objects)
    bpy.ops.wm.stl_import(filepath=str(path))
    created = [obj for obj in bpy.context.scene.objects if obj not in before and obj.type == "MESH"]
    if len(created) != 1:
        raise RuntimeError(f"{path.name}: se esperó una malla, llegaron {len(created)}")
    return created[0]


def render_one(
    path: Path,
    output: Path,
    category: str,
    camera: bpy.types.Object,
    target: bpy.types.Object,
) -> None:
    obj = import_stl(path)
    material = bpy.data.materials.new(f"MAT_{category}")
    material.diffuse_color = COLORS[category]
    obj.data.materials.append(material)

    bounds = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    minimum = Vector(tuple(min(point[axis] for point in bounds) for axis in range(3)))
    maximum = Vector(tuple(max(point[axis] for point in bounds) for axis in range(3)))
    center = (minimum + maximum) * 0.5
    size = max(maximum - minimum)
    target.location = center + Vector((0.0, 0.0, size * 0.04))
    azimuth = math.radians(38)
    elevation = math.radians(28)
    distance = size * 2.25
    camera.location = center + Vector(
        (
            distance * math.cos(azimuth) * math.cos(elevation),
            -distance * math.sin(azimuth) * math.cos(elevation),
            distance * math.sin(elevation),
        )
    )
    bpy.context.view_layer.update()
    bpy.context.scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)
    if not output.is_file() or output.stat().st_size <= 1000:
        raise RuntimeError(f"render vacío: {output}")
    print(f"CARTOGRAPHIA_PNG {output.name} {output.stat().st_size}", flush=True)

    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    bpy.data.materials.remove(material)


def main() -> None:
    args = parse_args()
    input_dir = Path(args.input).resolve()
    output_dir = Path(args.out).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    clear_scene()
    camera, target = setup_render(args.res)
    for index, row in enumerate(rows(), start=1):
        source = input_dir / str(row["filename"])
        output = output_dir / f"{source.stem}.png"
        print(f"[{index:02d}/24] {source.name}", flush=True)
        render_one(source, output, str(row["category"]), camera, target)
    print(f"RENDERED 24 PNG -> {output_dir}", flush=True)


if __name__ == "__main__":
    main()
