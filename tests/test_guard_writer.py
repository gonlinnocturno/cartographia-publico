"""El guard de escritores (ADR-0014) bloquea de verdad, no solo en el prompt.

Cada caso es una via de escalada que la auditoria DevSecOps de 2026-10-17 nombro:
editar la superficie de permisos, salir del worktree, publicar, tocar secretos o
usar el shell para saltarse una regla de ruta.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from guard_writer import Blocked, decide  # noqa: E402


class GuardWriterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        (self.root / "src").mkdir()
        (self.root / "tools").mkdir()

    def call(self, tool: str, linked: bool = True, **tool_input: str) -> None:
        decide(
            {"tool_name": tool, "cwd": str(self.root), "tool_input": tool_input},
            root=self.root,
            linked=linked,
        )

    def assertBlocked(self, tool: str, **tool_input: str) -> None:
        with self.assertRaises(Blocked, msg=f"{tool} {tool_input}"):
            self.call(tool, **tool_input)

    def test_ordinary_work_is_allowed(self) -> None:
        self.call("Edit", file_path=str(self.root / "src" / "mod.py"))
        self.call("Write", file_path="tests/test_new.py")
        for command in (
            "git status --short --branch",
            "git add src/mod.py tests/test_new.py",
            'git commit -m "feat(core): add strategy (.claude/ untouched)"',
            "git diff --stat",
            "git log --oneline -n 5",
            "python -m unittest discover -s tests",
            "python -m compileall -q src",
            "ruff check src tests",
            "python tools/validate_geometry.py samples/generated",
        ):
            with self.subTest(command=command):
                self.call("Bash", command=command)

    def test_main_checkout_is_never_writable(self) -> None:
        with self.assertRaises(Blocked):
            self.call("Edit", linked=False, file_path="src/mod.py")
        with self.assertRaises(Blocked):
            self.call("Bash", linked=False, command="git status")

    def test_permission_ci_and_gate_surface_is_blocked(self) -> None:
        for path in (
            ".claude/settings.json", ".claude/agents/core-implementer.md",
            ".github/workflows/session-check.yml", ".agents/tasks/queue.json",
            "AGENTS.md", "CLAUDE.md", "tools/model_behavior.py", "tools/session_check.py",
            "tools/guard_writer.py", "tools/hooks/pre-push", "requirements.lock",
            "tests/test_devsecops_assignment.py", "tests/test_claude_only_flow.py",
            "tests/test_guard_writer.py", ".git/hooks/pre-commit", ".git/config",
        ):
            with self.subTest(path=path):
                self.assertBlocked("Edit", file_path=str(self.root / path))
                self.assertBlocked("Write", file_path=path)

    def test_path_tricks_do_not_escape(self) -> None:
        self.assertBlocked("Edit", file_path="src/../.claude/settings.json")
        self.assertBlocked("Edit", file_path="SRC/../.CLAUDE/settings.json")
        self.assertBlocked("Write", file_path=str(self.root.parent / "elsewhere.txt"))
        self.assertBlocked("Write", file_path="../../outside.txt")

    def test_secret_shaped_paths_are_blocked(self) -> None:
        for path in (".env", "config/.env.local", "secrets/token.txt", "keys/server.pem", "id_rsa"):
            with self.subTest(path=path):
                self.assertBlocked("Write", file_path=path)
        self.assertBlocked("Bash", command="cat .env")

    def test_publishing_and_history_rewriting_are_blocked(self) -> None:
        for command in (
            "git push origin HEAD", "git push --force", "git push origin +HEAD:main",
            "git -c core.hooksPath=x status", "git -C ../cartographia push",
            "git config alias.p push", "git remote add x https://example.invalid",
            "git reset --hard", "git clean -fdx", "git checkout -f main",
            "git branch -D main", "git worktree remove ../w", "git tag -d v1",
            "git commit --no-verify -m x", "git commit -n -m x", "git add -f build/",
            "gh pr merge --admin", "gh api -X PATCH repos/x/y", "gh auth token",
            "curl https://example.invalid", "rm -rf build",
        ):
            with self.subTest(command=command):
                self.assertBlocked("Bash", command=command)

    def test_shell_wrappers_and_expansion_are_blocked(self) -> None:
        for command in (
            "bash -c 'git push'", "sh -c ls", "powershell -c ls", "cmd /c dir",
            'python -c "import os"', "python -", "python -m http.server",
            "echo hi > .claude/settings.json", "echo hi >> tools/model_behavior.py",
            "git status && git push", "git status; git push", "git status | sh",
            "git status $(git push)", "git status `git push`",
            "FOO=1 git status", "cat < .env",
        ):
            with self.subTest(command=command):
                self.assertBlocked("Bash", command=command)

    def test_shell_arguments_cannot_reach_the_blocked_surface(self) -> None:
        for command in (
            "git add .claude/settings.json",
            "git rm .github/workflows/session-check.yml",
            "cat AGENTS.md",
            "cat ../outside.txt",
            "head -n 3 /etc/passwd",
        ):
            with self.subTest(command=command):
                self.assertBlocked("Bash", command=command)

    def test_staging_everything_and_writing_flags_are_blocked(self) -> None:
        """Hallazgos de la propia prueba de evasion (2026-10-17)."""
        for command in (
            "git add -A", "git add .", "git add --all", "git add -u", "git commit -a -m x",
            "git commit -am x", "git rm -r .", "git add tools", "git add tests",
            "git rm -r tools", "git mv tools elsewhere",
            "git diff --output=.claude/x", "git log --output=x",
            "python -m ruff check --output-file=.claude/x src",
            "python -m ruff check --config=../x.toml src",
            "git show HEAD:.env", "git show HEAD:secrets/token.txt",
        ):
            with self.subTest(command=command):
                self.assertBlocked("Bash", command=command)
        # Nombrar los ficheros sigue siendo posible.
        self.call("Bash", command="git add src/mod.py tests/test_new.py")
        self.call("Bash", command="git add src")
        self.call("Bash", command="python -m ruff check --output-format=concise src")

    def test_indirect_inputs_globs_and_home_secrets_are_blocked(self) -> None:
        """Revision independiente 2026-10-17 (H1/H2): rutas que el guard no veria."""
        for command in (
            "git commit --file=msg.txt", "git commit -F msg.txt",
            "git add --pathspec-from-file=list.txt",
            "python -m ruff check --config ../x.toml src",
            "python -m pytest --junitxml=out.xml", "python -m pytest --basetemp=x",
            "python -m pytest -p plugin", "python -m unittest -p x",
            "cat t*ols/model_behavior.py", "cat tools/model_behavio?.py",
            "cat tools/{model_behavior,session_check}.py", "cat ~/.aws/credentials",
            "cat .ssh/id_ed25519", "cat .config/gh/hosts.yml",
            "git add ':(top)tools/model_behavior.py'", "git add :/tools",
            "git add src/*.py", "git rm -r tools/*",
        ):
            with self.subTest(command=command):
                self.assertBlocked("Bash", command=command)
        self.call("Bash", command="git log -p -n 3")
        self.call("Bash", command="git diff HEAD~1 -- src")

    def test_added_protected_surface_is_blocked(self) -> None:
        for path in ("tools/task_manifest.py", "tools/agents_check.py", "pyproject.toml",
                     ".gitignore", "tests/conftest.py", "tests/tools/test_x.py"):
            with self.subTest(path=path):
                self.assertBlocked("Write", file_path=path)

    def test_it_fails_closed_on_malformed_calls(self) -> None:
        self.assertBlocked("Write")
        self.assertBlocked("Bash", command="   ")
        self.assertBlocked("Bash", command="git 'unterminated")

    def test_cli_blocks_with_exit_code_two(self) -> None:
        script = ROOT / "tools" / "guard_writer.py"
        garbage = subprocess.run(
            [sys.executable, str(script)], input="not json", text=True, capture_output=True
        )
        self.assertEqual(garbage.returncode, 2)
        self.assertIn("blocked", garbage.stderr)

    def test_audit_flags_protected_paths_in_a_writer_diff(self) -> None:
        from guard_writer import protected_changes

        self.assertEqual(
            protected_changes(["src/a.py", ".claude/settings.json", "Tools\\Model_Behavior.py",
                               "requirements.txt", "config/.env", "tests/test_new.py"]),
            [".claude/settings.json", "Tools\\Model_Behavior.py", "requirements.txt", "config/.env"],
        )
        self.assertEqual(protected_changes(["src/a.py", "docs/x.md"]), [])

    def test_cli_fails_closed_on_unexpected_exceptions(self) -> None:
        """Un fallo imprevisto (no solo Blocked/ValueError) debe bloquear, no dejar pasar."""
        import guard_writer

        original = guard_writer.decide
        guard_writer.decide = lambda payload, **_: (_ for _ in ()).throw(KeyError("boom"))
        try:
            import io
            from contextlib import redirect_stderr
            from unittest import mock

            with mock.patch("sys.stdin", io.StringIO('{"tool_name": "Bash"}')), redirect_stderr(io.StringIO()):
                self.assertEqual(guard_writer.main(), 2)
        finally:
            guard_writer.decide = original

    def test_cli_refuses_the_main_checkout(self) -> None:
        """Solo aplica cuando este test corre en el checkout principal."""
        git_dir = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT,
                                 capture_output=True, text=True).stdout.strip()
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip()
        if Path(git_dir).resolve() != (ROOT / common).resolve():
            self.skipTest("este checkout es un worktree enlazado")
        payload = {"tool_name": "Edit", "cwd": str(ROOT),
                   "tool_input": {"file_path": str(ROOT / "src" / "x.py")}}
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "guard_writer.py")],
            input=json.dumps(payload), text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
