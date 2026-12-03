"""Registro de proveedores de fractura.

El núcleo trae uno solo —`voxel`, que no depende de ninguna aplicación externa—
y deja la puerta abierta a que los adaptadores DCC se registren desde fuera. Así
el núcleo sigue sin importar Blender ni Houdini (regla comprobada en
`tests/test_core_layering.py`) y aun así puede usarlos si están presentes.
"""
from __future__ import annotations

from typing import Callable, Iterable

from .contract import FractureError, FractureProvider

_REGISTRY: dict[str, Callable[[], FractureProvider]] = {}


def register(name: str, factory: Callable[[], FractureProvider], *, replace: bool = False) -> None:
    """Registra una fábrica de proveedor bajo `name`.

    Se registra una **fábrica**, no una instancia: construir un adaptador de
    Houdini puede costar (abrir la app, mirar licencias) y nadie debería pagarlo
    solo por importar el módulo.
    """
    key = name.strip().lower()
    if not key:
        raise FractureError("Un proveedor necesita nombre")
    if key in _REGISTRY and not replace:
        raise FractureError(f"El proveedor {key!r} ya está registrado")
    _REGISTRY[key] = factory


def unregister(name: str) -> None:
    _REGISTRY.pop(name.strip().lower(), None)


def names() -> tuple[str, ...]:
    return tuple(sorted(_REGISTRY))


def get(name: str) -> FractureProvider:
    key = name.strip().lower()
    if key not in _REGISTRY:
        raise FractureError(
            f"Proveedor de fractura desconocido: {name!r}. Registrados: {list(names())}"
        )
    return _REGISTRY[key]()


def available() -> tuple[str, ...]:
    """Proveedores que además pueden correr aquí y ahora."""
    found = []
    for key in names():
        try:
            if get(key).available():
                found.append(key)
        except Exception:  # un adaptador roto no debe tumbar la consulta
            continue
    return tuple(found)


def resolve(preferred: Iterable[str] | None = None) -> FractureProvider:
    """Devuelve el primer proveedor utilizable de la lista de preferencia.

    Es el punto donde se decide "Houdini si está, si no Blender, si no el
    proveedor propio". Cambiar de herramienta es cambiar este orden, no el
    código que llama.
    """
    order = list(preferred) if preferred else list(names())
    for name in order:
        try:
            provider = get(name)
        except FractureError:
            continue
        if provider.available():
            return provider
    raise FractureError(
        f"Ningún proveedor de fractura disponible. Probados: {order}"
    )
