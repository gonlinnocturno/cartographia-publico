"""Tests de `tools/preview_render.py` y `tools/artistic_metrics.py`.

Ambas herramientas son puro Python (numpy/Pillow/scipy/trimesh): funcionan en
sesiones sin Blender/Houdini/Unreal, que es justo su motivo de existir.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from artistic_metrics import metrics_for, variant_divergence  # noqa: E402
from preview_render import contact_sheet, render_mesh, silhouette_mask  # noqa: E402


def _slab(height: float = 1.0) -> trimesh.Trimesh:
    """Losa plana: imprimible y watertight, pero artísticamente vacía."""
    return trimesh.creation.box(extents=(30.0, 30.0, height))


def _composed() -> trimesh.Trimesh:
    """Peana con salientes: la misma losa, pero con algo que mirar."""
    parts = [_slab(1.0)]
    for index, (x, y, radius) in enumerate(((-8, -6, 4.0), (7, 4, 5.5), (2, -9, 3.0))):
        blob = trimesh.creation.icosphere(subdivisions=2, radius=radius)
        blob.apply_translation((x, y, 0.5 + radius * 0.55))
        parts.append(blob)
    return trimesh.util.concatenate(parts)


class PreviewRenderTests(unittest.TestCase):
    def test_render_is_deterministic_and_paints_the_mesh(self) -> None:
        mesh = _composed()
        first = render_mesh(mesh, size=96, supersample=1)
        second = render_mesh(mesh, size=96, supersample=1)
        self.assertEqual(first.size, (96, 96))
        self.assertEqual(first.tobytes(), second.tobytes())
        pixels = np.asarray(first)
        # Hay fondo y hay pieza: no es una imagen uniforme.
        self.assertGreater(len(np.unique(pixels.reshape(-1, 3), axis=0)), 8)

    def test_render_rejects_absurd_arguments(self) -> None:
        mesh = _slab()
        with self.assertRaises(ValueError):
            render_mesh(mesh, size=4)
        with self.assertRaises(ValueError):
            render_mesh(mesh, supersample=0)

    def test_silhouette_mask_area_grows_with_added_volume(self) -> None:
        flat = silhouette_mask(_slab(), resolution=128)
        composed = silhouette_mask(_composed(), resolution=128)
        self.assertGreater(int(composed.sum()), int(flat.sum()))

    def test_contact_sheet_holds_every_tile(self) -> None:
        tiles = [(f"pieza_{i}", render_mesh(_slab(), size=48, supersample=1)) for i in range(5)]
        sheet = contact_sheet(tiles, columns=3)
        self.assertGreaterEqual(sheet.width, 3 * 48)
        self.assertGreaterEqual(sheet.height, 2 * 48)
        with self.assertRaises(ValueError):
            contact_sheet([])


class ArtisticMetricsTests(unittest.TestCase):
    def test_flat_slab_scores_below_composed_piece(self) -> None:
        """El caso que motiva 2.5: una losa pasa watertight pero no vale nada."""
        slab = metrics_for(_slab(), resolution=128)
        composed = metrics_for(_composed(), resolution=128)
        self.assertLess(slab["artistic_score"], composed["artistic_score"])
        self.assertLess(slab["feature_coverage"], composed["feature_coverage"])

    def test_uniform_slab_has_no_surface_relief(self) -> None:
        values = metrics_for(_slab(2.0), resolution=128)
        self.assertLess(values["surface_relief_ratio"], 0.05)
        self.assertLess(values["artistic_score"], 40.0)

    def test_undulated_full_coverage_surface_is_not_false_flagged(self) -> None:
        """Regresión del fallo de mi propia métrica: medir el relieve solo como
        'saliente sobre peana estrecha' daba ~0 a cualquier superficie de
        cobertura total, incluida una bien ondulada."""
        size = 40
        x = np.linspace(0.0, 4.0 * np.pi, size)
        heights = 3.0 + 1.9 * np.outer(np.sin(x), np.cos(x))
        vertices: list[list[float]] = []
        faces: list[list[int]] = []
        for i in range(size - 1):
            for j in range(size - 1):
                base = len(vertices)
                for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    vertices.append([float(i + di), float(j + dj), float(heights[i + di, j + dj])])
                faces.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])
        top = trimesh.Trimesh(vertices=np.asarray(vertices), faces=np.asarray(faces))
        undulated = trimesh.util.concatenate([top, trimesh.creation.box(
            extents=(float(size - 1), float(size - 1), 1.0),
        ).apply_translation(((size - 1) / 2.0, (size - 1) / 2.0, 0.5))])

        values = metrics_for(undulated, resolution=128)
        flat = metrics_for(_slab(3.0), resolution=128)
        self.assertGreater(values["surface_relief_ratio"], flat["surface_relief_ratio"])

    def test_variant_divergence_detects_clones(self) -> None:
        one = metrics_for(_composed(), resolution=96)
        self.assertEqual(variant_divergence(one, one), 0.0)
        self.assertGreater(variant_divergence(one, metrics_for(_slab(), resolution=96)), 0.1)


if __name__ == "__main__":
    unittest.main()
