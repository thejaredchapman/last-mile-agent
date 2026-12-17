"""Turn a run into a plain-language record for the ticket page.

Only gate output goes in. Raw ticket text and tool arguments that failed validation never do.
"""

import re

from last_mile.agent import Outcome

REASONS = {
    "unresolved_name": "Something might be a person's name, and it could not be safely hidden.",
    "unresolved_address": "Something might be an address, and it could not be safely hidden.",
    "unresolved_number": "A long number could not be identified, so it might be private.",
    "unresolved_contact": "Something might be contact details that could not be safely hidden.",
    "sensitive_content": "The ticket mentions highly sensitive information.",
    "not_english": "The ticket does not appear to be in English.",
    "unsupported_script": "The ticket uses an alphabet the system cannot check.",
    "empty": "The ticket had no message.",
    "too_long": "The ticket was too long to check safely.",
    "reserved_token": "The ticket contained text that imitates a hidden-detail marker.",
    "gate_error": "The privacy check failed, so nothing was sent to the model.",
    "order_not_found": "No such order exists for this customer.",
    "order_not_in_ticket": "The model asked about an order the customer did not mention.",
    "not_requested": "The model tried an action the ticket did not clearly ask for.",
    "item_unclear": "The order has several items and the ticket did not say which one.",
    "not_delivered": "The order has not been delivered, so it cannot be returned yet.",
    "outside_return_window": "The 30-day return window has passed.",
    "final_sale": "The item was sold as final sale.",
    "item_not_on_order": "That item is not on the order.",
    "quantity_not_available": "There are not that many items left to return.",
    "no_return_recorded": "A refund needs a recorded return first.",
    "already_refunded": "This has already been refunded.",
    "over_refund_limit": "The refund is above the $100 automatic limit.",
    "unsupported_request": "This is not an order status, return or refund question.",
    "request_not_completed": "What the customer asked for was not completed.",
    "nothing_looked_up": "The model did not look up any order.",
    "step_limit": "The model used all its steps without finishing.",
    "model_escalated": "The model chose to hand this to a person.",
    "model_error": "The model could not be reached or failed.",
    "unreadable_order": "The order system sent something unexpected.",
    "oms_refused": "The order system rejected the action.",
    "unreported_action": "An action was taken that the reply does not mention.",
    "invalid_arguments": "The model filled in the tool incorrectly.",
    "unknown_tool": "The model asked for a tool that does not exist.",
}
TOOLS = {
    "lookup_order": "Look up the order",
    "create_return": "Open a return",
    "issue_refund": "Issue a refund",
    "escalate": "Hand over to a person",
}
_PLACEHOLDER = re.compile(r"\[(EMAIL|PHONE|CARD|ADDRESS|NAME)_[0-9]+\]")
_KINDS = {
    "EMAIL": "email address",
    "PHONE": "phone number",
    "CARD": "card number",
    "ADDRESS": "address",
    "NAME": "name",
}


def why(reason: str | None) -> str:
    return REASONS.get(reason, "Handed over for a reason with no description yet.")


def _hidden(seen: tuple[str, str]) -> list[str]:
    markers = {m.group() for text in seen for m in _PLACEHOLDER.finditer(text)}
    counts: dict[str, int] = {}
    for marker in markers:
        kind = _KINDS[_PLACEHOLDER.fullmatch(marker).group(1)]
        counts[kind] = counts.get(kind, 0) + 1
    return [f"{count} x {kind}" for kind, count in sorted(counts.items())]


def explain(outcome: Outcome, *, leaked: bool) -> dict:
    """leaked: a labelled value got through the gate, so the text must not be shown."""
    seen = None if leaked else outcome.seen
    steps = [
        {
            "tool": TOOLS.get(step["tool"], "Unknown tool"),
            "details": step["details"],
            "allowed": step["error"] is None,
            "note": why(step["error"]) if step["error"] else "Allowed.",
        }
        for step in outcome.steps
    ]
    did_something = bool(outcome.returns or outcome.refunds)
    if outcome.escalated:
        summary = f"Handed to a person. {why(outcome.reason)}"
    elif did_something:
        summary = "Handled: the request was within store policy."
    else:
        summary = "Handled: the order status was looked up and reported."
    return {
        "handled": not outcome.escalated,
        "summary": summary,
        "reason_code": outcome.reason,
        "model_saw": {"subject": seen[0], "body": seen[1]} if seen else None,
        "hidden": _hidden(seen) if seen else [],
        "steps": steps,
        # Mirrors the worker: no public reply on a handover unless something was done.
        "reply": outcome.reply if not outcome.escalated or did_something else None,
    }
