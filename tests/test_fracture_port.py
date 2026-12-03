"""Invariantes del puerto de fractura.

Lo que estos tests protegen no es "que la fractura funcione": es que **cambiar
de herramienta no obligue a cambiar nada más**. Por eso comprueban el contrato,
el registro y el proveedor propio por separado, y no solo que salgan STL. Los
adaptadores DCC, que envuelven aplicaciones externas, van en
`test_fracture_adapters.py`.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import trimesh  # noqa: E402

from cartographia_generator.fracture import (  # noqa: E402
    REPORT_SCHEMA,
    FractureError,
    FracturePiece,
    FractureProvider,
    FractureRequest,
    FractureResult,
    check_report,
    get,
    names,
    register,
    resolve,
    unregister,
)


def _source_mesh(path: Path) -> Path:
    """Fuente de prueba deliberadamente fea: dos cajas solapadas, no estanca.

    Una esfera perfecta no probaría nada. Lo que se fractura de verdad son
    modelos descargados: sopa de superficies, varias componentes y agujeros.
    """
    a = trimesh.creation.box(extents=(20.0, 8.0, 8.0))
    b = trimesh.creation.box(extents=(8.0, 8.0, 16.0))
    b.apply_translation([4.0, 0.0, 4.0])
    soup = trimesh.util.concatenate([a, b])
    soup.export(path)
    return path


class ContractTests(unittest.TestCase):
    def test_a_request_rejects_impossible_parameters(self) -> None:
        base = dict(source=Path("x.obj"), output_dir=Path("out"))
        for bad in (
            dict(pieces=1),
            dict(voxel=0.0),
            dict(detail=-1.0),
            dict(formats=()),
        ):
            with self.subTest(**bad):
                with self.assertRaises(FractureError):
                    FractureRequest(**base, **bad).validated()

    def test_the_report_carries_every_field_the_contract_promises(self) -> None:
        request = FractureRequest(source=Path("a.obj"), output_dir=Path("o"), pieces=2)
        result = FractureResult(
            provider="demo",
            request=request,
            pieces=(
                FracturePiece(index=0, path=Path("a.stl"), ok=True, watertight=True, components=1),
                FracturePiece(index=1, error="sin superficie"),
            ),
        )
        report = result.as_report()
        check_report(report)
        self.assertEqual(report["schema"], REPORT_SCHEMA)
        self.assertEqual(report["pieces_exported"], 1)
        # Los porcentajes son sobre piezas exportadas, no sobre las pedidas: una
        # pieza que no salió no puede contar como "no estanca".
        self.assertEqual(report["watertight_pct"], 100.0)

    def test_an_incomplete_report_is_rejected_with_the_missing_names(self) -> None:
        with self.assertRaises(FractureError) as ctx:
            check_report({"schema": REPORT_SCHEMA})
        self.assertIn("provider", str(ctx.exception))

    def test_a_foreign_schema_is_rejected(self) -> None:
        report = {k: None for k in ("provider", "source", "seed", "pieces_requested",
                                    "pieces_exported", "watertight_pct",
                                    "one_component_pct")}
        report["schema"] = "otra-cosa/9"
        report["pieces"] = []
        with self.assertRaises(FractureError):
            check_report(report)


class RegistryTests(unittest.TestCase):
    def test_the_native_provider_is_registered_out_of_the_box(self) -> None:
        self.assertIn("voxel", names())
        self.assertTrue(get("voxel").available())

    def test_the_native_provider_satisfies_the_protocol(self) -> None:
        self.assertIsInstance(get("voxel"), FractureProvider)

    def test_an_unknown_provider_says_which_ones_exist(self) -> None:
        with self.assertRaises(FractureError) as ctx:
            get("no-existe")
        self.assertIn("voxel", str(ctx.exception))

    def test_registering_twice_needs_an_explicit_replace(self) -> None:
        class Dummy:
            name = "dummy"

            def available(self) -> bool:
                return False

            def fracture(self, request):  # pragma: no cover - nunca se llama
                raise AssertionError

        try:
            register("dummy", Dummy)
            with self.assertRaises(FractureError):
                register("dummy", Dummy)
            register("dummy", Dummy, replace=True)
        finally:
            unregister("dummy")

    def test_resolve_skips_providers_that_cannot_run_here(self) -> None:
        """El caso real: Houdini no está instalado y el pipeline sigue."""
        class Absent:
            name = "absent"

            def available(self) -> bool:
                return False

            def fracture(self, request):  # pragma: no cover
                raise AssertionError

        try:
            register("absent", Absent, replace=True)
            self.assertEqual(resolve(["absent", "voxel"]).name, "voxel")
        finally:
            unregister("absent")

    def test_resolve_fails_loudly_when_nothing_is_available(self) -> None:
        with self.assertRaises(FractureError):
            resolve(["no-existe-tampoco"])


class VoxelProviderTests(unittest.TestCase):
    """El proveedor que no depende de ninguna aplicación externa."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.source = _source_mesh(cls.tmp / "soup.obj")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _run(self, out_name: str, **kwargs) -> dict:
        request = FractureRequest(
            source=self.source,
            output_dir=self.tmp / out_name,
            pieces=kwargs.pop("pieces", 4),
            seed=kwargs.pop("seed", 7),
            voxel=kwargs.pop("voxel", 0.8),
            **kwargs,
        )
        report = get("voxel").fracture(request).as_report()
        check_report(report)
        return report

    def test_it_produces_closed_single_component_pieces(self) -> None:
        report = self._run("run_a")
        self.assertEqual(report["pieces_exported"], 4)
        # El criterio de calidad del proyecto: estanco y de una sola componente.
        self.assertEqual(report["watertight_pct"], 100.0)
        self.assertEqual(report["one_component_pct"], 100.0)
        for piece in report["pieces"]:
            self.assertTrue(Path(piece["path"]).is_file())
            self.assertGreater(piece["volume"], 0.0)

    def test_the_same_seed_gives_byte_identical_pieces(self) -> None:
        """Determinismo, que es regla no negociable del proyecto."""
        first = self._run("det_a")
        second = self._run("det_b")
        for a, b in zip(first["pieces"], second["pieces"]):
            self.assertEqual(
                Path(a["path"]).read_bytes(), Path(b["path"]).read_bytes()
            )

    def test_a_different_seed_changes_the_break(self) -> None:
        first = self._run("seed_7")
        other = self._run("seed_99", seed=99)
        self.assertNotEqual(
            [round(p["volume"], 3) for p in first["pieces"]],
            [round(p["volume"], 3) for p in other["pieces"]],
        )

    def _volume_ratio(self, mesh: trimesh.Trimesh, name: str, **kwargs) -> float:
        source = self.tmp / f"{name}.obj"
        mesh.export(source)
        request = FractureRequest(
            source=source, output_dir=self.tmp / name,
            pieces=kwargs.pop("pieces", 4), voxel=kwargs.pop("voxel", 0.4), **kwargs,
        )
        total = sum(p.volume for p in get("voxel").fracture(request).pieces if p.ok)
        return total / float(abs(mesh.volume))

    def test_the_pieces_add_up_to_the_solid_without_losing_material(self) -> None:
        """Una fractura reparte el volumen; no lo inventa ni lo pierde.

        Se mide sobre una esfera y no sobre una caja **a propósito**: lo que este
        proyecto produce son mallas de marching cubes, curvas, no primitivas
        alineadas al eje. Medir la calibración contra la geometría que no se
        genera daría una conclusión que no aplica — y de hecho la dio, ver el test
        siguiente.
        """
        sphere = trimesh.creation.icosphere(subdivisions=4, radius=8.0)
        ratio = self._volume_ratio(sphere, "volume_sphere")
        self.assertGreater(ratio, 0.99)
        self.assertLess(ratio, 1.15)

    def test_the_surface_bias_correction_is_a_net_improvement(self) -> None:
        """Si alguien pone `SURFACE_BIAS` a cero, el error de volumen sube.

        Es lo que impide que la constante se toque «para probar» sin medir.
        """
        from cartographia_generator.fracture import grid as provider

        sphere = trimesh.creation.icosphere(subdivisions=4, radius=8.0)
        errors = {}
        original = provider.SURFACE_BIAS
        try:
            for bias in (0.0, original):
                provider.SURFACE_BIAS = bias
                errors[bias] = abs(self._volume_ratio(sphere, f"bias_{bias}") - 1.0)
        finally:
            provider.SURFACE_BIAS = original
        self.assertLess(errors[original], errors[0.0])

    def test_an_axis_aligned_box_is_the_known_worst_case(self) -> None:
        """La limitación queda escrita, no se descubre.

        Una caja con dimensiones múltiplo del vóxel tiene sus caras sobre la
        retícula, así que voxelizar apenas la engorda y la corrección no tiene
        nada que compensar: le quita material y baja de 1. Es el único caso
        conocido en que `SURFACE_BIAS` empeora el resultado, y se mantiene porque
        no es la geometría que el proyecto genera.

        Este test existe porque la calibración original se hizo **con una caja** y
        daba la conclusión contraria. Al corregir el alineado de la rejilla, la
        caja pasó a decir que la corrección era mala; la esfera y el templo, que
        era buena. Dejarlo medido evita repetir el error en los dos sentidos.
        """
        box = trimesh.creation.box(extents=(16.0, 10.0, 10.0))
        ratio = self._volume_ratio(box, "worst_case_box")
        self.assertLess(ratio, 1.0)
        self.assertGreater(ratio, 0.93)

    def test_asking_for_more_pieces_than_voxels_fails_with_advice(self) -> None:
        with self.assertRaises(FractureError) as ctx:
            self._run("too_many", pieces=500, voxel=6.0)
        self.assertIn("voxel", str(ctx.exception))

    def test_a_missing_source_is_reported_as_such(self) -> None:
        request = FractureRequest(
            source=self.tmp / "no-existe.obj", output_dir=self.tmp / "nada"
        )
        with self.assertRaises(FractureError):
            get("voxel").fracture(request)


if __name__ == "__main__":
    unittest.main()
