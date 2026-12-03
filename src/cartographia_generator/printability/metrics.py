"""Las cinco medidas de imprimibilidad, cada una por separado.

La distinción que organiza este módulo: `thin_mask()` **decide** y
`local_thickness()` **describe**. La primera es exacta; la segunda está
cuantizada por su lista de radios y solo sirve para teñir un mapa. Confundirlas
publicó un 67,7 % de material fino donde había un 1,2 %.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import trimesh
from scipy import ndimage

from .grid import radius_steps

#: Grosor mínimo por debajo del cual una pared de resina es frágil. Valor de
#: partida habitual para resina estándar; **no calibrado contra impresiones**.
DEFAULT_MIN_THICKNESS_MM = 0.8

#: Inclinación mínima de una cara respecto al plano de la plataforma. Por debajo,
#: la cara mira hacia abajo casi en horizontal y necesita soporte.
DEFAULT_OVERHANG_DEG = 45.0

#: Sección transversal mínima; por debajo, la capa es un cuello que se parte.
DEFAULT_MIN_NECK_MM2 = 1.0

#: Volumen atrapado por debajo del cual una cavidad no se señala. Una cavidad de
#: cuatro vóxeles no succiona nada: es ruido de discretización.
MIN_TRAPPED_MM3 = 1.0

#: Resolución de análisis. El grosor se mide con una incertidumbre de un vóxel,
#: así que el vóxel tiene que ser bastante más fino que el umbral que se juzga.
DEFAULT_VOXEL_MM = 0.2

#: Cuántas veces más fino debe ser el vóxel que el grosor mínimo juzgado.
VOXEL_TO_THRESHOLD_RATIO = 4.0

#: Fracción del volumen que debe quedar por encima de una capa para que su
#: sección cuente como cuello.
LOAD_BEARING_FRACTION = 0.05


def local_thickness(solid: np.ndarray, pitch: float, steps: int | None = None) -> np.ndarray:
    """Grosor local en mm: diámetro de la mayor esfera inscrita que cubre cada vóxel.

    Es el método de Hildebrand y Rüegsegger, el mismo que usan las medidas de
    grosor trabecular en microtomografía. Importa la diferencia con la
    alternativa ingenua: la distancia al borde mide *lo que le falta a un vóxel
    para salir*, y en una pared gruesa los vóxeles de la piel tienen distancia
    pequeña. Lo que rompe una pieza no es la piel de una pared gruesa, es que
    **toda la pared** sea fina — y eso es lo que mide la esfera inscrita.
    """
    edt = ndimage.distance_transform_edt(solid)
    largest = float(edt.max())
    if largest <= 0:
        return np.zeros(solid.shape, dtype=np.float32)
    if steps is None:
        steps = radius_steps(largest)
    thickness = np.zeros(solid.shape, dtype=np.float32)
    # De mayor a menor: la primera esfera que cubre un vóxel es la mayor, así que
    # basta con no volver a escribir donde ya hay valor.
    for radius in np.linspace(largest, 1.0, steps):
        seeds = edt >= radius
        if not seeds.any():
            continue
        covered = ndimage.distance_transform_edt(~seeds) <= radius
        thickness = np.where(
            covered & solid & (thickness == 0), np.float32(2.0 * radius), thickness
        )
    # Corrección del sesgo de voxelización, medida igual que `SURFACE_BIAS` en el
    # puerto de fractura: voxelizar es conservador y engorda el sólido un vóxel.
    # Sin corregir, un cubo de 10 mm medía 10,40 y una esfera de diámetro 16
    # medía 16,49. Aquí pasarse es **peligroso**: una pared que se mide más
    # gruesa de lo que es no salta como pared fina, que es justo lo que hay que
    # detectar. Por eso se corrige a la baja y no al revés.
    return np.maximum(thickness * pitch - pitch, 0.0)


def overhangs(mesh: trimesh.Trimesh, limit_deg: float) -> dict[str, Any]:
    """Fracción de superficie que mira hacia abajo con poca inclinación.

    La inclinación de una cara respecto a la plataforma es `arccos(|n_z|)`: 90°
    en una pared vertical, 0° en un techo plano. Solo preocupan las que además
    miran hacia abajo (`n_z < 0`): un suelo plano se apoya, un techo plano no.
    """
    normals = np.asarray(mesh.face_normals, dtype=float)
    areas = np.asarray(mesh.area_faces, dtype=float)
    total = float(areas.sum())
    if total <= 0:
        return {"area_fraction": 0.0, "area_mm2": 0.0, "limit_deg": limit_deg}
    nz = normals[:, 2]
    inclination = np.degrees(np.arccos(np.clip(np.abs(nz), 0.0, 1.0)))
    unsupported = (nz < 0) & (inclination < limit_deg)
    area = float(areas[unsupported].sum())
    return {
        "area_fraction": round(area / total, 6),
        "area_mm2": round(area, 4),
        "limit_deg": limit_deg,
    }


def trapped_volume(trapped: np.ndarray, pitch: float, reliable: bool) -> dict[str, Any]:
    """Resume las cavidades cerradas que `occupancy()` ya separó.

    Se mide solo lo inequívoco —hueco sin salida al exterior—. Una copa abierta
    hacia abajo también atrapa resina durante el despegue y **esto no la
    detecta**: depende de la orientación de impresión, que aquí no se decide.
    """
    labels, count = ndimage.label(trapped)
    volumes = (
        ndimage.sum(trapped, labels, range(1, count + 1)) * pitch ** 3
        if count else np.array([])
    )
    return {
        "count": int(count),
        "volume_mm3": round(float(volumes.sum()), 4) if count else 0.0,
        "largest_mm3": round(float(volumes.max()), 4) if count else 0.0,
        "reliable": reliable,
    }


def layer_analysis(solid: np.ndarray, origin: np.ndarray, pitch: float) -> dict[str, Any]:
    """Islas y cuellos, capa a capa en Z.

    Una isla es una componente de una capa que no toca nada de la anterior:
    empieza flotando y sin soporte se queda pegada a la película.

    El cuello es más sutil de lo que parece. La sección **mínima** de una pieza
    suele ser su punta, que no sostiene nada: informarla sería medir la forma y
    no el riesgo. Aquí se mide dónde la pieza está más solicitada, con la
    relación `volumen por encima / área de la sección` — milímetros de columna
    equivalente, un sustituto de la tensión en esa sección— y la sección mínima
    se restringe a capas que carguen algo de peso.
    """
    islands: list[dict[str, Any]] = []
    areas: list[float] = []
    previous = np.zeros(solid.shape[:2], dtype=bool)
    started = False
    for k in range(solid.shape[2]):
        layer = solid[:, :, k]
        areas.append(float(layer.sum()) * pitch ** 2)
        if layer.any():
            if not started:
                # Primera capa con material: se apoya en la plataforma, no flota.
                # Saltarla es necesario, pero cuidado — la condición no puede ser
                # "la capa anterior está vacía", porque entonces una pieza que
                # reaparece tras un hueco tampoco contaría, y eso es justo una
                # isla de verdad. Lo que distingue a la base es ser la primera.
                started = True
            else:
                labels, count = ndimage.label(layer)
                for index in range(1, count + 1):
                    component = labels == index
                    if not (component & previous).any():
                        islands.append({
                            "z_mm": round(float(origin[2] + k * pitch), 4),
                            "area_mm2": round(float(component.sum()) * pitch ** 2, 4),
                        })
        previous = layer

    area = np.asarray(areas, dtype=float)
    volume_above = (np.cumsum(area[::-1])[::-1] - area) * pitch
    total = float(area.sum()) * pitch
    carrying = np.flatnonzero((area > 0) & (volume_above >= LOAD_BEARING_FRACTION * total))

    def _at(index: int) -> dict[str, Any]:
        return {
            "area_mm2": round(float(area[index]), 4),
            "z_mm": round(float(origin[2] + index * pitch), 4),
            "volume_above_mm3": round(float(volume_above[index]), 4),
            "load_ratio_mm": round(float(volume_above[index] / area[index]), 4),
        }

    if carrying.size:
        neck = _at(int(carrying[np.argmin(area[carrying])]))
        worst = _at(int(carrying[np.argmax(volume_above[carrying] / area[carrying])]))
    else:
        neck = worst = {"area_mm2": 0.0, "z_mm": 0.0,
                        "volume_above_mm3": 0.0, "load_ratio_mm": 0.0}
    return {
        "islands": {"count": len(islands), "worst": islands[:5]},
        "min_cross_section": neck,
        "worst_section": worst,
        "layers": int((area > 0).sum()),
    }


