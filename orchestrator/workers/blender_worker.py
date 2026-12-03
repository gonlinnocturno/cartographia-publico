# -*- coding: utf-8 -*-
"""Worker de Blender: lanza Blender headless como subproceso.

Es el único de los tres que corre como proceso limpio de principio a fin.
Reutiliza el adaptador que ya existe en el workspace (blender/import_generated.py)
para importar la malla base, y produce el STL/GLB definitivos.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

from .contracts import ProcessResult, WorkerCapability, run_isolated_process

WORKSPACE = Path(__file__).resolve().parents[2]
DEFAULT_IMPORT_SCRIPT = WORKSPACE / "blender" / "import_generated.py"


def find_blender() -> str | None:
    """Localiza el ejecutable de Blender: variable de entorno o rutas típicas."""
    env = os.environ.get("BLENDER_BIN")
    if env and Path(env).exists():
        return env
    candidates = [
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
        "/usr/bin/blender", "/usr/local/bin/blender",
        str(WORKSPACE / "blender-4.2.3-linux-x64" / "blender"),
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    from shutil import which
    return which("blender")


def capabilities(timeout_s: float = 900.0) -> dict[str, object]:
    return WorkerCapability("blender", "subprocess", find_blender() is not None, "process_group", timeout_s).as_dict()


def run(input_mesh: str, output_blend: str, export_stl: str | None = None,
        smooth: bool = False, blender_bin: str | None = None,
        import_script: str | None = None,
        on_log: Callable[[str], None] | None = None,
        timeout_s: float = 900.0) -> dict:
    """Ejecuta Blender headless. Devuelve dict con estado, código y salida."""
    binp = blender_bin or find_blender()
    if not binp:
        return {"status": "error", "detail": "no se encontró Blender (define BLENDER_BIN)"}
    script = import_script or str(DEFAULT_IMPORT_SCRIPT)
    cmd = [binp, "--background", "--python", script, "--",
           "--input", input_mesh, "--output", output_blend]
    if export_stl:
        cmd += ["--export-stl", export_stl]
    if smooth:
        cmd += ["--smooth"]
    Path(output_blend).parent.mkdir(parents=True, exist_ok=True)
    result: ProcessResult = run_isolated_process(cmd, timeout_s=timeout_s, cwd=WORKSPACE)
    lines = [line.rstrip() for line in result.stdout.splitlines()]
    if on_log:
        for line in lines:
            on_log(line)
    ok = result.status == "ok" and Path(output_blend).exists()
    return {
        "status": "ok" if ok else result.status,
        "returncode": result.returncode,
        "output_blend": output_blend,
        "export_stl": export_stl,
        "log_tail": lines[-12:],
        "timed_out": result.timed_out,
        "timeout_s": timeout_s,
    }


if __name__ == "__main__":
    print("Blender:", find_blender())
    if len(sys.argv) > 2:
        import json
        print(json.dumps(run(sys.argv[1], sys.argv[2], on_log=print), indent=2, ensure_ascii=False))
