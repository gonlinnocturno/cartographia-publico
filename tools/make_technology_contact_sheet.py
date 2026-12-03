"""Compone los 24 renders en una hoja PNG etiquetada."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from technology_examples_manifest import rows


REPO = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", default="build/technology_examples/png")
    parser.add_argument("--out", default=None)
    return parser.parse_args()


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/seguisb.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def main() -> None:
    args = parse_args()
    directory = Path(args.directory)
    if not directory.is_absolute():
        directory = (REPO / directory).resolve()
    output = Path(args.out).resolve() if args.out else directory / "contact_sheet.png"

    columns = 4
    tile_width = 360
    tile_height = 300
    header_height = 84
    entries = rows()
    canvas = Image.new(
        "RGB",
        (columns * tile_width, header_height + 6 * tile_height),
        (19, 22, 28),
    )
    draw = ImageDraw.Draw(canvas)
    title_font = font(30, bold=True)
    label_font = font(19, bold=True)
    tech_font = font(14)
    draw.text((26, 18), "Cartographia — tecnologías 3D · 2 ejemplos por categoría", fill=(242, 244, 248), font=title_font)
    draw.text((27, 54), "Houdini 22 · voxel 0,35 mm · STL validados con trimesh", fill=(157, 168, 184), font=tech_font)

    for index, row in enumerate(entries):
        col = index % columns
        row_index = index // columns
        x = col * tile_width
        y = header_height + row_index * tile_height
        image_path = directory / f"{Path(str(row['filename'])).stem}.png"
        if not image_path.is_file():
            raise FileNotFoundError(image_path)
        image = Image.open(image_path).convert("RGB")
        image.thumbnail((tile_width - 20, 226), Image.Resampling.LANCZOS)
        image_x = x + (tile_width - image.width) // 2
        image_y = y + 8
        canvas.paste(image, (image_x, image_y))
        draw.rectangle((x, y, x + tile_width - 1, y + tile_height - 1), outline=(54, 62, 75), width=1)
        label = f"{row['category']} · v{int(row['variant']):02d}"
        draw.text((x + 14, y + 240), label, fill=(240, 242, 246), font=label_font)
        technology = str(row["technology"]).replace("Houdini ", "")
        if len(technology) > 42:
            technology = technology[:39] + "…"
        draw.text((x + 14, y + 270), technology, fill=(151, 166, 187), font=tech_font)

    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, format="PNG", optimize=True)
    if output.stat().st_size <= 1000:
        raise RuntimeError(f"hoja vacía: {output}")
    print(f"CONTACT_SHEET {output} {output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
