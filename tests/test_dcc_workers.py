from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from orchestrator.workers import blender_worker
from orchestrator.workers.contracts import run_isolated_process
from orchestrator.workers.unreal_bridge import UnrealBridge


class WorkerContractTests(unittest.TestCase):
    def test_capability_contract_is_machine_readable(self) -> None:
        data = blender_worker.capabilities()
        self.assertEqual(data["worker"], "blender")
        self.assertEqual(data["transport"], "subprocess")
        self.assertEqual(data["isolation"], "process_group")
        self.assertGreater(data["timeout_s"], 0)

    def test_unreal_declares_editor_boundary_without_network_probe(self) -> None:
        data = UnrealBridge(timeout=0.01).capabilities(probe=False)
        self.assertEqual(data["worker"], "unreal")
        self.assertFalse(data["available"])
        self.assertFalse(data["probed"])

    def test_timeout_is_reported_and_process_is_stopped(self) -> None:
        result = run_isolated_process([sys.executable, "-c", "import time; time.sleep(2)"], timeout_s=0.05)
        self.assertEqual(result.status, "timeout")
        self.assertTrue(result.timed_out)

    def test_timeout_kills_the_whole_process_tree(self) -> None:
        """Regresión (revisión cruzada 5.2): matar solo al hijo directo dejaba
        vivos a los nietos — y un worker DCC real siempre lanza subprocesos."""
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "grandchild.pid"
            script = Path(tmp) / "child.py"
            script.write_text(
                "import subprocess, sys, time\n"
                "grand = \"import time; time.sleep(30)\"\n"
                "process = subprocess.Popen([sys.executable, '-c', grand])\n"
                f"open({str(pid_file)!r},'w').write(str(process.pid))\n"
                "time.sleep(30)\n",
                encoding="utf-8",
            )
            result = run_isolated_process([sys.executable, str(script)], timeout_s=1.5)
            self.assertEqual(result.status, "timeout")
            deadline = time.time() + 5.0
            while time.time() < deadline and not pid_file.exists():
                time.sleep(0.05)
            self.assertTrue(pid_file.exists(), "el nieto nunca llegó a arrancar")
            grandchild_pid = int(pid_file.read_text())
            if os.name != "nt":
                deadline = time.time() + 3.0
                alive = True
                while time.time() < deadline:
                    try:
                        os.kill(grandchild_pid, 0)
                        time.sleep(0.05)
                    except ProcessLookupError:
                        alive = False
                        break
                if alive:
                    os.kill(grandchild_pid, 9)
                self.assertFalse(alive, "el nieto sobrevivió al timeout")

    def test_nonzero_worker_result_is_not_an_exception(self) -> None:
        result = run_isolated_process([sys.executable, "-c", "raise SystemExit(3)"], timeout_s=2)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.returncode, 3)


if __name__ == "__main__":
    unittest.main()
