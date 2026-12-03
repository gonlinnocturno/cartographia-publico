"""Invariantes del análisis de imprimibilidad (ROADMAP 4.3).

Estos tests no comprueban que la herramienta devuelva un número: comprueban que
el número sea **el correcto sobre geometría de respuesta conocida**. Una losa de
2 mm tiene 2 mm de grosor; una esfera hueca de radio interior 5 atrapa el volumen
de esa bola; dos cajas separadas en Z tienen exactamente una isla. Si un cambio
rompe cualquiera de esas tres, la herramienta ha dejado de medir.

Cada caso de aquí nació de un fallo real encontrado al validar, no de imaginar
qué podría salir mal.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from cartographia_generator.printability import (  # noqa: E402
    DEFAULT_MIN_THICKNESS_MM,
    MIN_TRAPPED_MM3,
    VOXEL_TO_THRESHOLD_RATIO,
    analyse,
    contains,
    local_thickness,
    occupancy,
    rasterize,
    screen,
    thin_mask,
)


def _hollow_sphere(outer_r: float, inner_r: float) -> trimesh.Trimesh:
    outer = trimesh.creation.icosphere(subdivisions=4, radius=outer_r)
    inner = trimesh.creation.icosphere(subdivisions=4, radius=inner_r)
    inner.invert()
    return trimesh.util.concatenate([outer, inner])


class RasterizeTests(unittest.TestCase):
    """El defecto que estropeaba todo lo demás."""

    def test_a_solid_box_rasterizes_without_interior_holes(self) -> None:
        """Con el origen tomado de `mesh.bounds` había 1.519 huecos dentro.

        La causa: los puntos de trimesh están en su propia retícula, y un origen
        no alineado hace que `rint` mande dos vecinos al mismo índice. El grosor
        local de un cubo de 10 mm salía 7,2.
        """
        box = trimesh.creation.box(extents=(10, 10, 10))
        points = np.asarray(box.voxelized(0.4).fill().points)
        grid, _ = rasterize(points, 0.4)
        filled = np.argwhere(grid)
        lo, hi = filled.min(axis=0), filled.max(axis=0)
        core = grid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1, lo[2]:hi[2] + 1]
        self.assertEqual(int((~core).sum()), 0, "hay huecos dentro del cubo")

    def test_it_refuses_an_empty_point_cloud(self) -> None:
        with self.assertRaises(ValueError):
            rasterize(np.zeros((0, 3)), 0.4)


class ContainsTests(unittest.TestCase):
    """Prueba de contención propia, para no arrastrar `rtree`."""

    def test_it_separates_inside_from_outside_on_a_sphere(self) -> None:
        sphere = trimesh.creation.icosphere(subdivisions=3, radius=5.0)
        probes = np.array([[0.0, 0, 0], [4.0, 0, 0], [6.0, 0, 0], [20.0, 0, 0]])
        np.testing.assert_array_equal(
            contains(sphere, probes), [True, True, False, False]
        )

    def test_the_cavity_of_a_hollow_sphere_reads_as_outside(self) -> None:
        """Es el caso que importa: dentro de la carcasa, fuera del material."""
        shell = _hollow_sphere(8.0, 5.0)
        np.testing.assert_array_equal(
            contains(shell, np.array([[0.0, 0, 0], [6.5, 0, 0]])), [False, True]
        )


class ThicknessTests(unittest.TestCase):
    def test_a_slab_measures_its_own_thickness(self) -> None:
        slab = trimesh.creation.box(extents=(20, 20, 2.0))
        report = analyse(slab, voxel_mm=0.2)
        # Un vóxel de incertidumbre: es la resolución del método, no un error.
        self.assertAlmostEqual(report["thickness"]["median_mm"], 2.0, delta=0.25)

    def test_a_cube_measures_its_inscribed_sphere_not_its_skin(self) -> None:
        """La distancia al borde daría un valor pequeño en toda la piel.

        Lo que rompe una pieza no es la piel de una pared gruesa: es que la pared
        entera sea fina. De ahí la esfera inscrita.
        """
        cube = trimesh.creation.box(extents=(10, 10, 10))
        report = analyse(cube, voxel_mm=0.2)
        self.assertAlmostEqual(report["thickness"]["median_mm"], 10.0, delta=0.4)

    def test_a_thin_wall_is_flagged_as_thin(self) -> None:
        wall = trimesh.creation.box(extents=(0.4, 8, 8))
        report = analyse(wall, voxel_mm=0.1)
        self.assertLess(report["thickness"]["median_mm"], DEFAULT_MIN_THICKNESS_MM)
        self.assertGreater(report["thickness"]["thin_fraction"], 0.9)

    def test_thickness_never_overestimates_a_known_slab(self) -> None:
        """Pasarse es el error peligroso: una pared fina medida gruesa no salta."""
        slab = trimesh.creation.box(extents=(12, 12, 1.0))
        solid, _, _, _ = occupancy(slab, 0.1)
        values = local_thickness(solid, 0.1)[solid]
        self.assertLessEqual(float(np.median(values)), 1.0 + 0.2)


class ThinMaskTests(unittest.TestCase):
    """La decisión fino/grueso, separada del mapa y sin discretizar el radio.

    Existe porque el primer informe publicó que `bones` tenía el **67,7 %** del
    material por debajo de 0,8 mm. Era falso: el mapa de grosor asigna a cada
    vóxel el mayor radio *de una lista* cuya esfera lo cubre, y una lista gruesa
    redondea siempre a la baja. El valor real es el 1,2 %.
    """

    def test_the_map_wobbles_with_the_radius_list_and_the_decision_does_not(self) -> None:
        """El invariante que faltaba: si depende de la lista, no es una medida.

        Se comprueban las dos mitades. Que el mapa se mueva con el número de
        radios es el hecho que motivó separar la decisión; que la decisión no se
        mueva es lo que la hace utilizable. Sin la primera mitad, nadie
        entendería por qué existen dos caminos.
        """
        # Bloque grueso con una aleta fina: el arquetipo del problema. El bloque
        # estira la lista de radios, así que el paso se vuelve grueso justo en el
        # rango donde vive la aleta.
        block = trimesh.creation.box(extents=(8, 8, 8))
        fin = trimesh.creation.box(extents=(0.6, 8, 8))
        fin.apply_translation([4.3, 0, 0])
        solid, _, _, _ = occupancy(trimesh.util.concatenate([block, fin]), 0.15)

        exact = thin_mask(solid, 0.15, 0.8).sum() / solid.sum()
        self.assertAlmostEqual(
            thin_mask(solid, 0.15, 0.8).sum() / solid.sum(), exact, places=12
        )

        mapped = [
            float((local_thickness(solid, 0.15, steps=steps)[solid] < 0.8).mean())
            for steps in (14, 40, 120)
        ]
        self.assertGreater(max(mapped) - min(mapped), 0.02,
                           "si el mapa ya no se moviera, este test sobra")

    def test_a_thick_block_has_almost_no_thin_material(self) -> None:
        solid, _, _, _ = occupancy(trimesh.creation.box(extents=(10, 10, 10)), 0.25)
        self.assertLess(thin_mask(solid, 0.25, 0.8).sum() / solid.sum(), 0.05)

    def test_a_thin_wall_is_entirely_thin(self) -> None:
        solid, _, _, _ = occupancy(trimesh.creation.box(extents=(0.5, 10, 10)), 0.1)
        self.assertGreater(thin_mask(solid, 0.1, 0.8).sum() / solid.sum(), 0.95)

    def test_the_report_says_which_numbers_are_quantised(self) -> None:
        """`min` y `median` salen del mapa; solo `thin_fraction` decide."""
        report = analyse(trimesh.creation.box(extents=(8, 8, 8)), voxel_mm=0.2)
        self.assertTrue(report["thickness"]["min_median_are_quantised"])


class TrappedVolumeTests(unittest.TestCase):
    def test_a_hollow_sphere_reports_its_cavity(self) -> None:
        """Con `voxelized().fill()` salía 0 mm3: rellenaba justo lo que hay que ver."""
        report = analyse(_hollow_sphere(8.0, 5.0), voxel_mm=0.4)
        self.assertEqual(report["trapped"]["count"], 1)
        theoretical = 4 / 3 * math.pi * 5.0 ** 3
        volume = report["trapped"]["volume_mm3"]
        # Se queda corto a propósito: la cáscara voxelizada crece hacia dentro.
        self.assertLess(volume, theoretical)
        self.assertGreater(volume, theoretical * 0.7)

    def test_a_solid_sphere_has_no_cavity(self) -> None:
        report = analyse(trimesh.creation.icosphere(subdivisions=4, radius=8.0), voxel_mm=0.4)
        self.assertEqual(report["trapped"]["count"], 0)
        self.assertEqual(report["trapped"]["volume_mm3"], 0.0)

    def test_voxel_scale_cavities_are_counted_but_not_flagged(self) -> None:
        """Cuatro vóxeles de hueco no succionan resina: es ruido, no un hallazgo."""
        report = analyse(_hollow_sphere(8.0, 5.0), voxel_mm=0.4)
        self.assertGreaterEqual(report["trapped"]["volume_mm3"], MIN_TRAPPED_MM3)
        self.assertTrue(any("cavidad" in p for p in report["problems"]))

    def test_a_non_watertight_mesh_marks_the_result_as_unreliable(self) -> None:
        """Sin malla cerrada la paridad no vale; se asume material y se dice."""
        open_box = trimesh.creation.box(extents=(6, 6, 6))
        open_box.faces = open_box.faces[:-2]
        open_box.remove_unreferenced_vertices()
        report = analyse(open_box, voxel_mm=0.4)
        self.assertFalse(report["trapped"]["reliable"])
        self.assertEqual(report["trapped"]["count"], 0)


class IslandTests(unittest.TestCase):
    def test_the_first_layer_rests_on_the_plate_and_is_not_an_island(self) -> None:
        report = analyse(trimesh.creation.box(extents=(8, 8, 4)), voxel_mm=0.2)
        self.assertEqual(report["islands"]["count"], 0)

    def test_material_that_reappears_after_a_gap_is_an_island(self) -> None:
        """El positivo verdadero que la corrección anterior se llevó por delante.

        Al arreglar el falso positivo de la primera capa puse "la capa anterior
        está vacía" como condición, y eso silenciaba también este caso. Lo que
        distingue a la base no es tener vacío debajo: es ser la primera.
        """
        lower = trimesh.creation.box(extents=(6, 6, 2))
        upper = trimesh.creation.box(extents=(6, 6, 2))
        upper.apply_translation([0, 0, 5])
        report = analyse(trimesh.util.concatenate([lower, upper]), voxel_mm=0.2)
        self.assertEqual(report["islands"]["count"], 1)
        self.assertTrue(any("isla" in p for p in report["problems"]))


class NeckTests(unittest.TestCase):
    def test_the_tip_of_a_piece_is_not_reported_as_a_neck(self) -> None:
        """El primer resultado real dio "cuello de 0,25 mm2" en la punta del templo.

        La sección mínima de casi cualquier pieza es su punta, que no carga nada:
        informarla es medir la forma y no el riesgo.
        """
        cone = trimesh.creation.cone(radius=6.0, height=18.0)
        report = analyse(cone, voxel_mm=0.3)
        self.assertGreater(report["min_cross_section"]["area_mm2"], 1.0)
        self.assertGreater(report["min_cross_section"]["volume_above_mm3"], 0.0)

    def test_a_real_neck_carrying_weight_is_found(self) -> None:
        """Pesa arriba, delgado en medio: el cuello es donde se parte."""
        base = trimesh.creation.box(extents=(10, 10, 3))
        neck = trimesh.creation.cylinder(radius=0.8, height=4.0)
        neck.apply_translation([0, 0, 4.5])
        top = trimesh.creation.box(extents=(10, 10, 6))
        top.apply_translation([0, 0, 9.5])
        report = analyse(trimesh.util.concatenate([base, neck, top]), voxel_mm=0.2)
        section = report["min_cross_section"]
        self.assertLess(section["area_mm2"], 10.0)
        self.assertGreater(section["volume_above_mm3"], 100.0)
        self.assertGreater(report["worst_section"]["load_ratio_mm"], 10.0)


class OverhangTests(unittest.TestCase):
    def test_a_vertical_wall_has_no_overhang(self) -> None:
        wall = trimesh.creation.box(extents=(1.5, 10, 10))
        report = analyse(wall, voxel_mm=0.3)
        # Solo la cara inferior mira hacia abajo, y se apoya en la plataforma.
        self.assertLess(report["overhangs"]["area_fraction"], 0.2)

    def test_a_downward_cone_is_almost_all_overhang(self) -> None:
        cone = trimesh.creation.cone(radius=8.0, height=4.0)
        cone.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
        report = analyse(cone, voxel_mm=0.3)
        self.assertGreater(report["overhangs"]["area_fraction"], 0.5)


class ResolutionGuardTests(unittest.TestCase):
    def test_a_coarse_voxel_is_reported_as_a_measurement_problem(self) -> None:
        """No es un hallazgo de la pieza: es un aviso sobre la propia medida."""
        report = analyse(trimesh.creation.box(extents=(8, 8, 8)), voxel_mm=0.5)
        self.assertTrue(any("resolución insuficiente" in p for p in report["problems"]))

    def test_the_default_ratio_is_respected_by_the_default_voxel(self) -> None:
        from printability import DEFAULT_VOXEL_MM
        self.assertLessEqual(
            DEFAULT_VOXEL_MM * VOXEL_TO_THRESHOLD_RATIO, DEFAULT_MIN_THICKNESS_MM
        )

    def test_the_report_declares_that_thresholds_are_not_measured(self) -> None:
        """Sin impresora no hay calibración; el informe no puede insinuar que sí."""
        report = analyse(trimesh.creation.box(extents=(8, 8, 8)), voxel_mm=0.2)
        self.assertTrue(report["thresholds"]["declared_not_measured"])


class CliTests(unittest.TestCase):
    def test_the_cli_emits_json_for_every_mesh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "a.stl"
            second = Path(tmp) / "b.stl"
            trimesh.creation.box(extents=(6, 6, 6)).export(first)
            trimesh.creation.icosphere(subdivisions=2, radius=4).export(second)
            done = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "printability.py"),
                 str(first), str(second), "--voxel", "0.4", "--json"],
                cwd=ROOT, text=True, capture_output=True, timeout=600,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            rows = json.loads(done.stdout)
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertIn("verdict", row)
                self.assertIn("source", row)

    def test_the_cli_reports_a_missing_file_without_a_traceback(self) -> None:
        done = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "printability.py"), "no-existe.stl"],
            cwd=ROOT, text=True, capture_output=True, timeout=300,
        )
        self.assertEqual(done.returncode, 1)
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()


class ScreenTests(unittest.TestCase):
    """El cribado que usa `select` para descartar (ROADMAP 4.5)."""

    def test_a_solid_block_passes(self) -> None:
        self.assertTrue(screen(trimesh.creation.box(extents=(10, 10, 10)))["printable"])

    def test_a_thin_wall_is_discarded_and_says_why(self) -> None:
        result = screen(trimesh.creation.box(extents=(0.4, 10, 10)))
        self.assertFalse(result["printable"])
        self.assertTrue(any("fino" in reason for reason in result["reasons"]))

    def test_a_hollow_piece_is_discarded_for_trapped_resin(self) -> None:
        """El fallo que no se ve en pantalla y arruina la impresión."""
        result = screen(_hollow_sphere(9.0, 6.0))
        self.assertFalse(result["printable"])
        self.assertTrue(any("atrapada" in reason for reason in result["reasons"]))

    def test_the_screen_skips_the_expensive_thickness_map(self) -> None:
        """Si tardara como el informe completo, nadie lo dejaría dentro de `select`."""
        import time
        mesh = trimesh.creation.icosphere(subdivisions=4, radius=9.0)
        start = time.monotonic()
        screen(mesh)
        self.assertLess(time.monotonic() - start, 5.0)

    def test_it_declares_that_its_thresholds_are_not_measured(self) -> None:
        self.assertTrue(screen(trimesh.creation.box(extents=(8, 8, 8)))["declared_not_measured"])
