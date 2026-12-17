"""Reduce an order system response to approved, format-checked fields."""

import re
import xml.etree.ElementTree as ET

from defusedxml.ElementTree import fromstring

from last_mile.gate import detect
from last_mile.gate.gate import Escalate

_DATE = r"(?:[0-9]{8})?"


def _take(value: str | None, pattern: str) -> str:
    value = value or ""
    if not re.fullmatch(pattern, value):
        raise ValueError("unexpected field format")
    return value


def _description(value: str | None) -> str:
    value = detect.normalise(value or "")
    if detect.unresolved(value):
        raise ValueError("unexpected text in item description")
    return value


def _order(root: ET.Element) -> dict:
    code = _take(root.findtext("RC"), r"[0-9]{2}")
    if code != "00":
        return {"error": code}
    order = root.find("ORD")
    if order is None:
        raise ValueError("missing order")
    # Customer and payment elements are never read.
    return {
        "order_no": _take(order.findtext("ONO"), r"QM[0-9]{6}"),
        "status": _take(order.findtext("STS"), r"[PSDX]"),
        "ordered": _take(order.findtext("ODT"), _DATE),
        "shipped": _take(order.findtext("SDT"), _DATE),
        "delivered": _take(order.findtext("DDT"), _DATE),
        "carrier": _take(order.findtext("CRR"), r"(?:QMX)?"),
        "tracking": _take(order.findtext("TRK"), r"(?:QMX[0-9]{9})?"),
        "items": [
            {
                "sku": _take(i.get("SKU"), r"QO-[A-Z]{3}-[A-Z0-9]{2}"),
                "description": _description(i.text),
                "qty": int(_take(i.get("QTY"), r"[0-9]{1,3}")),
                "unit_cents": int(_take(i.get("AMT"), r"[0-9]{1,9}")),
                "final_sale": _take(i.get("FS"), r"[YN]") == "Y",
            }
            for i in order.findall("ITMS/ITM")
        ],
        "returns": [
            {
                "sku": _take(r.get("SKU"), r"QO-[A-Z]{3}-[A-Z0-9]{2}"),
                "qty": int(_take(r.get("QTY"), r"[0-9]{1,3}")),
            }
            for r in order.findall("RTNS/RTN")
        ],
        "refunds_cents": [
            int(_take(r.get("AMT"), r"[0-9]{1,9}")) for r in order.findall("RFDS/RFD")
        ],
    }


def safe_order(response: bytes) -> dict | Escalate:
    try:
        return _order(fromstring(response, forbid_dtd=True))
    except Exception:
        return Escalate("gate_error")
