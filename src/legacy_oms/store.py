"""SQLite storage for the mock order system."""

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (seed_sha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (order_no TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS returns (
    id INTEGER PRIMARY KEY, order_no TEXT NOT NULL, sku TEXT NOT NULL,
    qty INTEGER NOT NULL, client_ref TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS refunds (
    id INTEGER PRIMARY KEY, order_no TEXT NOT NULL,
    amount_cents INTEGER NOT NULL, client_ref TEXT NOT NULL);
"""


class Store:
    def __init__(self, db_path: Path, seed_path: Path) -> None:
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._load(seed_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _load(self, seed_path: Path) -> None:
        """Load the seed. State is kept across restarts until the seed file changes."""
        raw = seed_path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        with self._connect() as db:
            db.executescript(SCHEMA)
            row = db.execute("SELECT seed_sha FROM meta").fetchone()
            if row and row["seed_sha"] == sha:
                return
            data = json.loads(raw)
            for table in ("meta", "orders", "returns", "refunds"):
                db.execute(f"DELETE FROM {table}")
            customers = {c["id"]: c for c in data["customers"]}
            db.executemany(
                "INSERT INTO orders VALUES (?, ?)",
                [
                    (o["order_no"], json.dumps({**o, "customer": customers[o["customer_id"]]}))
                    for o in data["orders"]
                ],
            )
            db.executemany(
                "INSERT INTO returns (order_no, sku, qty, client_ref) "
                "VALUES (:order_no, :sku, :qty, :client_ref)",
                data["returns"],
            )
            db.executemany(
                "INSERT INTO refunds (order_no, amount_cents, client_ref) "
                "VALUES (:order_no, :amount_cents, :client_ref)",
                data["refunds"],
            )
            db.execute("INSERT INTO meta VALUES (?)", (sha,))

    def order(self, order_no: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT body FROM orders WHERE order_no = ?", (order_no,)).fetchone()
            if row is None:
                return None
            order = json.loads(row["body"])
            for table in ("returns", "refunds"):
                order[table] = [
                    dict(r)
                    for r in db.execute(
                        f"SELECT * FROM {table} WHERE order_no = ? ORDER BY id", (order_no,)
                    )
                ]
        return order

    def add_return(self, order_no: str, lines: list[tuple[str, int]], client_ref: str) -> int:
        """Insert one row per line and return the first row's ID."""
        with self._connect() as db:
            ids = [
                db.execute(
                    "INSERT INTO returns (order_no, sku, qty, client_ref) VALUES (?, ?, ?, ?)",
                    (order_no, sku, qty, client_ref),
                ).lastrowid
                for sku, qty in lines
            ]
        return ids[0]

    def add_refund(self, order_no: str, amount_cents: int, client_ref: str) -> int:
        with self._connect() as db:
            return db.execute(
                "INSERT INTO refunds (order_no, amount_cents, client_ref) VALUES (?, ?, ?)",
                (order_no, amount_cents, client_ref),
            ).lastrowid
