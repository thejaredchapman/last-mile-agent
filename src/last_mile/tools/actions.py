"""The tool boundary. Model arguments are untrusted; every check happens here.

Assumes one worker process: two workers could both pass a check before either writes.
"""

import hashlib
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from defusedxml.ElementTree import fromstring
from pydantic import BaseModel, ConfigDict, Field

from last_mile.gate import Escalate, safe_order
from last_mile.oms_client import OmsClient
from last_mile.tools import policy

_RETURN_WORDS = re.compile(r"\b(?:return\w*|refund\w*|send\w* .{0,20}back|money back)\b", re.I)
_REFUND_WORDS = re.compile(r"\b(?:refund\w*|money back)\b", re.I)
_STATUS_WORDS = re.compile(r"\b(?:where|when|status|track\w*|ship\w*|deliver\w*|arriv\w*)\b", re.I)
_GENERIC_WORDS = {"final", "season"}


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order_no: str = Field(pattern=r"^QM[0-9]{6}$")


class LookupOrder(_Args):
    """Look up an order's status, items, returns and refunds."""


class CreateReturn(_Args):
    """Open a return for one item on a delivered order."""

    sku: str = Field(pattern=r"^QO-[A-Z]{3}-[A-Z0-9]{2}$")
    qty: int = Field(ge=1, le=99)


class IssueRefund(_Args):
    """Refund the items already returned on an order. The amount is calculated for you."""


def wants_return_or_refund(text: str) -> bool:
    return bool(_RETURN_WORDS.search(text))


def asks_for_status(text: str) -> bool:
    return bool(_STATUS_WORDS.search(text))


class ActionLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._run(
            "CREATE TABLE IF NOT EXISTS actions (key TEXT PRIMARY KEY, ticket_id TEXT, "
            "op TEXT, order_no TEXT, status TEXT, result TEXT, amount_cents INTEGER, "
            "sku TEXT, qty INTEGER)"
        )

    def _run(self, sql: str, values: tuple = ()) -> list[sqlite3.Row]:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            return db.execute(sql, values).fetchall()

    def for_ticket(self, ticket_id: str) -> list[dict]:
        """Actions taken or possibly taken for this ticket."""
        rows = self._run(
            "SELECT * FROM actions WHERE ticket_id = ? AND status != 'failed' ORDER BY rowid",
            (ticket_id,),
        )
        return [dict(row) for row in rows]

    def get(self, key: str) -> dict | None:
        rows = self._run("SELECT * FROM actions WHERE key = ?", (key,))
        return dict(rows[0]) if rows else None

    def start(self, key: str, ticket_id: str, op: str, order_no: str, **detail) -> None:
        self._run(
            "INSERT OR REPLACE INTO actions VALUES (?, ?, ?, ?, 'pending', NULL, ?, ?, ?)",
            (
                key,
                ticket_id,
                op,
                order_no,
                detail.get("amount_cents"),
                detail.get("sku"),
                detail.get("qty"),
            ),
        )

    def finish(self, key: str, status: str, result: str | None) -> None:
        self._run("UPDATE actions SET status = ?, result = ? WHERE key = ?", (status, result, key))


class Toolbox:
    """Tools for one ticket. The requester's email and ticket text never come from the model."""

    def __init__(
        self,
        oms: OmsClient,
        log: ActionLog,
        ticket_id: str,
        requester_email: str,
        ticket_text: str,
        today: date,
    ) -> None:
        self._oms = oms
        self._log = log
        self._ticket_id = ticket_id
        self._email = requester_email.strip().casefold()
        self._text = ticket_text
        self._today = today

    def _order(self, order_no: str) -> tuple[dict | None, bytes, str | None]:
        """Fetch an order, but only one this requester owns and mentioned."""
        if order_no not in self._text:
            return None, b"", "order_not_in_ticket"
        raw = self._oms.lookup(order_no)
        order = safe_order(raw)
        if isinstance(order, Escalate):
            return None, raw, "unreadable_order"
        owner = fromstring(raw, forbid_dtd=True).findtext("ORD/CUST/EM") or ""
        # Same answer for "missing" and "not yours", so order numbers cannot be probed.
        if "error" in order or not self._email or owner.casefold() != self._email:
            return None, raw, "order_not_found"
        return order, raw, None

    def lookup_order(self, args: LookupOrder) -> dict:
        order, _, error = self._order(args.order_no)
        return {"error": error} if error else {"order": order}

    def _key(self, *parts: str) -> str:
        return hashlib.sha256("|".join([self._ticket_id, *parts]).encode()).hexdigest()[:32]

    def _already_done(self, key: str, raw: bytes) -> dict | None:
        """Replay a finished action, including one the order system has but we did not record."""
        row = self._log.get(key)
        if row and row["status"] == "done":
            return row
        if not row:
            return None
        for node in fromstring(raw, forbid_dtd=True).iter():
            if node.tag in ("RTN", "RFD") and node.get("CREF") == key:
                self._log.finish(key, "done", node.get("ID"))
                return self._log.get(key)
        return None

    def create_return(self, args: CreateReturn) -> dict:
        order, raw, error = self._order(args.order_no)
        if error:
            return {"error": error}
        if not wants_return_or_refund(self._text):
            return {"error": "not_requested"}
        key = self._key("return", args.order_no, args.sku)
        if done := self._already_done(key, raw):
            return _return_result(done, order)
        if len(order["items"]) > 1 and not self._names_item(order, args.sku):
            return {"error": "item_unclear"}
        if refusal := policy.check_return(order, args.sku, args.qty, self._today):
            return {"error": refusal}
        self._log.start(key, self._ticket_id, "return", args.order_no, sku=args.sku, qty=args.qty)
        rma = self._oms.create_return(args.order_no, args.sku, args.qty, key)
        self._log.finish(key, "done" if rma else "failed", rma)
        return _return_result(self._log.get(key), order) if rma else {"error": "oms_refused"}

    def issue_refund(self, args: IssueRefund) -> dict:
        order, raw, error = self._order(args.order_no)
        if error:
            return {"error": error}
        if not _REFUND_WORDS.search(self._text):
            return {"error": "not_requested"}
        key = self._key("refund", args.order_no)
        if done := self._already_done(key, raw):
            return _refund_result(done)
        amount, refusal = policy.refund_due(order)
        if refusal:
            return {"error": refusal}
        self._log.start(key, self._ticket_id, "refund", args.order_no, amount_cents=amount)
        number = self._oms.refund(args.order_no, amount, key)
        self._log.finish(key, "done" if number else "failed", number)
        return _refund_result(self._log.get(key)) if number else {"error": "oms_refused"}

    def _names_item(self, order: dict, sku: str) -> bool:
        """True if the ticket uses a word that belongs to this item and no other on the order."""
        words = {
            item["sku"]: {w for w in re.findall(r"[a-z]{4,}", item["description"].lower())}
            for item in order["items"]
        }
        others = set().union(*(w for s, w in words.items() if s != sku))
        distinct = words.get(sku, set()) - others - _GENERIC_WORDS
        return any(re.search(rf"\b{w}s?\b", self._text, re.I) for w in distinct)


def _return_result(row: dict, order: dict) -> dict:
    name = next(i["description"] for i in order["items"] if i["sku"] == row["sku"])
    return {"return": {"rma": row["result"], "item": name, "qty": row["qty"]}}


def _refund_result(row: dict) -> dict:
    return {"refund": {"number": row["result"], "amount_cents": row["amount_cents"]}}
