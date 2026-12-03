"""Invariantes de la arquitectura hexagonal del núcleo.

`docs/ARCHITECTURE.md` declara dos reglas de dependencia. Un documento no las
hace cumplir; estos tests sí. Si alguien importa Blender en el núcleo o invierte
la dirección de las capas, el gate se pone rojo.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "src" / "cartographia_generator"

# Capas del núcleo, de dentro afuera. Un módulo solo puede importar de los que
# tiene por debajo: si `shapes` importara de `cli`, la dirección se invierte y
# el núcleo deja de ser reutilizable.
LAYERS = {
    "utils": set(),
    "recipe": {"utils"},
    "shapes": {"utils"},
    "strategies": {"utils", "recipe"},
    "plan": {"utils", "recipe", "strategies"},
    "export": {"utils"},
    "voxelize": {"utils", "shapes", "export"},
    "geometry": {"shapes", "voxelize", "export"},
    # `printability` es una hoja igual que `fracture`: mide mallas y no depende
    # de nada del núcleo. `selection` la usa como criterio de descarte (4.5).
    "printability": set(),
    "selection": {"utils", "recipe", "plan", "geometry", "printability"},
    "cli": {"utils", "recipe", "plan", "geometry", "selection", "export"},
    # Puerto de fractura: es una hoja. Depende de `utils` y de nada más del
    # núcleo, y nadie del núcleo depende de él. Esa es justo la propiedad que lo
    # hace sustituible sin efectos colaterales.
    "fracture": {"utils"},
}

DCC_MODULES = ("bpy", "hou", "unreal", "pymxs")


def _local_imports(path: Path, *, package_depth: int = 0) -> set[str]:
    """Módulos hermanos que importa `path`.

    `package_depth` es cuántos niveles de paquete hay entre el fichero y la raíz
    del núcleo: dentro de `fracture/`, un `from ..utils import x` (nivel 2) sale
    del paquete y apunta a un hermano del núcleo, mientras que un
    `from .contract import y` (nivel 1) es interno y no cuenta como dependencia
    de capa.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    outward = package_depth + 1
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == outward:
            found.add(node.module.split(".")[0])
    return found


class HexagonalCoreTests(unittest.TestCase):
    def test_the_core_never_imports_a_dcc(self) -> None:
        """La regla número uno: el núcleo corre sin Blender, Houdini ni Unreal.

        Es lo que permite que la CI valide geometría en Ubuntu sin licencias.
        """
        for path in CORE.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names: list[str] = []
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    with self.subTest(file=path.name, module=name):
                        self.assertNotIn(name, DCC_MODULES)

    def test_layer_dependencies_point_inwards(self) -> None:
        for module, allowed in LAYERS.items():
            path = CORE / f"{module}.py"
            if path.is_file():
                with self.subTest(module=module):
                    extra = _local_imports(path) - allowed - {module}
                    self.assertEqual(
                        extra, set(),
                        f"{module}.py importa {sorted(extra)}, fuera de su capa",
                    )
                continue
            package = CORE / module
            if not package.is_dir():
                continue
            for member in sorted(package.glob("*.py")):
                with self.subTest(module=f"{module}/{member.name}"):
                    extra = _local_imports(member, package_depth=1) - allowed - {module}
                    self.assertEqual(
                        extra, set(),
                        f"{module}/{member.name} importa {sorted(extra)}, fuera de su capa",
                    )

    def test_every_core_module_is_declared_in_a_layer(self) -> None:
        """Un módulo nuevo sin capa declarada no se comprueba: eso es el agujero.

        Sin este test, añadir `fracture/` habría pasado sin que ninguna regla de
        dependencia le aplicara.
        """
        for path in sorted(CORE.glob("*.py")):
            if path.name in {"__init__.py", "__main__.py"}:
                continue
            with self.subTest(module=path.name):
                self.assertIn(path.stem, LAYERS)
        for path in sorted(p for p in CORE.iterdir() if p.is_dir()):
            if path.name == "__pycache__":
                continue
            with self.subTest(package=path.name):
                self.assertIn(path.name, LAYERS)

    def test_the_facade_keeps_the_public_api(self) -> None:
        """La división de geometry.py fue interna: la API pública no cambia."""
        from cartographia_generator import geometry
        for name in ("build_mesh", "mesh_report", "export_mesh"):
            with self.subTest(symbol=name):
                self.assertTrue(hasattr(geometry, name))

    def test_no_core_module_grows_past_the_review_threshold(self) -> None:
        """geometry.py llegó a 383 líneas y se volvió caro de tocar.

        No es una regla de estilo: es un aviso temprano de que un módulo está
        acumulando **responsabilidades distintas**. Si uno lo supera, divídelo o
        añade una excepción razonada aquí — nunca subas el límite general para
        silenciar un caso.
        """
        limit = 300
        # Excepción deliberada: `strategies.py` no acumula responsabilidades,
        # contiene doce implementaciones **paralelas** de la misma interfaz, una
        # por categoría. Dividirlo daría doce ficheros de treinta líneas sin
        # ganar nada. Es "una cosa hecha doce veces", no "doce cosas".
        exempt = {"strategies.py": "doce estrategias paralelas de la misma interfaz"}
        for path in sorted(CORE.rglob("*.py")):
            if path.name in exempt or "__pycache__" in path.parts:
                continue
            with self.subTest(module=path.name):
                self.assertLessEqual(
                    len(path.read_text(encoding="utf-8").splitlines()), limit,
                )


if __name__ == "__main__":
    unittest.main()
