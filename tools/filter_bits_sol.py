"""Filtra bits STL imprimibles por topología y volumen.

Uso:
    python tools/filter_bits_sol.py DIR_ENTRADA DIR_SALIDA \
        --min-volume-mm3 10
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

import trimesh


def _validate_paths(
    dir_in: str | Path,
    dir_out: str | Path,
    min_volume_mm3: float,
) -> tuple[Path, Path, float]:
    source = Path(dir_in).resolve()
    target = Path(dir_out).resolve()
    minimum = float(min_volume_mm3)
    if not source.is_dir():
        raise NotADirectoryError(source)
    if source == target:
        raise ValueError("dir_in y dir_out deben ser directorios distintos")
    if minimum < 0:
        raise ValueError("min_volume_mm3 no puede ser negativo")
    return source, target, minimum


def filter_bits(
    dir_in: str | Path,
    dir_out: str | Path,
    min_volume_mm3: float,
) -> dict[str, Any]:
    """Copia únicamente STL cerrados, conexos y con volumen suficiente.

    El volumen se trata como magnitud física (`abs(mesh.volume)`) para aceptar
    también una carcasa válida cuyas normales estén orientadas hacia dentro.
    Los STL preexistentes en la salida se eliminan para que el resultado
    represente exactamente esta ejecución; otros tipos de archivo se conservan.
    """

    source, target, minimum = _validate_paths(
        dir_in,
        dir_out,
        min_volume_mm3,
    )
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("*.stl"):
        stale.unlink()

    items: list[dict[str, Any]] = []
    for stl_path in sorted(source.glob("*.stl")):
        item: dict[str, Any] = {"file": stl_path.name}
        try:
            mesh = trimesh.load_mesh(stl_path, process=True)
            components = len(mesh.split(only_watertight=False))
            volume = abs(float(mesh.volume))
            reasons: list[str] = []
            if not mesh.is_watertight:
                reasons.append("not_watertight")
            if components != 1:
                reasons.append(f"components={components}")
            if volume < minimum:
                reasons.append(f"volume_below_threshold={volume:.9g}")

            accepted = not reasons
            item.update(
                {
                    "accepted": accepted,
                    "watertight": bool(mesh.is_watertight),
                    "components": int(components),
                    "volume_mm3": volume,
                    "triangles": int(len(mesh.faces)),
                    "reasons": reasons,
                }
            )
            if accepted:
                destination = target / stl_path.name
                shutil.copy2(stl_path, destination)
                item["output"] = str(destination)
        except Exception as exc:
            item.update(
                {
                    "accepted": False,
                    "reasons": ["load_error"],
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
        items.append(item)

    accepted_count = sum(bool(item["accepted"]) for item in items)
    return {
        "input": str(source),
        "output": str(target),
        "min_volume_mm3": minimum,
        "accepted": accepted_count,
        "discarded": len(items) - accepted_count,
        "items": items,
    }


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        description="Copia solo bits STL watertight, conexos y con volumen mínimo."
    )
    command.add_argument("dir_in", type=Path)
    command.add_argument("dir_out", type=Path)
    command.add_argument("--min-volume-mm3", type=float, required=True)
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        summary = filter_bits(
            args.dir_in,
            args.dir_out,
            args.min_volume_mm3,
        )
    except Exception as exc:
        print(
            json.dumps(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 2
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
