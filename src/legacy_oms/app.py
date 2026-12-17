"""Mock legacy order system: one XML endpoint with deliberately awkward behaviour.

See docs/decisions/0002-legacy-oms-design.md for the quirks and why they exist.
"""

import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from fastapi import FastAPI, Request, Response

from legacy_oms.store import Store

MAX_BODY_BYTES = 65_536

OK = "00"
NOT_FOUND = "10"
MALFORMED = "20"
BAD_LINE = "30"
UNKNOWN_OP = "40"

ORDER_NO = re.compile(r"QM[0-9]{6}")
CLIENT_REF = re.compile(r"[A-Za-z0-9_-]{1,64}")
POSITIVE_INT = re.compile(r"[1-9][0-9]{0,8}")


class OmsError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _field(node: ET.Element, tag: str, pattern: re.Pattern[str]) -> str:
    value = (node.findtext(tag) or "").strip()
    if not pattern.fullmatch(value):
        raise OmsError(MALFORMED)
    return value


def _client_ref(request: ET.Element) -> str:
    return _field(request, "CREF", CLIENT_REF) if request.find("CREF") is not None else ""


def _child(parent: ET.Element, tag: str, text: object = None, **attrs: object) -> ET.Element:
    node = ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})
    if text is not None:
        node.text = str(text)
    return node


def _lookup(store: Store, order: dict, request: ET.Element, response: ET.Element) -> None:
    head = _child(response, "ORD")
    for tag, key in [
        ("ONO", "order_no"),
        ("STS", "status"),
        ("ODT", "ordered"),
        ("SDT", "shipped"),
        ("DDT", "delivered"),
        ("CRR", "carrier"),
        ("TRK", "tracking"),
    ]:
        _child(head, tag, order[key])
    customer = order["customer"]
    cust = _child(head, "CUST", ID=customer["id"])
    for tag, key in [("NM", "name"), ("EM", "email"), ("PH", "phone"), ("ADR", "address")]:
        _child(cust, tag, customer[key])
    # A real legacy quirk worth reproducing: the full card number comes back.
    _child(head, "PAY", CC=customer["card"])
    items = _child(head, "ITMS")
    for item in order["items"]:
        _child(
            items,
            "ITM",
            item["description"],
            SKU=item["sku"],
            QTY=item["qty"],
            AMT=item["unit_cents"],
            FS="Y" if item["final_sale"] else "N",
        )
    returns = _child(head, "RTNS")
    for row in order["returns"]:
        _child(returns, "RTN", ID=row["id"], SKU=row["sku"], QTY=row["qty"], CREF=row["client_ref"])
    refunds = _child(head, "RFDS")
    for row in order["refunds"]:
        _child(refunds, "RFD", ID=row["id"], AMT=row["amount_cents"], CREF=row["client_ref"])


def _create_return(store: Store, order: dict, request: ET.Element, response: ET.Element) -> None:
    on_order = {item["sku"]: item["qty"] for item in order["items"]}
    lines = []
    for node in request.findall("ITM"):
        sku, qty = node.get("SKU", ""), node.get("QTY", "")
        if not POSITIVE_INT.fullmatch(qty):
            raise OmsError(MALFORMED)
        # Checked per line only: earlier returns are ignored, as a legacy system might.
        if sku not in on_order or int(qty) > on_order[sku]:
            raise OmsError(BAD_LINE)
        lines.append((sku, int(qty)))
    if not lines:
        raise OmsError(MALFORMED)
    _child(response, "RMA", store.add_return(order["order_no"], lines, _client_ref(request)))


def _create_refund(store: Store, order: dict, request: ET.Element, response: ET.Element) -> None:
    amount = int(_field(request, "AMT", POSITIVE_INT))
    # No check against the order total or earlier refunds: the caller has to enforce that.
    _child(response, "RFN", store.add_refund(order["order_no"], amount, _client_ref(request)))


OPERATIONS = {"ORDQ": _lookup, "RTNC": _create_return, "RFDC": _create_refund}


def handle(store: Store, body: bytes) -> bytes:
    """Turn a request document into a response document. Errors are codes in the body."""
    response = ET.Element("RSP")
    code = _child(response, "RC", OK)
    try:
        if len(body) > MAX_BODY_BYTES:
            raise OmsError(MALFORMED)
        try:
            request = fromstring(body, forbid_dtd=True)
        except (ET.ParseError, DefusedXmlException, ValueError, LookupError) as error:
            raise OmsError(MALFORMED) from error
        if request.tag != "REQ":
            raise OmsError(MALFORMED)
        operation = OPERATIONS.get((request.findtext("OP") or "").strip())
        if operation is None:
            raise OmsError(UNKNOWN_OP)
        order = store.order(_field(request, "ONO", ORDER_NO))
        if order is None:
            raise OmsError(NOT_FOUND)
        operation(store, order, request, response)
    except OmsError as error:
        code.text = error.code
    return ET.tostring(response, encoding="utf-8", xml_declaration=True)


def create_app(db_path: Path, seed_path: Path) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    store = Store(db_path, seed_path)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/oms/svc")
    async def service(request: Request) -> Response:
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY_BYTES:
                break
        return Response(handle(store, bytes(body)), media_type="application/xml")

    return app


def app_from_env() -> FastAPI:
    return create_app(Path(os.environ["OMS_DB_PATH"]), Path(os.environ["OMS_SEED_PATH"]))
