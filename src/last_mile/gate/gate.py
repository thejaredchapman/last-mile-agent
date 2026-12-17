"""Decide whether a ticket can be shown to a model, and in what form."""

from collections.abc import Callable
from dataclasses import dataclass, field

from last_mile.gate import detect
from last_mile.gate.detect import Placeholders as Vault

MAX_CHARS = 4000


@dataclass(frozen=True)
class Ticket:
    """Raw ticket. Fields are left out of repr so it cannot be logged by accident."""

    subject: str = field(repr=False)
    body: str = field(repr=False)
    requester_name: str = field(default="", repr=False)
    requester_email: str = field(default="", repr=False)


@dataclass(frozen=True)
class Safe:
    subject: str
    body: str
    vault: Vault


@dataclass(frozen=True)
class Escalate:
    """A human has to handle this. The reason is a fixed code, never ticket text."""

    reason: str


def _check(ticket: Ticket) -> Safe | Escalate:
    subject, body = detect.normalise(ticket.subject), detect.normalise(ticket.body)
    if not body.strip():
        return Escalate("empty")
    if len(subject) + len(body) > MAX_CHARS:
        return Escalate("too_long")
    # A ticket that already contains placeholders could point a tool at another value.
    if detect.PLACEHOLDER.search(f"{subject}\n{body}"):
        return Escalate("reserved_token")
    vault = Vault()
    names = [detect.normalise(ticket.requester_name).strip()]
    subject, body = (detect.replace(text, names, vault) for text in (subject, body))
    if not detect.looks_english(f"{subject}\n{body}"):
        return Escalate("not_english")
    for text in (subject, body):
        if reason := detect.unresolved(text):
            return Escalate(reason)
    return Safe(subject, body, vault)


def check_ticket(ticket: Ticket) -> Safe | Escalate:
    try:
        return _check(ticket)
    except Exception:
        # Fail closed. The exception is not logged because its message may quote the ticket.
        return Escalate("gate_error")


def run_gated[T](ticket: Ticket, model_step: Callable[[Safe], T]) -> T | Escalate:
    """Call model_step only with gate output."""
    result = check_ticket(ticket)
    if isinstance(result, Escalate):
        return result
    return model_step(result)
