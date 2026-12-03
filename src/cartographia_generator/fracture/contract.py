"""Contrato de fractura: qué se pide, qué se devuelve, sin decir con qué.

Este módulo es el **puerto** en el sentido de [ADR-0010](../../../docs/adr/0010-nucleo-hexagonal.md):
describe la operación "trocea esta malla en N bits imprimibles" sin nombrar
Houdini, Blender ni Unreal. Quien la implemente es un adaptador intercambiable.

Por qué existe: los tres scripts de fractura que había (`tools/houdini_fracture*.py`)
no compartían ni parámetros ni formato de salida. Cambiar de herramienta —el
riesgo R-01 obliga a plantearlo— significaba reescribir también todo lo que
consume el resultado. Con este contrato, cambiar de herramienta cambia **un**
adaptador; el informe, los validadores y el catálogo no se enteran.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

REPORT_SCHEMA = "cartographia.fracture-report/1"

#: Campos que todo informe de fractura debe traer, venga del proveedor que venga.
#: `tests/test_fracture_port.py` los comprueba tanto sobre el proveedor nativo
#: como sobre la traducción del informe antiguo de Houdini.
REQUIRED_REPORT_FIELDS = (
    "schema",
    "provider",
    "source",
    "seed",
    "pieces_requested",
    "pieces_exported",
    "watertight_pct",
    "one_component_pct",
    "pieces",
)


class FractureError(RuntimeError):
    """La fractura no se pudo completar. Mensaje pensado para el usuario."""


class ProviderUnavailable(FractureError):
    """El proveedor existe pero no puede correr aquí (falta la app o la licencia)."""


@dataclass(frozen=True)
class FractureRequest:
    """Lo que se pide, en términos del problema y no de la herramienta.

    `voxel` va en las unidades de la malla fuente. La escala pública del
    proyecto es en milímetros, así que si la fuente ya está en mm, `voxel` son
    milímetros; si no, es responsabilidad de quien prepara la fuente.
    """

    source: Path
    output_dir: Path
    pieces: int = 25
    seed: int = 7
    voxel: float = 0.6
    detail: float = 0.0
    formats: tuple[str, ...] = ("stl",)
    min_piece_voxels: int = 32

    def validated(self) -> "FractureRequest":
        if self.pieces < 2:
            raise FractureError("Una fractura necesita al menos 2 piezas")
        if self.voxel <= 0:
            raise FractureError("`voxel` debe ser mayor que cero")
        if self.detail < 0:
            raise FractureError("`detail` no puede ser negativo")
        if not self.formats:
            raise FractureError("Hay que pedir al menos un formato de salida")
        return self

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": str(self.source),
            "output_dir": str(self.output_dir),
            "pieces": self.pieces,
            "seed": self.seed,
            "voxel": self.voxel,
            "detail": self.detail,
            "formats": list(self.formats),
            "min_piece_voxels": self.min_piece_voxels,
        }


@dataclass(frozen=True)
class FracturePiece:
    """Una pieza, con lo que hace falta para decidir si vale para imprimir."""

    index: int
    path: Path | None = None
    ok: bool = False
    watertight: bool = False
    components: int = 0
    triangles: int = 0
    volume: float = 0.0
    dimensions: tuple[float, float, float] = (0.0, 0.0, 0.0)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "path": str(self.path) if self.path else None,
            "ok": bool(self.ok),
            "watertight": bool(self.watertight),
            "components": int(self.components),
            "triangles": int(self.triangles),
            "volume": float(self.volume),
            "dimensions": [float(v) for v in self.dimensions],
            "error": self.error,
        }


@dataclass(frozen=True)
class FractureResult:
    """Resultado uniforme. Es lo único que el resto del sistema debe conocer."""

    provider: str
    request: FractureRequest
    pieces: tuple[FracturePiece, ...] = ()
    notes: dict[str, Any] = field(default_factory=dict)

    @property
    def exported(self) -> int:
        return sum(1 for p in self.pieces if p.ok)

    def _pct(self, predicate) -> float:
        done = [p for p in self.pieces if p.ok]
        if not done:
            return 0.0
        return round(100.0 * sum(1 for p in done if predicate(p)) / len(done), 1)

    def as_report(self) -> dict[str, Any]:
        return {
            "schema": REPORT_SCHEMA,
            "provider": self.provider,
            "source": str(self.request.source),
            "seed": self.request.seed,
            "voxel": self.request.voxel,
            "detail": self.request.detail,
            "pieces_requested": self.request.pieces,
            "pieces_exported": self.exported,
            "watertight_pct": self._pct(lambda p: p.watertight),
            "one_component_pct": self._pct(lambda p: p.components == 1),
            "request": self.request.as_dict(),
            "notes": dict(self.notes),
            "pieces": [p.as_dict() for p in self.pieces],
        }


def check_report(report: dict[str, Any]) -> None:
    """Falla con un mensaje claro si un informe no cumple el contrato.

    Se usa contra proveedores nativos y contra traducciones de salidas antiguas,
    que es justo donde un cambio de herramienta se nota primero.
    """
    missing = [key for key in REQUIRED_REPORT_FIELDS if key not in report]
    if missing:
        raise FractureError(f"Informe de fractura incompleto, faltan: {missing}")
    if report["schema"] != REPORT_SCHEMA:
        raise FractureError(
            f"Esquema {report['schema']!r}; se esperaba {REPORT_SCHEMA!r}"
        )
    if not isinstance(report["pieces"], list):
        raise FractureError("`pieces` debe ser una lista")


@runtime_checkable
class FractureProvider(Protocol):
    """Lo que tiene que saber hacer cualquier implementación.

    Deliberadamente pequeño: nombre, si puede correr aquí, y fracturar. Añadir
    métodos a este protocolo obliga a tocar todos los adaptadores, así que se
    piensa dos veces.
    """

    name: str

    def available(self) -> bool:
        """¿Puede correr en esta máquina? Nunca lanza: responde."""

    def fracture(self, request: FractureRequest) -> FractureResult:
        """Trocea y escribe las piezas. Lanza `FractureError` si no puede."""
