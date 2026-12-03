#!/usr/bin/env python
"""Adaptadores DCC del puerto de fractura. Viven **fuera** del núcleo.

El núcleo declara el contrato (`cartographia_generator.fracture`) y trae un
proveedor propio que no depende de nada externo. Aquí se envuelven las
aplicaciones de escritorio, que sí dependen de instalación y licencia.

La separación no es estética. R-01 (`docs/RISKS.md`) plantea cambiar Houdini por
Blender; con este fichero, ese cambio es **una clase nueva y una línea en el
orden de preferencia**. Sin él habría que reescribir todo lo que consume la
salida, porque cada script tenía su propio formato de informe.

Lo común a todos los adaptadores está en `ExternalFractureProvider`: lanzar un
proceso y **medir el resultado en disco** en vez de creerse lo que el script
diga. Esa es la parte que impide que un adaptador declare 25 piezas buenas
cuando hay 25 ficheros vacíos.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from cartographia_generator.fracture import (  # noqa: E402
    FractureError,
    FracturePiece,
    FractureRequest,
    FractureResult,
    ProviderUnavailable,
    register,
)

#: Cuánto se espera a un proceso DCC antes de darlo por colgado. Fracturar un
#: templo en 25 piezas tardó minutos, no horas: media hora es holgado.
DEFAULT_TIMEOUT_S = 1800


def measure_pieces(directory: Path, pattern: str = "*.stl") -> tuple[FracturePiece, ...]:
    """Mide en disco lo que un adaptador dice haber producido.

    Es la traducción de "una carpeta de STL" al contrato, y sirve igual para
    Houdini, Blender o cualquier cosa futura. Sin esto, cada adaptador
    inventaría su propio informe: exactamente el problema que había.
    """
    import trimesh

    pieces: list[FracturePiece] = []
    for index, path in enumerate(sorted(Path(directory).glob(pattern))):
        try:
            mesh = trimesh.load(path, force="mesh", process=True)
        except Exception as exc:  # noqa: BLE001
            pieces.append(FracturePiece(index=index, path=path, error=str(exc)))
            continue
        if mesh is None or not len(getattr(mesh, "faces", [])):
            pieces.append(FracturePiece(index=index, path=path, error="malla vacía"))
            continue
        pieces.append(
            FracturePiece(
                index=index,
                path=path,
                ok=True,
                watertight=bool(mesh.is_watertight),
                components=len(mesh.split(only_watertight=False)),
                triangles=int(len(mesh.faces)),
                volume=float(abs(mesh.volume)) if mesh.is_volume else 0.0,
                dimensions=tuple(float(v) for v in mesh.extents),
            )
        )
    return tuple(pieces)


def _find_executable(env_var: str, candidates: tuple[str, ...]) -> Path | None:
    """Ruta al ejecutable, con la variable de entorno mandando sobre todo.

    Que la variable gane permite fijar una versión concreta sin tocar código,
    que es lo que hace falta cuando conviven varias instalaciones.
    """
    override = os.environ.get(env_var, "").strip()
    if override:
        path = Path(override)
        return path if path.is_file() else None
    for name in candidates:
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


class ExternalFractureProvider:
    """Base de los adaptadores que lanzan una aplicación externa."""

    name = "external"
    env_var = ""
    executables: tuple[str, ...] = ()
    script: Path | None = None

    def executable(self) -> Path | None:
        return _find_executable(self.env_var, self.executables)

    def available(self) -> bool:
        if self.script is not None and not self.script.is_file():
            return False
        return self.executable() is not None

    def command(self, request: FractureRequest, executable: Path) -> list[str]:
        raise NotImplementedError

    def fracture(self, request: FractureRequest) -> FractureResult:
        req = request.validated()
        executable = self.executable()
        if executable is None:
            raise ProviderUnavailable(
                f"{self.name}: no se encontró el ejecutable "
                f"(define {self.env_var} o ponlo en el PATH)"
            )
        out = Path(req.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        try:
            completed = subprocess.run(
                self.command(req, executable),
                capture_output=True,
                text=True,
                timeout=DEFAULT_TIMEOUT_S,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise FractureError(
                f"{self.name}: el proceso superó {DEFAULT_TIMEOUT_S}s y se abortó"
            ) from exc
        pieces = measure_pieces(out)
        if not pieces:
            raise FractureError(
                f"{self.name}: el proceso terminó con código {completed.returncode} "
                f"y no dejó ninguna pieza en {out}"
            )
        return FractureResult(
            provider=self.name,
            request=req,
            pieces=pieces,
            notes={
                "executable": str(executable),
                "returncode": completed.returncode,
                "stderr_tail": (completed.stderr or "")[-800:],
            },
        )


class HoudiniFractureProvider(ExternalFractureProvider):
    """Envuelve `tools/houdini_fracture_solid.py` sin reescribirlo.

    Aviso de licencia, no técnico: Houdini **Apprentice** es no comercial. Con
    la decisión de vender bits, usar este adaptador para catálogo entra de lleno
    en R-01 (`docs/RISKS.md`). El adaptador funciona; la decisión de si puede
    usarse para producto es del usuario.
    """

    name = "houdini"
    env_var = "CARTOGRAPHIA_HYTHON"
    executables = ("hython", "hython.exe")
    script = REPO / "tools" / "houdini_fracture_solid.py"

    def command(self, request: FractureRequest, executable: Path) -> list[str]:
        cmd = [
            str(executable),
            str(self.script),
            "--",
            "--source", str(request.source),
            "--out", str(request.output_dir),
            "--pieces", str(request.pieces),
            "--seed", str(request.seed),
            "--voxel", str(request.voxel),
        ]
        if request.detail > 0:
            cmd += ["--detail", "--erosion", str(request.detail)]
        return cmd


class BlenderFractureProvider(ExternalFractureProvider):
    """Hueco declarado para la alternativa sin restricción comercial.

    No hay script todavía, así que `available()` responde `False` y el
    resolutor pasa al siguiente proveedor: nada se rompe por que exista. Está
    aquí para que la alternativa de R-01 sea *un fichero por escribir* y no un
    rediseño. El día que se escriba `tools/blender_fracture.py`, este adaptador
    empieza a funcionar sin tocar nada más.
    """

    name = "blender"
    env_var = "CARTOGRAPHIA_BLENDER"
    executables = ("blender", "blender.exe")
    script = REPO / "tools" / "blender_fracture.py"

    def command(self, request: FractureRequest, executable: Path) -> list[str]:
        return [
            str(executable), "--background", "--factory-startup",
            "--python", str(self.script), "--",
            "--source", str(request.source),
            "--out", str(request.output_dir),
            "--pieces", str(request.pieces),
            "--seed", str(request.seed),
            "--detail", str(request.detail),
        ]


def register_all(*, replace: bool = True) -> None:
    """Da de alta los adaptadores DCC en el registro del núcleo."""
    register("houdini", HoudiniFractureProvider, replace=replace)
    register("blender", BlenderFractureProvider, replace=replace)


register_all()
