"""Rasterizado y ocupación: de malla a rejilla, separando material de aire.

Parte discreta del análisis de imprimibilidad. Sin esto no se puede medir nada
de lo demás, y es donde vivían dos de los fallos que costó encontrar: el origen
desalineado y el `fill()` que borraba las cavidades.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from scipy import ndimage

#: Mismo tope que el resto del proyecto: aborta con mensaje en vez de agotar la
#: máquina.
MAX_CELLS = 180_000_000


def rasterize(points: np.ndarray, pitch: float) -> tuple[np.ndarray, np.ndarray]:
    """Puntos de vóxel → rejilla booleana, **alineada a su propia retícula**.

    El origen sale de los puntos, no de la caja de la malla. No es un detalle: los
    puntos que devuelve trimesh están en una retícula de paso `pitch`, y si el
    origen no está alineado con ella, `rint` manda dos puntos vecinos al mismo
    índice y deja huecos en medio. Con un origen tomado de `mesh.bounds` un cubo
    macizo de 10 mm salía con 1.519 huecos interiores y su grosor local medía
    7,2 mm en vez de 10. Tomando el origen de los propios puntos, la conversión
    es exacta.
    """
    if not len(points):
        raise ValueError("la malla no produjo vóxeles; reduce el tamaño de vóxel")
    lo = points.min(axis=0) - pitch * 2.0
    idx = np.rint((points - lo) / pitch).astype(np.int64)
    shape = tuple((idx.max(axis=0) + 3).tolist())
    if int(np.prod(shape)) > MAX_CELLS:
        raise MemoryError(f"rejilla {shape} demasiado grande; sube --voxel")
    grid = np.zeros(shape, dtype=bool)
    grid[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    return grid, lo


#: Dirección de sondeo para la prueba de paridad. Deliberadamente oblicua: un eje
#: coordenado atraviesa aristas y vértices de mallas generadas por marching cubes
#: y la cuenta de cruces sale mal.
PROBE_DIRECTION = np.array([0.5773503, 0.3333333, 0.7453560])


def contains(mesh: trimesh.Trimesh, points: np.ndarray) -> np.ndarray:
    """¿Está cada punto dentro de la malla? Paridad de cruces, en numpy puro.

    `trimesh.contains` haría esto, pero arrastra `rtree` como dependencia, y
    añadir una dependencia a este proyecto pasa por CI, locks con hash y el
    auditor DevSecOps. No compensa para unas pocas decenas de puntos: aquí solo
    se sondea **una vez por región encerrada**, no por vóxel, así que un barrido
    sobre todos los triángulos por punto es de sobra rápido.

    Möller–Trumbore vectorizado sobre las caras. Número impar de cruces = dentro.
    """
    triangles = np.asarray(mesh.triangles, dtype=float)
    v0, v1, v2 = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    edge1, edge2 = v1 - v0, v2 - v0
    h = np.cross(PROBE_DIRECTION, edge2)
    a = np.einsum("ij,ij->i", edge1, h)
    usable = np.abs(a) > 1e-12
    inv = np.zeros_like(a)
    inv[usable] = 1.0 / a[usable]

    result = np.zeros(len(points), dtype=bool)
    for index, point in enumerate(np.atleast_2d(points)):
        s = point - v0
        u = inv * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, edge1)
        v = inv * (q @ PROBE_DIRECTION)
        t = inv * np.einsum("ij,ij->i", edge2, q)
        hit = usable & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
        result[index] = bool(int(hit.sum()) % 2)
    return result


def occupancy(mesh: trimesh.Trimesh, pitch: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
    """Separa material, aire atrapado y aire libre. Devuelve `(sólido, atrapado, origen, fiable)`.

    No se puede usar `voxelized().fill()` para esto: rellena **todo** el interior,
    incluidas las cavidades cerradas, que son justo lo que hay que detectar. Una
    esfera hueca de radio interior 5 mm salía con 0 mm3 atrapados.

    El método: voxelizar solo la superficie, inundar desde el borde para marcar el
    aire libre, y quedarse con las regiones **encerradas**. Ahí caben dos cosas
    —el interior macizo y las cavidades— y la morfología por sí sola no las
    distingue. Se resuelve con una prueba de contención por región, no por vóxel:
    un punto representativo de cada componente, que son unas pocas.
    """
    surface, lo = rasterize(np.asarray(mesh.voxelized(pitch).points), pitch)
    free = ~surface
    labels, count = ndimage.label(free)
    if count == 0:
        return surface, np.zeros_like(surface), lo, True
    border = np.unique(np.concatenate([
        labels[[0, -1], :, :].ravel(), labels[:, [0, -1], :].ravel(),
        labels[:, :, [0, -1]].ravel(),
    ]))
    outside = np.isin(labels, border[border > 0])
    enclosed = free & ~outside

    solid = surface.copy()
    trapped = np.zeros_like(surface)
    reliable = bool(mesh.is_watertight)
    regions, total = ndimage.label(enclosed)
    if total:
        # Un punto por región, tomado del vóxel más profundo de cada una: cerca
        # del borde la paridad es ambigua por el grosor del propio vóxel.
        depth = ndimage.distance_transform_edt(enclosed)
        probes, components = [], []
        for index in range(1, total + 1):
            component = regions == index
            deepest = np.unravel_index(np.argmax(np.where(component, depth, -1)), depth.shape)
            probes.append(lo + np.asarray(deepest) * pitch)
            components.append(component)
        # Sin malla estanca la paridad no es de fiar: se asume material, que es la
        # lectura conservadora — no inventa cavidades que quizá no existan.
        inside = contains(mesh, np.asarray(probes)) if reliable else np.ones(total, bool)
        for component, is_material in zip(components, inside):
            if is_material:
                solid |= component
            else:
                trapped |= component
    return solid, trapped, lo, reliable


#: Paso entre radios de prueba, en vóxeles, para el **mapa** de grosor. Solo
#: afecta al degradado que se pinta, no a ninguna decisión: la clasificación
#: fino/grueso se hace aparte y de forma exacta con `thin_mask()`.
RADIUS_STEP_VOXELS = 0.5


def radius_steps(largest: float) -> int:
    """Cuántos radios muestrear para el mapa de grosor."""
    return max(18, int(math.ceil((largest - 1.0) / RADIUS_STEP_VOXELS)) + 1)


def threshold_radius(threshold_mm: float, pitch: float) -> float:
    """Radio, en vóxeles, de la esfera cuyo diámetro corregido es el umbral."""
    return (threshold_mm + pitch) / (2.0 * pitch)


def thin_mask(solid: np.ndarray, pitch: float, threshold_mm: float) -> np.ndarray:
    """Vóxeles a los que **no llega** ninguna esfera del tamaño del umbral.

    Esta es la función que decide, y está separada del mapa de grosor a propósito.

    El mapa recorre una lista de radios y asigna a cada vóxel el mayor cuya esfera
    lo cubre; eso redondea siempre **a la baja**, así que una lista gruesa fabrica
    material fino que no existe. Peor aún: el resultado depende de si algún radio
    de la lista cae justo por encima o por debajo del umbral, y eso lo hace saltar.
    Medido sobre `bones`, fracción por debajo de 0,8 mm según el número de radios:
    18 → 0,677 · 27 → 0,0117 · 32 → 0,0108 · 64 → 0,0107. **Un 67,7 % que en
    realidad era un 1,2 %**, y el titular del primer informe salió de ahí.

    Aquí no hay lista. La pregunta "¿cabe una esfera del tamaño del umbral que
    cubra este vóxel?" se responde con una sola transformada de distancia, sin
    discretizar el radio. Es exacta salvo por el propio vóxel, y además 60 veces
    más rápida que refinar la lista hasta que converja.
    """
    radius = threshold_radius(threshold_mm, pitch)
    seeds = ndimage.distance_transform_edt(solid) >= radius
    if not seeds.any():
        return solid.copy()
    covered = ndimage.distance_transform_edt(~seeds) <= radius
    return solid & ~covered


