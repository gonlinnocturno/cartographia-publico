"""Puerto de fractura: trocear una malla en bits imprimibles.

Punto de entrada único. Lo que importe fuera de aquí debe salir de este módulo,
no de sus submódulos: así, si mañana la implementación cambia de sitio, no
arrastra a nadie.

    from cartographia_generator.fracture import FractureRequest, resolve

    result = resolve(["houdini", "voxel"]).fracture(FractureRequest(...))
    report = result.as_report()

El proveedor `voxel` viene registrado de fábrica porque no depende de ninguna
aplicación externa. Los adaptadores DCC se registran desde fuera del núcleo
(ver `tools/fracture_adapters.py`), que es lo que mantiene la regla de
[ADR-0010](../../../docs/adr/0010-nucleo-hexagonal.md): el núcleo no importa
Blender, Houdini ni Unreal.
"""
from __future__ import annotations

from .contract import (
    REPORT_SCHEMA,
    REQUIRED_REPORT_FIELDS,
    FractureError,
    FracturePiece,
    FractureProvider,
    FractureRequest,
    FractureResult,
    ProviderUnavailable,
    check_report,
)
from .registry import available, get, names, register, resolve, unregister
from .voxel import VoxelFractureProvider

register("voxel", VoxelFractureProvider, replace=True)

__all__ = [
    "REPORT_SCHEMA",
    "REQUIRED_REPORT_FIELDS",
    "FractureError",
    "FracturePiece",
    "FractureProvider",
    "FractureRequest",
    "FractureResult",
    "ProviderUnavailable",
    "VoxelFractureProvider",
    "available",
    "check_report",
    "get",
    "names",
    "register",
    "resolve",
    "unregister",
]
