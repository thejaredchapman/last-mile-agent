"""Compliance gate: the only way ticket text and tool results reach a model."""

from last_mile.gate.gate import Escalate, Safe, Ticket, Vault, check_ticket, run_gated
from last_mile.gate.records import safe_order

__all__ = ["Escalate", "Safe", "Ticket", "Vault", "check_ticket", "run_gated", "safe_order"]
