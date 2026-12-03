"""Invariantes de la asignación del rol DevSecOps a Claude (2026-08-07).

Estos tests no comprueban documentación: comprueban que los **permisos** del
auditor siguen siendo los que se registraron. Si alguien concede escritura,
shell o capacidad de fusión al guardián, el gate se pone rojo. Es la diferencia
entre una política escrita y una política aplicada.

Decisión y evidencia: `docs/MULTI_AGENT_AUTOMATION.md`, `docs/MODEL_REGISTRY.md`.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tools.agent_frontmatter import parse_frontmatter
from tools.model_behavior import MODEL_REGISTRY, behavior_for

ROOT = Path(__file__).resolve().parents[1]
AGENT_FILE = ROOT / ".claude" / "agents" / "devsecops-guardian.md"
GUARDIAN_ID = "claude-devsecops"


def _frontmatter(path: Path) -> dict[str, str]:
    """Parser estricto compartido: rechaza claves duplicadas, sangradas o desconocidas.

    El anterior sobrescribia `tools` con una linea sangrada y no veia un `hooks`
    o `mcpServers` anadido (auditoria DevSecOps, 2026-10-17).
    """
    return parse_frontmatter(path.read_text(encoding="utf-8"))


class GuardianPermissionTests(unittest.TestCase):
    def test_guardian_has_no_write_or_shell_tools(self) -> None:
        fields = _frontmatter(AGENT_FILE)
        granted = {item.strip() for item in fields["tools"].split(",")}
        self.assertEqual(granted, {"Read", "Grep", "Glob"})
        denied = {item.strip() for item in fields["disallowedTools"].split(",")}
        for dangerous in ("Write", "Edit", "NotebookEdit", "Bash"):
            with self.subTest(tool=dangerous):
                self.assertIn(dangerous, denied)
        self.assertEqual(fields["permissionMode"], "plan")

    def test_guardian_prompt_forbids_merge_and_deploy(self) -> None:
        body = AGENT_FILE.read_text(encoding="utf-8").lower()
        self.assertIn("you do not", body.replace("you audit; you do not", "you do not"))
        for duty in ("deploy", "merge", "ci gate", "explicit authorization"):
            with self.subTest(duty=duty):
                self.assertIn(duty, body)


class GuardianRegistrationTests(unittest.TestCase):
    def test_guardian_is_registered_as_read_only(self) -> None:
        profile = MODEL_REGISTRY[GUARDIAN_ID]
        self.assertEqual(profile.status, "online_readonly")
        for forbidden in ("shell", "shell_optional", "git", "houdini", "blender", "unreal"):
            with self.subTest(tool=forbidden):
                self.assertNotIn(forbidden, profile.tools)

    def test_guardian_never_claims_execution(self) -> None:
        """Sin shell no puede correr los escáneres: debe decirlo, no fingirlo."""
        for category_id in ("A", "C", "I"):
            with self.subTest(category=category_id):
                behavior = behavior_for(GUARDIAN_ID, category_id)
                self.assertFalse(behavior.can_execute)
                self.assertTrue(behavior.verification_required)
                self.assertEqual(behavior.start_commands, ())
                self.assertEqual(behavior.close_commands, ())

    def test_guardian_role_is_explicit_for_devsecops(self) -> None:
        self.assertEqual(behavior_for(GUARDIAN_ID, "I").role, "devsecops_guardian_readonly")
        contract = " ".join(behavior_for(GUARDIAN_ID, "I").output_contract).lower()
        self.assertIn("merge happens only through the ci gate", contract)
        self.assertIn("never by this reviewer", contract)
        self.assertIn("never print secret values", contract)

    def test_no_executable_profile_may_merge_or_deploy_alone(self) -> None:
        """Categoría I ejecutable (coordinador) no fusiona ni despliega por su cuenta."""
        for model_id, profile in MODEL_REGISTRY.items():
            if profile.status != "online":
                continue
            with self.subTest(model=model_id):
                behavior = behavior_for(model_id, "I")
                if not behavior.can_execute:
                    # Los escritores subagente no toman categoría I (ADR-0014).
                    self.assertEqual(behavior.close_commands, ())
                    continue
                close = " ".join(behavior.close_commands).lower()
                self.assertIn("do not deploy or merge autonomously", close)

    def test_registry_document_lists_the_guardian(self) -> None:
        """El docstring del generador exige que registro y código no divergan."""
        document = (ROOT / "docs" / "MODEL_REGISTRY.md").read_text(encoding="utf-8")
        self.assertIn(GUARDIAN_ID, document)
        self.assertIn("online_readonly", document)

    def test_queue_declares_the_standing_devsecops_role(self) -> None:
        """Declaración máquina-legible: es lo que hace que el coordinador lo detecte."""
        queue = json.loads((ROOT / ".agents" / "tasks" / "queue.json").read_text(encoding="utf-8"))
        roles = queue["standing_roles"]
        guardian = roles["devsecops-guardian"]
        self.assertEqual(guardian["model"], GUARDIAN_ID)
        self.assertEqual(guardian["access"], "read_only")
        self.assertFalse(guardian["may_merge"])
        self.assertFalse(guardian["may_deploy"])


class SensitivePathOwnershipTests(unittest.TestCase):
    """Rutas sensibles: la CI es el gate; CODEOWNERS solo declara propiedad.

    Decisión del usuario (2026-08-07): la fusión depende **solo** de `gate` y
    `security`, sin requisito de revisión. CODEOWNERS deja de bloquear y queda
    como declaración de propiedad y aviso automático de revisión.

    El test se mantiene porque esa declaración sigue siendo útil —dice quién
    responde de cada ruta y hace que GitHub le pida revisión— y porque impide
    que el archivo se quede obsoleto respecto a la lista de rutas sensibles.
    Lo que ya **no** se afirma es que proteja la fusión: eso lo hacen ahora los
    tests de invariantes, que corren dentro del gate.
    """

    SENSITIVE_PATHS = (
        "/.github/",
        "/.claude/",
        "/.agents/",
        "/tools/model_behavior.py",
        "/tools/agent_coordinator.py",
        "/tools/agent_reactions.py",
        "/tools/agent_frontmatter.py",
        "/tools/session_check.py",
        "/tools/guard_writer.py",
        "/tests/test_claude_only_flow.py",
        "/tests/test_guard_writer.py",
        "/requirements.in",
        "/requirements-ci.in",
        "/requirements.lock",
        "/requirements-ci.lock",
        "/AGENTS.md",
        "/CLAUDE.md",
    )

    def test_codeowners_declares_every_sensitive_path(self) -> None:
        codeowners = ROOT / ".github" / "CODEOWNERS"
        self.assertTrue(codeowners.is_file(), "falta .github/CODEOWNERS")
        owned: dict[str, str] = {}
        for line in codeowners.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            pattern, *owners = stripped.split()
            self.assertTrue(owners, f"la ruta {pattern} no declara dueño")
            owned[pattern] = owners[0]
        for path in self.SENSITIVE_PATHS:
            with self.subTest(path=path):
                self.assertIn(path, owned)

    def test_policy_states_that_ci_is_the_only_gate(self) -> None:
        """Si el documento afirmara una revisión que nadie exige, mentiría."""
        raw = (ROOT / "docs" / "MULTI_AGENT_AUTOMATION.md").read_text(encoding="utf-8")
        document = " ".join(raw.split())  # el Markdown parte frases entre líneas
        self.assertIn("la CI es el único gate", document)
        self.assertIn("`gate` y `security`", document)


class SecretDenyListTests(unittest.TestCase):
    """El deny-list de secretos era el segundo hallazgo del guardián.

    Con la CI como único gate, ningún humano ve necesariamente el diff antes de
    que entre: si alguien lo borra, tiene que romper algo. Esto lo rompe.
    """

    def test_settings_deny_reads_of_secret_shaped_paths(self) -> None:
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        deny = settings["permissions"]["deny"]
        for pattern in ("Read(./.env)", "Read(./secrets/**)", "Read(./**/*.pem)", "Read(./**/*.key)"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, deny)

    def test_gitignore_prevents_committing_secrets(self) -> None:
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in (".env", "*.pem", "*.key", "secrets/"):
            with self.subTest(pattern=pattern):
                self.assertRegex(ignored, rf"(?m)^{re.escape(pattern)}$")


if __name__ == "__main__":
    unittest.main()
