"""Invariantes de la capa de planificación: ADR, riesgos, arquitectura y carta.

Un documento de gobierno que se queda obsoleto es peor que no tenerlo, porque
alguien lo cree. Estos tests no juzgan el contenido: comprueban que la
estructura se mantiene y que el índice no miente.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADR_DIR = ROOT / "docs" / "adr"
REQUIRED_ADR_SECTIONS = ("## Contexto", "## Opciones consideradas", "## Decisión",
                         "## Consecuencias", "## Evidencia")
VALID_STATES = ("Aceptada", "Propuesta", "Rechazada", "Reemplazada por ADR-")


def _adr_files() -> list[Path]:
    return sorted(path for path in ADR_DIR.glob("*.md")
                  if path.name not in {"README.md", "TEMPLATE.md"})


class AdrStructureTests(unittest.TestCase):
    def test_there_is_at_least_one_adr(self) -> None:
        self.assertTrue(_adr_files(), "docs/adr/ no contiene ninguna decisión")

    def test_every_adr_has_the_required_sections(self) -> None:
        for path in _adr_files():
            body = path.read_text(encoding="utf-8")
            for section in REQUIRED_ADR_SECTIONS:
                with self.subTest(adr=path.name, section=section):
                    self.assertIn(section, body)

    def test_every_adr_declares_a_valid_state_and_date(self) -> None:
        for path in _adr_files():
            body = path.read_text(encoding="utf-8")
            with self.subTest(adr=path.name):
                self.assertRegex(body, r"- \*\*Estado:\*\* .+")
                self.assertRegex(body, r"- \*\*Fecha:\*\* \d{4}-\d{2}-\d{2}")
                state_line = next(line for line in body.splitlines()
                                  if line.startswith("- **Estado:**"))
                self.assertTrue(
                    any(state in state_line for state in VALID_STATES),
                    f"estado no reconocido en {path.name}: {state_line}",
                )

    def test_adr_numbers_are_unique_and_match_the_filename(self) -> None:
        seen: dict[str, str] = {}
        for path in _adr_files():
            number = path.name.split("-", 1)[0]
            with self.subTest(adr=path.name):
                self.assertRegex(number, r"^\d{4}$")
                self.assertNotIn(number, seen, f"número repetido con {seen.get(number)}")
                seen[number] = path.name
                title = path.read_text(encoding="utf-8").splitlines()[0]
                self.assertIn(f"ADR-{number}", title)

    def test_the_index_lists_every_adr(self) -> None:
        """Un índice incompleto hace invisible una decisión."""
        index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
        for path in _adr_files():
            with self.subTest(adr=path.name):
                self.assertIn(path.name, index)


class PlanningDocumentTests(unittest.TestCase):
    def test_the_charter_marks_what_is_still_undecided(self) -> None:
        """Si el charter deja de marcar lo pendiente, es que alguien lo inventó."""
        charter = (ROOT / "docs" / "PRODUCT_CHARTER.md").read_text(encoding="utf-8")
        self.assertIn("[PENDIENTE", charter)
        self.assertIn("[DECIDIDO]", charter)

    def test_every_open_risk_has_owner_probability_and_mitigation(self) -> None:
        risks = (ROOT / "docs" / "RISKS.md").read_text(encoding="utf-8")
        open_section = risks.split("## Riesgos cerrados")[0]
        identifiers = re.findall(r"### [🔴🟠🟡] (R-\d+)", open_section)
        self.assertTrue(identifiers, "no se encontró ningún riesgo abierto")
        self.assertEqual(len(identifiers), len(set(identifiers)), "identificador repetido")
        blocks = re.split(r"### [🔴🟠🟡] R-\d+", open_section)[1:]
        # Un riesgo debe declarar quién responde, cuán probable es, y **qué se
        # hace al respecto**. Esa última parte admite tres formas legítimas: una
        # mitigación única, un abanico de opciones cuando la elección es del
        # usuario y no técnica, o una recomendación. Exigir la palabra literal
        # "Mitigación" obligaba a fingir una respuesta única donde no la hay.
        responses = ("**Mitigación", "**Opciones:**", "**Recomendación:**")
        for identifier, block in zip(identifiers, blocks):
            with self.subTest(risk=identifier):
                self.assertIn("**Dueño:**", block)
                self.assertIn("**Probabilidad:**", block)
                self.assertTrue(
                    any(marker in block for marker in responses),
                    f"{identifier} no declara qué se hace: falta una de {responses}",
                )

    def test_architecture_documents_the_three_c4_levels(self) -> None:
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        for level in ("Nivel 1 · Contexto", "Nivel 2 · Contenedores", "Nivel 3 · Componentes"):
            with self.subTest(level=level):
                self.assertIn(level, architecture)
        self.assertGreaterEqual(architecture.count("```mermaid"), 3)

    def test_the_core_never_imports_a_dcc(self) -> None:
        """La regla arquitectónica número uno, comprobada contra el código."""
        for path in (ROOT / "src").rglob("*.py"):
            body = path.read_text(encoding="utf-8")
            for forbidden in ("import bpy", "import hou", "import unreal"):
                with self.subTest(file=path.name, module=forbidden):
                    self.assertNotIn(forbidden, body)


if __name__ == "__main__":
    unittest.main()
