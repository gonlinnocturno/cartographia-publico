"""Los adaptadores DCC del puerto de fractura y la CLI que los usa.

Separado de `test_fracture_port.py` a propósito: allí se prueba el contrato y el
proveedor propio, que son núcleo; aquí, lo que envuelve aplicaciones externas.
Ninguno de estos tests necesita Houdini ni Blender instalados — comprobar que un
adaptador ausente *responde* en vez de estallar es justo el invariante que hace
que el pipeline siga funcionando sin ellos.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import trimesh  # noqa: E402

from cartographia_generator.fracture import (  # noqa: E402
    FractureRequest,
    FractureResult,
    check_report,
    get,
    names,
)

from test_fracture_port import _source_mesh  # noqa: E402


class AdapterTests(unittest.TestCase):
    """Los adaptadores DCC: registrados fuera del núcleo y medidos en disco."""

    def setUp(self) -> None:
        import fracture_adapters

        self.mod = fracture_adapters

    def test_dcc_adapters_register_themselves_outside_the_core(self) -> None:
        self.assertIn("houdini", names())
        self.assertIn("blender", names())

    def test_an_adapter_without_its_executable_is_simply_unavailable(self) -> None:
        """Nunca lanza al preguntar: `resolve` depende de que responda."""
        for name in ("houdini", "blender"):
            with self.subTest(provider=name):
                self.assertIsInstance(get(name).available(), bool)

    def test_the_houdini_command_carries_the_request_verbatim(self) -> None:
        request = FractureRequest(
            source=Path("/src/temple.obj"), output_dir=Path("/out"),
            pieces=25, seed=7, voxel=0.03, detail=0.05,
        )
        cmd = self.mod.HoudiniFractureProvider().command(request, Path("/bin/hython"))
        for token in ("--pieces", "25", "--seed", "7", "--voxel", "0.03", "--detail"):
            self.assertIn(token, cmd)

    def test_measure_pieces_reads_the_disk_instead_of_trusting_the_script(self) -> None:
        """Un STL vacío no puede pasar por pieza buena."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            trimesh.creation.box(extents=(2, 2, 2)).export(out / "bit_00.stl")
            (out / "bit_01.stl").write_text("", encoding="utf-8")
            pieces = self.mod.measure_pieces(out)
            self.assertEqual(len(pieces), 2)
            self.assertTrue(pieces[0].ok)
            self.assertTrue(pieces[0].watertight)
            self.assertFalse(pieces[1].ok)

    def test_a_legacy_stl_folder_translates_into_a_valid_report(self) -> None:
        """Las 25 piezas ya generadas encajan en el contrato sin regenerarlas."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for i in range(3):
                trimesh.creation.icosphere(subdivisions=1).export(out / f"bit_{i:02d}.stl")
            request = FractureRequest(source=Path("legacy.obj"), output_dir=out, pieces=3)
            report = FractureResult(
                provider="houdini", request=request, pieces=self.mod.measure_pieces(out)
            ).as_report()
            check_report(report)
            self.assertEqual(report["pieces_exported"], 3)


class CliTests(unittest.TestCase):
    def test_the_cli_lists_providers_without_touching_any_dcc(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "fracture.py"), "--list"],
            capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name in ("voxel", "houdini", "blender"):
            self.assertIn(name, proc.stdout)

    def test_the_cli_writes_a_report_that_satisfies_the_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = _source_mesh(Path(tmp) / "soup.obj")
            out = Path(tmp) / "bits"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "fracture.py"),
                 "--source", str(source), "-o", str(out),
                 "--pieces", "3", "--voxel", "0.9"],
                capture_output=True, text=True, timeout=600,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads((out / "fracture_report.json").read_text(encoding="utf-8"))
            check_report(report)
            self.assertEqual(report["provider"], "voxel")
            self.assertIn("CARTOGRAPHIA_FRACTURE", proc.stdout)


if __name__ == "__main__":
    unittest.main()
