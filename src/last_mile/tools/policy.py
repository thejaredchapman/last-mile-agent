"""Store policy as pure functions. A refusal is a fixed reason code, or None if allowed."""

from datetime import date, datetime

RETURN_WINDOW_DAYS = 30
AUTO_REFUND_LIMIT_CENTS = 10_000


def check_return(order: dict, sku: str, qty: int, today: date) -> str | None:
    if order["status"] != "D" or not order["delivered"]:
        return "not_delivered"
    delivered = datetime.strptime(order["delivered"], "%Y%m%d").date()
    if (today - delivered).days > RETURN_WINDOW_DAYS:
        return "outside_return_window"
    lines = [item for item in order["items"] if item["sku"] == sku]
    if not lines:
        return "item_not_on_order"
    if any(item["final_sale"] for item in lines):
        return "final_sale"
    returned = sum(r["qty"] for r in order["returns"] if r["sku"] == sku)
    if qty < 1 or qty > sum(item["qty"] for item in lines) - returned:
        return "quantity_not_available"
    return None


def refund_due(order: dict) -> tuple[int, str | None]:
    """Return the amount owed for recorded returns, and why it cannot be paid automatically."""
    prices = {item["sku"]: item["unit_cents"] for item in order["items"]}
    if not order["returns"]:
        return 0, "no_return_recorded"
    refunded = sum(order["refunds_cents"])
    amount = sum(prices[r["sku"]] * r["qty"] for r in order["returns"]) - refunded
    if amount <= 0:
        return 0, "already_refunded"
    if refunded + amount > AUTO_REFUND_LIMIT_CENTS:
        return amount, "over_refund_limit"
    return amount, None
