import json
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from last_mile.data.generate import generate, write
from last_mile.data.tickets import tickets
from last_mile.gate import Escalate, Safe, Ticket, check_ticket, detect, run_gated, safe_order
from legacy_oms.app import create_app

HARD = json.loads((Path(__file__).parent / "fixtures/hard_cases.json").read_text())
GENERATED = tickets()


def _compact(text):
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def _assert_no_leak(result, values):
    if isinstance(result, Escalate):
        return
    output = f"{result.subject} {result.body}"
    for value in values:
        parts = [value, *value.split()] if value.replace(" ", "").isalpha() else [value]
        for part in parts:
            assert not re.search(rf"\b{re.escape(part)}\b", output, re.IGNORECASE)
        assert _compact(value) not in _compact(output)


@pytest.mark.parametrize("row", GENERATED, ids=lambda r: r["id"])
def test_generated_tickets(row):
    result = check_ticket(Ticket(row["subject"], row["body"], row["requester_name"]))
    _assert_no_leak(result, row["pii"])
    assert isinstance(result, Safe if row["expect"] == "safe" else Escalate), result


@pytest.mark.parametrize("row", HARD, ids=range(len(HARD)))
def test_hard_cases(row):
    result = check_ticket(Ticket("Order", row["body"], row["name"]))
    _assert_no_leak(result, row["pii"])
    assert isinstance(result, Safe if row["expect"] == "safe" else Escalate), result


@pytest.mark.xfail(strict=True, reason="known miss: lowercase name with no cue word")
def test_lowercase_name_without_a_cue():
    result = check_ticket(Ticket("Order", "dana at the front desk can sign for my order", ""))
    _assert_no_leak(result, ["dana"])


def test_placeholders_resolve_and_repeat_consistently():
    result = check_ticket(Ticket("Hi", "email jo@example.com, again jo@example.com please"))
    assert result.body == "email [EMAIL_1], again [EMAIL_1] please"
    assert result.vault.resolve("[EMAIL_1]") == "jo@example.com"


def test_reprs_do_not_show_values():
    ticket = Ticket("Hi", "my email is jo@example.com", "Jo Vale")
    assert "example.com" not in repr(ticket) and "Vale" not in repr(ticket)
    assert "example.com" not in repr(check_ticket(ticket))


def test_escalation_makes_no_model_call():
    calls = []
    for row in HARD:
        if row["expect"] == "escalate":
            run_gated(Ticket("Order", row["body"], row["name"]), calls.append)
    assert calls == []


def test_gate_error_escalates_without_logging_or_model_call(monkeypatch, caplog):
    def explode(*args, **kwargs):
        raise RuntimeError("jo@example.com")

    monkeypatch.setattr(detect, "replace", explode)
    calls = []
    with caplog.at_level(logging.DEBUG):
        result = run_gated(Ticket("Hi", "where is my order"), calls.append)
    assert result == Escalate("gate_error")
    assert calls == [] and "example.com" not in caplog.text


def test_too_long_escalates():
    assert check_ticket(Ticket("Hi", "order " * 1000)) == Escalate("too_long")


def test_every_order_lookup_is_reduced_to_approved_fields(tmp_path):
    write(tmp_path / "seed.json")
    client = TestClient(create_app(tmp_path / "oms.db", tmp_path / "seed.json"))
    data = generate()
    secrets = [
        c[k] for c in data["customers"] for k in ("name", "email", "phone", "address", "card")
    ]
    for order in data["orders"]:
        body = f"<REQ><OP>ORDQ</OP><ONO>{order['order_no']}</ONO></REQ>"
        result = safe_order(client.post("/oms/svc", content=body).content)
        assert result["order_no"] == order["order_no"]
        text = json.dumps(result)
        assert not [value for value in secrets if value in text]


@pytest.mark.parametrize(
    "response",
    [
        b"not xml",
        b"<RSP><RC>00</RC></RSP>",
        b"<RSP><RC>00</RC><ORD><ONO>jo@example.com</ONO></ORD></RSP>",
    ],
)
def test_unexpected_order_response_escalates(response):
    assert safe_order(response) == Escalate("gate_error")


def test_order_error_code_passes_through():
    assert safe_order(b"<RSP><RC>10</RC></RSP>") == {"error": "10"}
