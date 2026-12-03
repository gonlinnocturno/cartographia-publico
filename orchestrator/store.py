"""Persistent job state for the local Cartographia orchestrator.

SQLite is used only as a durable coordinator store. Recipes and worker outputs
remain ordinary JSON/files; no DCC code is imported here.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any


STATES = {"queued", "running", "cancelling", "retrying", "succeeded", "failed", "cancelled"}
TERMINAL_STATES = {"succeeded", "failed", "cancelled"}
TRANSITIONS: dict[str, set[str]] = {
    "queued": {"running", "cancelling", "cancelled"},
    "running": {"cancelling", "succeeded", "failed", "cancelled"},
    "cancelling": {"cancelled"},
    "retrying": {"running", "cancelling", "cancelled"},
    "succeeded": set(),
    "failed": {"retrying"},
    "cancelled": {"retrying"},
}


class JobNotFound(KeyError):
    """The requested job does not exist."""


class InvalidTransition(ValueError):
    """A job state transition is not allowed."""


class JobStore:
    """Small SQLite repository with one transaction per public operation."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def _session(self):
        conn = self._connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _initialize(self) -> None:
        with self._session() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    recipe TEXT NOT NULL,
                    targets TEXT NOT NULL,
                    state TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    attempt INTEGER NOT NULL DEFAULT 1,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    cancel_requested INTEGER NOT NULL DEFAULT 0,
                    result TEXT NOT NULL DEFAULT '{}',
                    preview_glb TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS job_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                    ts REAL NOT NULL,
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_job_events_job ON job_events(job_id, seq);
                CREATE INDEX IF NOT EXISTS idx_jobs_state ON jobs(state, updated_at);
                """
            )

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)

    def create(self, job_id: str, recipe: dict[str, Any], targets: list[str], max_attempts: int = 3) -> dict[str, Any]:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        now = time.time()
        with self._session() as conn:
            conn.execute(
                "INSERT INTO jobs(id, recipe, targets, state, stage, max_attempts, created_at, updated_at) "
                "VALUES (?, ?, ?, 'queued', 'queued', ?, ?, ?)",
                (job_id, self._json(recipe), self._json(targets), max_attempts, now, now),
            )
            self._event(conn, job_id, "queued", "queued", {})
        return self.get(job_id)

    def _row(self, conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise JobNotFound(job_id)
        return row

    def _event(self, conn: sqlite3.Connection, job_id: str, stage: str, status: str, payload: dict[str, Any]) -> None:
        now = time.time()
        conn.execute(
            "INSERT INTO job_events(job_id, ts, stage, status, payload) VALUES (?, ?, ?, ?, ?)",
            (job_id, now, stage, status, self._json(payload)),
        )
        conn.execute("UPDATE jobs SET stage = ?, updated_at = ? WHERE id = ?", (stage, now, job_id))

    def record_event(self, job_id: str, stage: str, status: str, **payload: Any) -> dict[str, Any]:
        with self._session() as conn:
            self._row(conn, job_id)
            self._event(conn, job_id, stage, status, payload)
        return self.get(job_id)

    def transition(self, job_id: str, state: str) -> dict[str, Any]:
        if state not in STATES:
            raise InvalidTransition(f"unknown state: {state}")
        with self._session() as conn:
            row = self._row(conn, job_id)
            current = str(row["state"])
            if state != current and state not in TRANSITIONS[current]:
                raise InvalidTransition(f"{current} -> {state} is not allowed")
            now = time.time()
            conn.execute("UPDATE jobs SET state = ?, updated_at = ? WHERE id = ?", (state, now, job_id))
            self._event(conn, job_id, "job", state, {})
        return self.get(job_id)

    def claim(self, job_id: str) -> bool:
        with self._session() as conn:
            row = self._row(conn, job_id)
            if row["state"] not in {"queued", "retrying"} or row["cancel_requested"]:
                return False
            now = time.time()
            conn.execute("UPDATE jobs SET state = 'running', updated_at = ? WHERE id = ?", (now, job_id))
            self._event(conn, job_id, "job", "running", {"attempt": row["attempt"]})
            return True

    def request_cancel(self, job_id: str) -> dict[str, Any]:
        with self._session() as conn:
            row = self._row(conn, job_id)
            state = str(row["state"])
            if state in TERMINAL_STATES:
                return self.get(job_id)
            now = time.time()
            if state in {"queued", "retrying"}:
                conn.execute("UPDATE jobs SET state = 'cancelled', updated_at = ? WHERE id = ?", (now, job_id))
                self._event(conn, job_id, "job", "cancelled", {"reason": "requested_before_run"})
            else:
                conn.execute("UPDATE jobs SET state = 'cancelling', cancel_requested = 1, updated_at = ? WHERE id = ?", (now, job_id))
                self._event(conn, job_id, "job", "cancelling", {"reason": "cooperative_request"})
        return self.get(job_id)

    def should_cancel(self, job_id: str) -> bool:
        with self._session() as conn:
            row = self._row(conn, job_id)
            return bool(row["cancel_requested"] or row["state"] == "cancelling")

    def retry(self, job_id: str) -> dict[str, Any]:
        with self._session() as conn:
            row = self._row(conn, job_id)
            if row["state"] not in {"failed", "cancelled"}:
                raise InvalidTransition(f"{row['state']} -> retrying is not allowed")
            if int(row["attempt"]) >= int(row["max_attempts"]):
                raise InvalidTransition("maximum attempts reached")
            now = time.time()
            conn.execute(
                "UPDATE jobs SET state = 'retrying', attempt = attempt + 1, cancel_requested = 0, updated_at = ? WHERE id = ?",
                (now, job_id),
            )
            self._event(conn, job_id, "job", "retrying", {"attempt": int(row["attempt"]) + 1})
        return self.get(job_id)

    def set_result(self, job_id: str, result: dict[str, Any], preview_glb: str | None = None) -> dict[str, Any]:
        with self._session() as conn:
            self._row(conn, job_id)
            conn.execute(
                "UPDATE jobs SET result = ?, preview_glb = COALESCE(?, preview_glb), updated_at = ? WHERE id = ?",
                (self._json(result), preview_glb, time.time(), job_id),
            )
        return self.get(job_id)

    def recover_inflight(self) -> None:
        """Return jobs interrupted by a process restart to the durable queue."""
        with self._session() as conn:
            rows = conn.execute("SELECT id, state FROM jobs WHERE state IN ('running', 'cancelling')").fetchall()
            for row in rows:
                now = time.time()
                new_state = "cancelled" if row["state"] == "cancelling" else "queued"
                conn.execute("UPDATE jobs SET state = ?, cancel_requested = 0, updated_at = ? WHERE id = ?", (new_state, now, row["id"]))
                self._event(conn, row["id"], "job", new_state, {"reason": "process_restart"})

    def pending_ids(self) -> list[str]:
        with self._session() as conn:
            rows = conn.execute("SELECT id FROM jobs WHERE state IN ('queued', 'retrying') ORDER BY created_at").fetchall()
            return [str(row["id"]) for row in rows]

    def list_jobs(self, limit: int = 50, state: str | None = None) -> list[dict[str, Any]]:
        """Return recent durable jobs for the Studio history panel."""
        limit = max(1, min(int(limit), 200))
        with self._session() as conn:
            if state is None:
                rows = conn.execute(
                    "SELECT id FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                if state not in STATES:
                    raise ValueError(f"unknown state: {state}")
                rows = conn.execute(
                    "SELECT id FROM jobs WHERE state = ? ORDER BY created_at DESC LIMIT ?",
                    (state, limit),
                ).fetchall()
        return [self.get(str(row["id"])) for row in rows]

    def get(self, job_id: str) -> dict[str, Any]:
        with self._session() as conn:
            row = self._row(conn, job_id)
            events = conn.execute(
                "SELECT ts, stage, status, payload FROM job_events WHERE job_id = ? ORDER BY seq", (job_id,)
            ).fetchall()
            return {
                "id": row["id"], "recipe": json.loads(row["recipe"]), "targets": json.loads(row["targets"]),
                "state": row["state"], "stage": row["stage"], "attempt": row["attempt"],
                "max_attempts": row["max_attempts"], "result": json.loads(row["result"]),
                "preview_glb": row["preview_glb"], "created_at": row["created_at"], "updated_at": row["updated_at"],
                "events": [
                    {"ts": event["ts"], "stage": event["stage"], "status": event["status"], **json.loads(event["payload"])}
                    for event in events
                ],
            }
