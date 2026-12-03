import json
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from agent_coordinator import (  # noqa: E402
    CommandResult,
    CoordinatorError,
    PROVIDER_COMMANDS,
    _add_committed_paths,
    _provider_command,
    _recorded_provider_command,
    _write_monitor_state,
    ScopeResult,
    _status_paths,
    _changed_worktrees,
    _monitor_loop,
    _path_allowed,
    _write_report,
    main,
    redact_text,
)
from task_manifest import TaskManifest  # noqa: E402


def _manifest() -> TaskManifest:
    return TaskManifest(
        schema_version=1,
        task_id="test-agent-control-plane",
        phase="7.4",
        title="test",
        owner="claude-core-implementer",
        base_branch="main",
        branch="claude/test-agent-control-plane",
        worktree_path=".",
        scope=("tools/", "tests/"),
        judge=("python -m unittest",),
        artifacts=("report.json",),
        status="in_progress",
        agents={"claude-core-implementer": "writer"},
    )


class AgentCoordinatorTests(unittest.TestCase):
    def test_claude_opus_adapter_is_headless_and_pinned_to_opus(self):
        executable, template = PROVIDER_COMMANDS["claude-code-opus"]
        self.assertEqual(executable, "claude")
        self.assertEqual(template[0:2], ("-p", "{prompt}"))
        pairs = set(zip(template, template[1:]))
        self.assertIn(("--output-format", "stream-json"), pairs)
        self.assertIn(("--model", "opus"), pairs)
        self.assertIn(("--permission-mode", "plan"), pairs)

    def test_only_the_claude_adapter_exists(self):
        """ADR-0014: ningun adaptador de otro proveedor puede quedar registrado."""
        self.assertEqual(set(PROVIDER_COMMANDS), {"claude-code-opus"})

    def test_reviewer_adapter_is_read_only_whatever_the_branch_contains(self):
        _, template = PROVIDER_COMMANDS["claude-code-opus"]
        pairs = set(zip(template, template[1:]))
        self.assertIn(("--allowedTools", "Read,Grep,Glob"), pairs)
        self.assertIn(("--disallowedTools", "Bash,Edit,Write,NotebookEdit"), pairs)
        # El revisor no carga hooks ni permisos del proyecto de la rama revisada.
        self.assertIn(("--setting-sources", "user"), pairs)
        self.assertNotIn("bypassPermissions", template)
        self.assertNotIn("acceptEdits", template)

    def test_read_only_launch_refuses_a_template_that_lost_a_control(self):
        weakened = ("claude", ("-p", "{prompt}", "--permission-mode", "plan"))
        with patch.dict("agent_coordinator.PROVIDER_COMMANDS", {"claude-code-opus": weakened}):
            with patch("agent_coordinator.shutil.which", return_value="claude"):
                with self.assertRaises(CoordinatorError):
                    _provider_command("claude-code-opus", "x", read_only=True)

    def test_reviewer_provider_is_read_only_and_prompt_is_not_persisted(self):
        with patch("agent_coordinator.shutil.which", return_value="claude"):
            command = _provider_command("claude-code-opus", "private prompt", read_only=True)
        pairs = set(zip(command, command[1:]))
        self.assertIn(("--permission-mode", "plan"), pairs)
        self.assertIn(("--disallowedTools", "Bash,Edit,Write,NotebookEdit"), pairs)
        recorded = _recorded_provider_command(command)
        self.assertNotIn("private prompt", recorded)
        self.assertIn("<PROMPT_REDACTED>", recorded)

    def test_reviewer_only_run_is_an_explicit_supported_mode(self):
        with patch("agent_coordinator.run", return_value=0) as mocked_run:
            result = main(
                [
                    "--manifest",
                    "task.json",
                    "--allow-agent",
                    "--reviewer-provider",
                    "claude-code-opus",
                ]
            )
        self.assertEqual(result, 0)
        self.assertIsNone(mocked_run.call_args.args[0].provider)

    def test_monitor_state_writes_json_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            _write_monitor_state(path, {"worktrees": {"peer": {"branch": "claude/peer"}}})
            self.assertEqual(json.loads(path.read_text())["worktrees"]["peer"]["branch"], "claude/peer")

    def test_scope_accepts_declared_directory_only(self):
        self.assertTrue(_path_allowed("tools/example.py", ("tools/",)))
        self.assertTrue(_path_allowed("tests/test_example.py", ("tests/*.py",)))
        self.assertFalse(_path_allowed("docs/README.md", ("tools/",)))

    def test_redaction_removes_explicit_secret(self):
        output = redact_text("token=super-secret-value", ("super-secret-value",))
        self.assertNotIn("super-secret-value", output)
        self.assertIn("[REDACTED]", output)
    def test_status_parser_keeps_first_path_character(self):
        status = " M docs/changed.md\n?? tools/new.py\n"
        self.assertEqual(_status_paths(status), ("docs/changed.md", "tools/new.py"))

    def test_detects_peer_worktree_status_change(self):
        before = {"peer": {"branch": "claude/peer", "status": ()}}
        after = {"peer": {"branch": "claude/peer", "status": ("tools/new.py",)}}
        changes = _changed_worktrees(before, after)
        self.assertIn("peer", changes)
        self.assertEqual(changes["peer"]["before"]["status"], ())
        self.assertEqual(changes["peer"]["after"]["status"], ("tools/new.py",))

    def test_commit_delta_records_paths_even_with_clean_status(self):
        before = {"C:/peer": {"head": "old", "status": ()}}
        after = {"C:/peer": {"head": "new", "status": ()}}
        with patch("agent_coordinator._git_safe", return_value="src/a.py\ntests/test_a.py\n"):
            _add_committed_paths(before, after)
        self.assertEqual(after["C:/peer"]["committed_paths"], ["src/a.py", "tests/test_a.py"])

    def test_monitor_records_role_reaction_in_live_state(self):
        before = {"peer": {"branch": "claude/peer", "status": ()}}
        after = {"peer": {"branch": "claude/peer", "status": (".github/workflows/ci.yml",)}}
        events = []
        reactions = []
        stop = threading.Event()
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with patch("agent_coordinator._snapshot_worktrees", return_value=after):
                thread = threading.Thread(
                    target=_monitor_loop,
                    args=(Path(tmp), stop, 0.01, events, state_path, reactions, before),
                )
                thread.start()
                time.sleep(0.04)
                stop.set()
                thread.join(timeout=1)
            self.assertTrue(events)
            self.assertTrue(any(item["agent"] == "devsecops-guardian" for item in reactions))
            self.assertEqual(len(reactions), len(events[0]["reactions"]))
            self.assertEqual(len(json.loads(state_path.read_text())["reactions"]), len(reactions))
    def test_report_fails_on_scope_or_judge(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            result = CommandResult("judge-1", ("python",), 1, 0.1, False, "judge.log")
            scope = ScopeResult(False, ("docs/out.md",), ("docs/out.md",))
            report = _write_report(
                run_dir,
                manifest=_manifest(),
                worktree=ROOT,
                model=None,
                category=None,
                provider=None,
                agent_result=None,
                judges=(result,),
                scope=scope,
                reviewer=None,
            )
            self.assertFalse(report["passed"])
            self.assertFalse(json.loads((run_dir / "report.json").read_text())["passed"])

    def test_report_passes_clean_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            result = CommandResult("judge-1", ("python",), 0, 0.1, False, "judge.log")
            scope = ScopeResult(True, ("tools/example.py",), ())
            report = _write_report(
                run_dir,
                manifest=_manifest(),
                worktree=ROOT,
                model=None,
                category=None,
                provider=None,
                agent_result=None,
                judges=(result,),
                scope=scope,
                reviewer=None,
            )
            self.assertTrue(report["passed"])


if __name__ == "__main__":
    unittest.main()
