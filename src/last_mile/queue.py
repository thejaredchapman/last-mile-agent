"""Durable job queue: one job per ticket, ever."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Job:
    ticket_id: str
    attempts: int
    plan: dict | None


class Queue:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS jobs (ticket_id TEXT PRIMARY KEY, status TEXT, "
                "attempts INTEGER, next_at REAL, plan TEXT, error TEXT)"
            )

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            yield db

    def enqueue(self, ticket_id: str) -> None:
        """A second delivery for the same ticket changes nothing."""
        with self._db() as db:
            db.execute(
                "INSERT OR IGNORE INTO jobs VALUES (?, 'queued', 0, 0, NULL, NULL)", (ticket_id,)
            )

    def recover(self) -> None:
        """Requeue jobs a dead worker left running. Call only when one worker starts."""
        with self._db() as db:
            db.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")

    def claim(self, now: float) -> Job | None:
        with self._db() as db:
            row = db.execute(
                "UPDATE jobs SET status = 'running', attempts = attempts + 1 WHERE ticket_id = "
                "(SELECT ticket_id FROM jobs WHERE status = 'queued' AND next_at <= ? "
                "ORDER BY next_at, rowid LIMIT 1) RETURNING ticket_id, attempts, plan",
                (now,),
            ).fetchone()
        if row is None:
            return None
        return Job(row[0], row[1], json.loads(row[2]) if row[2] else None)

    def save_plan(self, ticket_id: str, plan: dict) -> None:
        self._set(ticket_id, plan=json.dumps(plan))

    def done(self, ticket_id: str) -> None:
        self._set(ticket_id, status="done", error=None)

    def retry(self, ticket_id: str, next_at: float, error: str) -> None:
        self._set(ticket_id, status="queued", next_at=next_at, error=error)

    def fail(self, ticket_id: str, error: str) -> None:
        self._set(ticket_id, status="failed", error=error)

    def _set(self, ticket_id: str, **values: object) -> None:
        columns = ", ".join(f"{name} = ?" for name in values)  # names come from this class
        with self._db() as db:
            db.execute(
                f"UPDATE jobs SET {columns} WHERE ticket_id = ?", (*values.values(), ticket_id)
            )

    def get(self, ticket_id: str) -> dict | None:
        with self._db() as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM jobs WHERE ticket_id = ?", (ticket_id,)).fetchone()
        return dict(row) if row else None
