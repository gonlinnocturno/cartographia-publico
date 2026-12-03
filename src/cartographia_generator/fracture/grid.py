"""Rejilla, semillas y campos de distancia: la parte medible de la fractura.

Aquí vive la geometría discreta que usa el proveedor `voxel`: solidificar una
malla en una rejilla booleana, repartir semillas, y convertir cada región de
vuelta en superficie. Está separado del proveedor porque son dos cosas
distintas —cálculo por un lado, contrato y exportación por otro— y porque estas
funciones se pueden medir de una en una, que es como se calibró `SURFACE_BIAS`.

Solo depende de numpy, scipy, scikit-image y trimesh. Ninguna aplicación de
escritorio, ningún backend de booleanas.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure

from ..utils import derived_seed
from .contract import FractureError

#: Mismo tope que el motor de fusión del núcleo: aborta con un mensaje claro en
#: vez de agotar la memoria de la máquina.
MAX_CELLS = 180_000_000

#: Tope de candidatos para el muestreo del punto más lejano. Con más de esto el
#: coste crece sin mejorar el reparto de forma apreciable.
MAX_SEED_CANDIDATES = 200_000

#: Corrección, en vóxeles, del sesgo de la voxelización conservadora: un vóxel
#: se marca lleno si *toca* la superficie, así que el sólido crece hasta medio
#: vóxel por fuera. Medio vóxel no es un número ajustado a ojo —es la mitad del
#: lado de la celda—, pero sí está comprobado. Sobre
#: `samples/generated/temple_ruins`, 25 piezas, relación entre el volumen de las
#: piezas y el del original:
#:
#:     vóxel   sin corregir   corregido
#:     0,7        1,493         1,297
#:     0,35       1,273         1,180
#:     0,2        1,130         1,079
#:
#: Mejora en las tres resoluciones. Lo que queda por encima de 1 es pérdida de
#: resolución, no un fallo: baja al bajar el vóxel.
#:
#: **Peor caso conocido, y va en la dirección mala:** una caja alineada al eje con
#: dimensiones múltiplo del vóxel. Sus caras coinciden con la retícula, así que
#: voxelizar apenas la engorda y no hay nada que compensar; la corrección le quita
#: material y se queda en 0,969 (sin corregir daba 1,021). Se mantiene 0,5 porque
#: lo que este proyecto produce son mallas de marching cubes —curvas y orgánicas—
#: donde la corrección sí acierta. Está medido en `tests/test_fracture_port.py`
#: para que la limitación se vea en vez de descubrirse.
SURFACE_BIAS = 0.5


def load_source(path: Path) -> trimesh.Trimesh:
    if not path.is_file():
        raise FractureError(f"No existe la malla fuente: {path}")
    try:
        mesh = trimesh.load(path, force="mesh")
    except Exception as exc:  # noqa: BLE001 - el mensaje al usuario importa más
        raise FractureError(f"No se pudo cargar {path.name}: {exc}") from exc
    if mesh is None or not len(getattr(mesh, "faces", [])):
        raise FractureError(f"{path.name} no contiene triángulos")
    return mesh


def solid_grid(mesh: trimesh.Trimesh, pitch: float) -> tuple[np.ndarray, np.ndarray]:
    """Malla → rejilla booleana sólida. Devuelve (rejilla, origen).

    El origen sale de los **puntos de vóxel**, no de `mesh.bounds`. Los puntos que
    devuelve trimesh están en una retícula de paso `pitch`; con un origen no
    alineado con ella, `rint` manda dos vecinos al mismo índice y deja huecos.
    Medido: una caja de 10 mm a vóxel 0,4 perdía **1.801 de 15.625** vóxeles.

    Solo muerde con mallas alineadas al eje y dimensiones múltiplo del vóxel —es
    decir, con los fixtures de los tests, no con las muestras orgánicas, donde se
    midieron 0 pérdidas—. Y aquí quedaba tapado por el cierre morfológico de más
    abajo, que rellena esos huecos. Se corrige igualmente: un defecto que solo se
    nota en los casos de prueba es peor que uno que se nota siempre.
    """
    try:
        voxels = mesh.voxelized(pitch)
        points = np.asarray(voxels.fill().points)
    except Exception:
        points = np.asarray(mesh.voxelized(pitch).points)
    if not len(points):
        raise FractureError("La fuente no produjo vóxeles; reduce `voxel`")
    lo = points.min(axis=0) - pitch * 2.0
    idx = np.rint((points - lo) / pitch).astype(np.int64)
    shape = tuple((idx.max(axis=0) + 3).tolist())
    cells = int(np.prod(shape))
    if cells > MAX_CELLS:
        raise FractureError(
            f"La rejilla {shape} ({cells:,} celdas) es demasiado grande; sube `voxel`"
        )
    grid = np.zeros(shape, dtype=bool)
    grid[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    # El cierre morfológico se aplica **siempre**, también a fuentes ya estancas.
    # Se probó condicionarlo a `is_watertight` con el argumento de que solo hace
    # falta para soldar sopa de superficies; medido, era peor: sobre
    # `samples/generated/temple_ruins` a vóxel 0,2 la relación de volumen caía de
    # 1,118 a 0,839, porque las paredes finas se perforan al voxelizar y sin
    # cerrar quedan trozos sueltos que se descartan. Lo que parecía fidelidad
    # era pérdida de material.
    grid = ndimage.binary_closing(grid, iterations=1)
    grid = ndimage.binary_fill_holes(grid)
    if not grid.any():
        raise FractureError("La fuente no produjo vóxeles; reduce `voxel`")
    return grid, lo


def signed_field(mask: np.ndarray, pitch: float) -> np.ndarray:
    """Campo de distancia con signo, positivo dentro, en unidades de la fuente."""
    inside = ndimage.distance_transform_edt(mask).astype(np.float32)
    outside = ndimage.distance_transform_edt(~mask).astype(np.float32)
    return (inside - outside) * pitch


def seed_indices(occupied: np.ndarray, count: int, seed: int) -> np.ndarray:
    """Muestreo del punto más lejano sobre los vóxeles ocupados.

    Determinista: mismo `seed` y misma rejilla, mismas semillas. El primer punto
    sale del generador; los demás son consecuencia geométrica, no del azar.
    """
    total = len(occupied)
    if total < count:
        raise FractureError(
            f"Solo hay {total} vóxeles ocupados para {count} piezas; reduce `voxel`"
        )
    rng = np.random.default_rng(derived_seed(seed, "fracture-seeds"))
    if total > MAX_SEED_CANDIDATES:
        pool = occupied[rng.choice(total, MAX_SEED_CANDIDATES, replace=False)]
    else:
        pool = occupied
    pool_f = pool.astype(np.float64)
    picked = [int(rng.integers(len(pool_f)))]
    dist = np.sum((pool_f - pool_f[picked[0]]) ** 2, axis=1)
    for _ in range(count - 1):
        nxt = int(np.argmax(dist))
        picked.append(nxt)
        dist = np.minimum(dist, np.sum((pool_f - pool_f[nxt]) ** 2, axis=1))
    return pool_f[picked]


def _detail_offset(shape: tuple[int, int, int], seed: int, sigma: float) -> np.ndarray:
    """Ruido suave y acotado, con la misma receta que el motor del núcleo."""
    rng = np.random.default_rng(seed)
    field = rng.normal(0.0, 1.0, size=shape).astype(np.float32)
    field = ndimage.gaussian_filter(field, sigma=max(0.4, sigma), mode="reflect")
    field -= float(field.mean())
    std = float(field.std())
    if std > 1e-8:
        field /= std
    return np.clip(field, -2.2, 2.2) / 2.2


def region_mesh(
    mask: np.ndarray,
    solid_field: np.ndarray,
    origin: np.ndarray,
    pitch: float,
    detail: float,
    seed: int,
) -> trimesh.Trimesh | None:
    """Región de la rejilla → malla cerrada, o `None` si no da superficie.

    La superficie de una pieza tiene dos partes con problemas opuestos:

    - La **cara exterior**, heredada del original. Voxelizar es conservador
      —marca el vóxel que *toca* la superficie—, así que el sólido crece hasta
      medio vóxel. Se compensa desplazando el nivel medio vóxel hacia dentro.
    - Las **caras de corte**, que no existían. Ahí el nivel 0 cae justo en la
      frontera entre vóxeles, que es el sitio correcto: desplazarlo dejaría
      huecos entre piezas contiguas.

    Aplicar una sola corrección estropearía la otra cara. Por eso se toma el
    mínimo de los dos campos: el exterior compensado manda donde manda, y el de
    la región manda en los cortes.
    """
    where = np.argwhere(mask)
    if not len(where):
        return None
    lo_idx = np.maximum(where.min(axis=0) - 2, 0)
    hi_idx = np.minimum(where.max(axis=0) + 3, np.asarray(mask.shape))
    box = (slice(lo_idx[0], hi_idx[0]), slice(lo_idx[1], hi_idx[1]), slice(lo_idx[2], hi_idx[2]))
    sub = np.pad(mask[box], 2, mode="constant", constant_values=False)
    solid_sub = np.pad(
        solid_field[box], 2, mode="constant", constant_values=-pitch * 4.0
    )

    field = np.minimum(solid_sub - SURFACE_BIAS * pitch, signed_field(sub, pitch))
    if detail > 0:
        field += _detail_offset(sub.shape, seed, max(0.6, detail / pitch * 0.6)) * detail
    # Borde siempre fuera: garantiza que marching cubes cierre la superficie.
    field[[0, -1], :, :] = -abs(field[[0, -1], :, :]) - pitch
    field[:, [0, -1], :] = -abs(field[:, [0, -1], :]) - pitch
    field[:, :, [0, -1]] = -abs(field[:, :, [0, -1]]) - pitch
    if field.max() <= 0:
        return None
    try:
        verts, faces, normals, _ = measure.marching_cubes(
            field, level=0.0, spacing=(pitch, pitch, pitch), allow_degenerate=False
        )
    except (ValueError, RuntimeError):
        return None
    verts = verts + origin + (lo_idx - 2) * pitch
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, vertex_normals=normals, process=True)
    components = mesh.split(only_watertight=False)
    if len(components) > 1:
        mesh = max(
            components,
            key=lambda m: abs(float(m.volume)) if m.is_volume else len(m.faces),
        )
    mesh.remove_unreferenced_vertices()
    mesh.merge_vertices()
    try:
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_normals(mesh)
    except Exception:
        pass
    return mesh if len(mesh.faces) else None


