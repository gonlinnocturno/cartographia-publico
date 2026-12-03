#!/usr/bin/env python
"""Render de vista previa de mallas SIN depender de Blender/Houdini/Unreal.

Rasterizador propio (numpy + Pillow + scipy) con z-buffer, luz difusa y
**sombreado de cavidad** en espacio de pantalla, que es lo que hace legible el
detalle geométrico real de la superficie. Pensado para sesiones sin DCC
disponible (por ejemplo Claude Code en la nube o revisión desde el móvil).

    python tools/preview_render.py samples/generated/rock_formation \
        -o build/previews/rock.png

    python tools/preview_render.py samples/generated --contact-sheet \
        -o build/previews/contact_sheet.png

No sustituye a un render de Blender: no hay oclusión ambiental real, ni
sombras proyectadas, ni materiales. Sirve para juzgar **silueta, composición y
presencia de detalle**, no para valorar acabado final.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Sequence

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

# Vista por defecto: tres cuartos, ligeramente elevada (lee volumen y base).
DEFAULT_AZIM_DEG = 35.0
DEFAULT_ELEV_DEG = 22.0
TURNTABLE_AZIM_DEG = (35.0, 125.0, 215.0, 305.0)

BACKGROUND_RGB = (26, 27, 30)
BASE_RGB = (203, 198, 188)


def camera_basis(azim_deg: float, elev_deg: float) -> np.ndarray:
    """Base ortonormal de cámara: filas = (derecha, arriba, hacia la cámara)."""
    azim = math.radians(float(azim_deg))
    elev = math.radians(float(elev_deg))
    toward = np.array(
        [math.cos(elev) * math.cos(azim), math.cos(elev) * math.sin(azim), math.sin(elev)],
        dtype=float,
    )
    world_up = np.array([0.0, 0.0, 1.0])
    if abs(float(toward @ world_up)) > 0.999:
        world_up = np.array([0.0, 1.0, 0.0])
    right = np.cross(world_up, toward)
    right /= np.linalg.norm(right)
    up = np.cross(toward, right)
    return np.stack([right, up, toward])


def _load_mesh(path: Path) -> trimesh.Trimesh:
    loaded = trimesh.load(path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        meshes = [g.copy() for g in loaded.geometry.values()]
        if not meshes:
            raise ValueError(f"El archivo no contiene mallas: {path}")
        mesh = trimesh.util.concatenate(meshes)
    else:
        mesh = loaded.copy()
    if not len(mesh.faces):
        raise ValueError(f"La malla no tiene caras: {path}")
    return mesh


def _masked_blur(values: np.ndarray, mask: np.ndarray, sigma: float) -> np.ndarray:
    """Desenfoque que ignora el fondo (convolución normalizada)."""
    weight = mask.astype(np.float32)
    numerator = ndimage.gaussian_filter(values * weight, sigma=sigma, mode="nearest")
    denominator = ndimage.gaussian_filter(weight, sigma=sigma, mode="nearest")
    out = np.zeros_like(values)
    valid = denominator > 1e-6
    out[valid] = numerator[valid] / denominator[valid]
    return out


def _rasterize(
    screen_x: np.ndarray,
    screen_y: np.ndarray,
    depth: np.ndarray,
    width: int,
    height: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Z-buffer por triángulo. Devuelve (profundidad, índice de cara o -1)."""
    zbuffer = np.full((height, width), np.inf, dtype=np.float64)
    face_index = np.full((height, width), -1, dtype=np.int64)

    x_min = np.clip(np.floor(screen_x.min(axis=1)), 0, width - 1).astype(np.int64)
    x_max = np.clip(np.ceil(screen_x.max(axis=1)), 0, width - 1).astype(np.int64)
    y_min = np.clip(np.floor(screen_y.min(axis=1)), 0, height - 1).astype(np.int64)
    y_max = np.clip(np.ceil(screen_y.max(axis=1)), 0, height - 1).astype(np.int64)

    x0, x1, x2 = screen_x[:, 0], screen_x[:, 1], screen_x[:, 2]
    y0, y1, y2 = screen_y[:, 0], screen_y[:, 1], screen_y[:, 2]
    area = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)

    for i in range(len(screen_x)):
        if abs(area[i]) < 1e-12:
            continue
        xs = np.arange(x_min[i], x_max[i] + 1)
        ys = np.arange(y_min[i], y_max[i] + 1)
        if not len(xs) or not len(ys):
            continue
        px = xs[None, :] + 0.5
        py = ys[:, None] + 0.5
        w0 = ((y1[i] - y2[i]) * (px - x2[i]) + (x2[i] - x1[i]) * (py - y2[i])) / area[i]
        w1 = ((y2[i] - y0[i]) * (px - x2[i]) + (x0[i] - x2[i]) * (py - y2[i])) / area[i]
        w2 = 1.0 - w0 - w1
        inside = (w0 >= 0.0) & (w1 >= 0.0) & (w2 >= 0.0)
        if not inside.any():
            continue
        z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
        window_z = zbuffer[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]
        window_f = face_index[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]
        closer = inside & (z < window_z)
        window_z[closer] = z[closer]
        window_f[closer] = i
    return zbuffer, face_index


def _project(
    mesh: trimesh.Trimesh, basis: np.ndarray, resolution: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Proyecta la malla a pantalla. Devuelve (x, y, profundidad, caras visibles)."""
    # Culling de caras traseras: en malla cerrada la normal apunta hacia fuera.
    normals = np.asarray(mesh.face_normals, dtype=float)
    visible = (normals @ basis[2]) > 0.0
    if not visible.any():  # malla abierta u orientación inconsistente: dibuja todo
        visible = np.ones(len(mesh.faces), dtype=bool)

    vertices = np.asarray(mesh.vertices, dtype=float) - np.asarray(mesh.bounds).mean(axis=0)
    camera_space = vertices @ basis.T
    corners = camera_space[np.asarray(mesh.faces)[visible]]

    span = max(float(np.ptp(camera_space[:, 0])), float(np.ptp(camera_space[:, 1])))
    span = max(span, 1e-9) * 0.56
    screen_x = (corners[:, :, 0] / span * 0.5 + 0.5) * resolution
    screen_y = (1.0 - (corners[:, :, 1] / span * 0.5 + 0.5)) * resolution
    # La cámara está en +basis[2]: mayor proyección = más cerca. Invertimos para
    # que "menor profundidad" signifique "más cerca" en el z-buffer.
    return screen_x, screen_y, -corners[:, :, 2], visible


def silhouette_mask(
    mesh: trimesh.Trimesh,
    *,
    resolution: int = 256,
    azim_deg: float = DEFAULT_AZIM_DEG,
    elev_deg: float = DEFAULT_ELEV_DEG,
) -> np.ndarray:
    """Máscara booleana de la silueta proyectada (para métricas de forma)."""
    basis = camera_basis(azim_deg, elev_deg)
    screen_x, screen_y, depth, _ = _project(mesh, basis, resolution)
    _, face_index = _rasterize(screen_x, screen_y, depth, resolution, resolution)
    return face_index >= 0


def render_mesh(
    mesh: trimesh.Trimesh,
    *,
    size: int = 512,
    azim_deg: float = DEFAULT_AZIM_DEG,
    elev_deg: float = DEFAULT_ELEV_DEG,
    supersample: int = 2,
    cavity: float = 1.0,
    base_rgb: Sequence[int] = BASE_RGB,
    background_rgb: Sequence[int] = BACKGROUND_RGB,
    face_rgb: np.ndarray | None = None,
) -> Image.Image:
    """Renderiza la malla a una imagen RGB determinista.

    `face_rgb` permite un color por cara en vez del color plano de `base_rgb`.
    Se añadió para el mapa de grosor: sin esto el relieve se ve pero el color que
    lleva la información se pierde, que es justo lo contrario de lo que se quiere.
    El sombreado sigue aplicándose encima, así que la forma se sigue leyendo.
    """
    if size < 16:
        raise ValueError("size debe ser al menos 16")
    if supersample < 1:
        raise ValueError("supersample debe ser al menos 1")

    resolution = size * int(supersample)
    basis = camera_basis(azim_deg, elev_deg)
    normals = np.asarray(mesh.face_normals, dtype=float)
    screen_x, screen_y, depth, visible = _project(mesh, basis, resolution)

    zbuffer, face_index = _rasterize(screen_x, screen_y, depth, resolution, resolution)
    mask = face_index >= 0

    image = np.zeros((resolution, resolution, 3), dtype=np.float64)
    image[...] = np.asarray(background_rgb, dtype=float) / 255.0

    if mask.any():
        visible_normals = normals[visible]
        # Luces fijas respecto a la cámara (x derecha, y arriba, z hacia cámara).
        key = np.array([-0.45, 0.62, 0.85]) @ basis
        fill = np.array([0.70, -0.20, 0.40]) @ basis
        key /= np.linalg.norm(key)
        fill /= np.linalg.norm(fill)
        lambert = (
            0.72 * np.clip(visible_normals @ key, 0.0, 1.0)
            + 0.26 * np.clip(visible_normals @ fill, 0.0, 1.0)
            + 0.20
        )
        shade = np.zeros((resolution, resolution), dtype=np.float64)
        shade[mask] = lambert[face_index[mask]]

        if cavity > 0.0:
            depth_map = np.zeros_like(zbuffer)
            depth_map[mask] = zbuffer[mask]
            scale = float(np.ptp(zbuffer[mask])) or 1.0
            normalized = np.zeros_like(depth_map)
            normalized[mask] = (depth_map[mask] - depth_map[mask].min()) / scale
            # Un píxel más lejano que su entorno es un hueco; más cercano, un canto.
            relief = _masked_blur(normalized, mask, sigma=resolution / 180.0) - normalized
            spread = float(relief[mask].std()) or 1.0
            relief = np.clip(relief / (2.5 * spread), -1.0, 1.0)
            shade[mask] *= 1.0 + float(cavity) * 0.55 * relief[mask]

        shade = np.clip(shade, 0.0, 1.6)
        if face_rgb is None:
            colour = np.asarray(base_rgb, dtype=float) / 255.0
            image[mask] = np.clip(shade[mask, None] * colour[None, :], 0.0, 1.0)
        else:
            # `face_index` indexa las caras *visibles*, así que el color hay que
            # filtrarlo igual antes de indexarlo. Sin ese filtro los colores
            # salen desplazados y el mapa miente en silencio.
            palette = np.asarray(face_rgb, dtype=float)[visible] / 255.0
            image[mask] = np.clip(
                shade[mask, None] * palette[face_index[mask]], 0.0, 1.0
            )

    rendered = Image.fromarray((image * 255.0 + 0.5).astype(np.uint8), mode="RGB")
    if supersample > 1:
        rendered = rendered.resize((size, size), Image.LANCZOS)
    return rendered


def _label_font(pixels: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=pixels)
    except TypeError:  # Pillow antiguo sin tamaño ajustable
        return ImageFont.load_default()


def contact_sheet(
    tiles: Sequence[tuple[str, Image.Image]],
    *,
    columns: int = 4,
    padding: int = 10,
    label_height: int = 26,
    background_rgb: Sequence[int] = BACKGROUND_RGB,
) -> Image.Image:
    """Compone una hoja de contacto etiquetada a partir de (nombre, imagen)."""
    if not tiles:
        raise ValueError("No hay imágenes para la hoja de contacto")
    columns = max(1, int(columns))
    tile_size = max(image.width for _, image in tiles)
    rows = math.ceil(len(tiles) / columns)
    width = columns * tile_size + (columns + 1) * padding
    height = rows * (tile_size + label_height) + (rows + 1) * padding

    sheet = Image.new("RGB", (width, height), tuple(background_rgb))
    draw = ImageDraw.Draw(sheet)
    font = _label_font(max(11, label_height - 12))

    for index, (name, image) in enumerate(tiles):
        row, column = divmod(index, columns)
        x = padding + column * (tile_size + padding)
        y = padding + row * (tile_size + label_height + padding)
        sheet.paste(image, (x, y))
        draw.text((x + 3, y + image.height + 5), name, fill=(214, 214, 214), font=font)
    return sheet


MESH_SUFFIX_PRIORITY = (".stl", ".obj", ".glb", ".ply")


def _unique_meshes(paths: Sequence[Path]) -> list[Path]:
    """Una malla por nombre base: la misma pieza en STL/OBJ/GLB no se repite."""
    best: dict[str, Path] = {}
    for path in paths:
        suffix = path.suffix.lower()
        if suffix not in MESH_SUFFIX_PRIORITY:
            continue
        current = best.get(path.stem)
        if current is None or MESH_SUFFIX_PRIORITY.index(suffix) < MESH_SUFFIX_PRIORITY.index(
            current.suffix.lower()
        ):
            best[path.stem] = path
    return [best[stem] for stem in sorted(best)]


def _mesh_sources(target: Path) -> list[Path]:
    """Un archivo, o una malla por subcarpeta (o de la propia carpeta)."""
    if target.is_file():
        return [target]
    if not target.is_dir():
        raise FileNotFoundError(target)
    direct = _unique_meshes(sorted(target.iterdir()))
    if direct:
        return direct
    found: list[Path] = []
    for sub in sorted(p for p in target.iterdir() if p.is_dir()):
        candidates = _unique_meshes(sorted(sub.iterdir()))
        if candidates:
            found.append(candidates[0])
    if not found:
        raise FileNotFoundError(f"No hay mallas en {target}")
    return found


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Render de vista previa de mallas sin DCC (numpy + Pillow)."
    )
    command.add_argument("target", type=Path, help="archivo de malla o carpeta")
    command.add_argument("-o", "--out", type=Path, required=True, help="PNG de salida")
    command.add_argument("--size", type=int, default=512)
    command.add_argument("--azim", type=float, default=DEFAULT_AZIM_DEG)
    command.add_argument("--elev", type=float, default=DEFAULT_ELEV_DEG)
    command.add_argument("--supersample", type=int, default=2)
    command.add_argument("--cavity", type=float, default=1.0)
    command.add_argument("--columns", type=int, default=4)
    command.add_argument(
        "--contact-sheet",
        action="store_true",
        help="compone una sola hoja con todas las mallas encontradas",
    )
    command.add_argument(
        "--turntable",
        action="store_true",
        help="cuatro vistas por malla en lugar de una",
    )
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    sources = _mesh_sources(args.target)
    angles = TURNTABLE_AZIM_DEG if args.turntable else (args.azim,)

    tiles: list[tuple[str, Image.Image]] = []
    for source in sources:
        mesh = _load_mesh(source)
        label = source.parent.name if source.parent != args.target else source.stem
        for azim in angles:
            image = render_mesh(
                mesh,
                size=args.size,
                azim_deg=azim,
                elev_deg=args.elev,
                supersample=args.supersample,
                cavity=args.cavity,
            )
            suffix = f" {int(azim)}°" if args.turntable else ""
            tiles.append((f"{label}{suffix}", image))
        print(f"· {label}: {len(mesh.faces)} triángulos, {len(angles)} vista(s)")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.contact_sheet or len(tiles) > 1:
        sheet = contact_sheet(tiles, columns=args.columns)
        sheet.save(args.out)
        print(f"hoja de contacto: {args.out} ({sheet.width}x{sheet.height}, {len(tiles)} tiles)")
    else:
        tiles[0][1].save(args.out)
        print(f"render: {args.out} ({args.size}x{args.size})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
