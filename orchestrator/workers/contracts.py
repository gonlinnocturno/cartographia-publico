"""Common, DCC-agnostic contracts for isolated local workers."""
from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence


@dataclass(frozen=True)
class WorkerCapability:
    worker: str
    transport: str
    available: bool
    isolation: str
    timeout_s: float

    def as_dict(self) -> dict[str, object]:
        return {"worker": self.worker, "transport": self.transport, "available": self.available, "isolation": self.isolation, "timeout_s": self.timeout_s}


@dataclass(frozen=True)
class ProcessResult:
    status: str
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool = False


def _kill_process_tree(process: subprocess.Popen) -> None:
    # Un worker DCC lanza subprocesos: matar solo al hijo directo deja nietos
    # huérfanos vivos tras el timeout. En POSIX el hijo nació con su propia
    # sesión (start_new_session), así que killpg alcanza al árbol sin tocar al
    # orquestador; en Windows taskkill /T recorre el árbol completo.
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.kill()


def run_isolated_process(command: Sequence[str], *, timeout_s: float, cwd: str | Path | None = None, env: Mapping[str, str] | None = None) -> ProcessResult:
    """Run one worker process (and its whole tree) with a hard wall-clock timeout."""
    if timeout_s <= 0:
        raise ValueError("timeout_s must be positive")
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    try:
        process = subprocess.Popen(
            list(command), cwd=cwd, env=dict(env) if env is not None else None,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            creationflags=creationflags, start_new_session=os.name != "nt",
        )
    except OSError as exc:
        return ProcessResult("error", None, "", str(exc))
    try:
        stdout, _ = process.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired as exc:
        _kill_process_tree(process)
        stdout, _ = process.communicate()
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode(errors="replace")
        return ProcessResult("timeout", process.returncode, str(partial) + (stdout or ""), "", True)
    return ProcessResult("ok" if process.returncode == 0 else "error", process.returncode, stdout or "", "")
