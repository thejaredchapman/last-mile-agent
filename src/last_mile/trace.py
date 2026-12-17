"""Store one row per model call. No prompts, replies or ticket text."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path


class TraceStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS model_calls (id INTEGER PRIMARY KEY, at TEXT, "
                "ticket_id TEXT, model TEXT, status TEXT, latency_ms INTEGER, "
                "prompt_tokens INTEGER, completion_tokens INTEGER, cost_usd REAL, error_type TEXT)"
            )

    def record(
        self,
        ticket_id: str,
        model: str,
        status: str,
        latency_ms: int,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        cost_usd: float | None = None,
        error_type: str | None = None,
    ) -> None:
        """NULL means the value was not reported."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO model_calls (at, ticket_id, model, status, latency_ms, "
                "prompt_tokens, completion_tokens, cost_usd, error_type) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now(UTC).isoformat(),
                    ticket_id,
                    model,
                    status,
                    latency_ms,
                    prompt_tokens,
                    completion_tokens,
                    cost_usd,
                    error_type,
                ),
            )

    def rows(self) -> list[dict]:
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute("SELECT * FROM model_calls ORDER BY id")]
