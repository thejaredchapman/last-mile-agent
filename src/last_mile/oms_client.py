"""Talk XML to the legacy order system."""

import xml.etree.ElementTree as ET

import httpx
from defusedxml.ElementTree import fromstring


class OmsClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def _send(self, op: str, order_no: str, children: list[ET.Element]) -> bytes:
        request = ET.Element("REQ")
        ET.SubElement(request, "OP").text = op
        ET.SubElement(request, "ONO").text = order_no
        request.extend(children)
        response = self._http.post("/oms/svc", content=ET.tostring(request))
        response.raise_for_status()
        return response.content

    def lookup(self, order_no: str) -> bytes:
        """Raw response. It holds personal data: never pass it to a model."""
        return self._send("ORDQ", order_no, [])

    def create_return(self, order_no: str, sku: str, qty: int, ref: str) -> str | None:
        """Return the RMA number, or None if the system refused."""
        item = ET.Element("ITM", SKU=sku, QTY=str(qty))
        return self._result("RTNC", order_no, [item, _text("CREF", ref)], "RMA")

    def refund(self, order_no: str, amount_cents: int, ref: str) -> str | None:
        children = [_text("AMT", amount_cents), _text("CREF", ref)]
        return self._result("RFDC", order_no, children, "RFN")

    def _result(self, op: str, order_no: str, children: list[ET.Element], tag: str) -> str | None:
        reply = fromstring(self._send(op, order_no, children), forbid_dtd=True)
        return reply.findtext(tag) if reply.findtext("RC") == "00" else None


def _text(tag: str, value: object) -> ET.Element:
    node = ET.Element(tag)
    node.text = str(value)
    return node
