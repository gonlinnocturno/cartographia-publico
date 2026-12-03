"""Invariantes de la comprobación de agentes (regla del usuario, 2026-08-09).

Lo que se protege es que la comprobación **no mienta**, porque una comprobación
que grita en falso deja de leerse y una que calla de más no sirve para nada. Los
dos casos de aquí salieron de fallos reales de la primera versión.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from agents_check import (  # noqa: E402
    ACTIVE_HOURS,
    COORDINATION_FILES,
    collisions,
)


class CollisionTests(unittest.TestCase):
    def test_coordination_files_are_separated_from_code(self) -> None:
        """Si se mezclan, cada comprobación grita y nadie la lee.

        `CHANGELOG.md` lo toca todo agente en cada sesión: señalarlo igual que un
        conflicto real en `selection.py` haría inútil el aviso.
        """
        result = collisions(
            {"CHANGELOG.md", "src/a.py"}, {"CHANGELOG.md", "src/a.py", "otro.py"}
        )
        self.assertEqual(result["coordination"], ["CHANGELOG.md"])
        self.assertEqual(result["code"], ["src/a.py"])

    def test_no_overlap_gives_no_findings(self) -> None:
        result = collisions({"a.py"}, {"b.py"})
        self.assertEqual(result["coordination"], [])
        self.assertEqual(result["code"], [])

    def test_the_three_append_only_files_are_the_declared_set(self) -> None:
        """Si alguien añade uno, que sea una decisión y no un descuido."""
        self.assertEqual(
            COORDINATION_FILES,
            frozenset({"CHANGELOG.md", "docs/ROADMAP.md", "docs/TRASPASOS.md"}),
        )

    def test_the_activity_window_stays_within_a_working_session(self) -> None:
        """Con 48 h la salida se llenó de ramas muertas de hace dos días.

        Una de ellas llegó a inventar una colisión de código. El reloj es el
        único criterio que las distingue: la fusión con squash cambia el parche,
        así que por diff siguen apareciendo "por delante" para siempre.
        """
        self.assertLessEqual(ACTIVE_HOURS, 24)


class MergeBaseTests(unittest.TestCase):
    """El fallo que motivó la herramienta: comparar con dos puntos."""

    def test_two_dot_diff_attributes_foreign_files_and_three_dot_does_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Un hook (pre-push) exporta GIT_DIR/GIT_WORK_TREE: heredados, `git init`
            # reinicializaria el repositorio REAL y lo dejaria con core.bare=true.
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            run = lambda *a: subprocess.run(  # noqa: E731
                ["git", *a], cwd=repo, capture_output=True, text=True, check=True, env=env
            )
            run("init", "-q", "-b", "main")
            run("config", "user.email", "t@t")
            run("config", "user.name", "t")
            (repo / "base.txt").write_text("base\n")
            run("add", "-A"), run("commit", "-qm", "base")

            run("checkout", "-qb", "rama")
            (repo / "mio.txt").write_text("mio\n")
            run("add", "-A"), run("commit", "-qm", "mio")

            run("checkout", "-q", "main")
            (repo / "de_otro.txt").write_text("otro\n")
            run("add", "-A"), run("commit", "-qm", "otro agente")

            two = run("diff", "--name-only", "main", "rama")
            three = run("diff", "--name-only", "main...rama")
            # Dos puntos culpa a la rama de un fichero que nunca tocó.
            self.assertIn("de_otro.txt", two.stdout)
            self.assertNotIn("de_otro.txt", three.stdout)
            self.assertIn("mio.txt", three.stdout)


class CliTests(unittest.TestCase):
    def test_it_runs_offline_without_touching_the_network(self) -> None:
        done = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "agents_check.py"),
             "--no-fetch", "--json"],
            cwd=ROOT, capture_output=True, text=True, timeout=300,
        )
        self.assertIn(done.returncode, (0, 1))
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
