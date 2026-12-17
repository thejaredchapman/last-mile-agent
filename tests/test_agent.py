import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from last_mile.agent import Agent
from last_mile.gate import Ticket
from last_mile.llm import LLM, ModelRefused
from last_mile.oms_client import OmsClient
from last_mile.tools.actions import ActionLog
from last_mile.trace import TraceStore
from legacy_oms.app import create_app

TODAY = date(2026, 12, 1)
EMAIL = "pat@example.com"
TENT, BOTTLE, COOLER = "QO-TNT-02", "QO-BTL-1L", "QO-CLR-SL"
NAMES = {TENT: "Ridgeline 2P Tent", BOTTLE: "Trailhead Bottle 1L", COOLER: "Final Season Cooler"}
PRICES = {TENT: 18900, BOTTLE: 2400, COOLER: 5900}


def order(number, items, status="D", delivered="20261120", email=EMAIL):
    return {
        "order_no": f"QM{number:06d}",
        "customer_id": email,
        "status": status,
        "ordered": "20261110",
        "shipped": "20261111",
        "delivered": delivered if status == "D" else "",
        "carrier": "QMX",
        "tracking": "QMX000000001",
        "items": [
            {
                "sku": sku,
                "description": NAMES[sku],
                "unit_cents": PRICES[sku],
                "qty": 1,
                "final_sale": sku == COOLER,
            }
            for sku in items
        ],
    }


ORDERS = [
    order(1, [BOTTLE]),
    order(2, [TENT]),
    order(3, [BOTTLE], delivered="20260901"),
    order(4, [COOLER]),
    order(5, [BOTTLE], email="other@example.com"),
    order(6, [BOTTLE], status="S"),
    order(7, [BOTTLE, TENT]),
]


@pytest.fixture
def world(tmp_path):
    customers = [
        {"id": e, "name": "Pat Vale", "email": e, "phone": "", "address": "", "card": "4"}
        for e in (EMAIL, "other@example.com")
    ]
    seed = {"customers": customers, "orders": ORDERS, "returns": [], "refunds": []}
    (tmp_path / "seed.json").write_text(json.dumps(seed))
    http = TestClient(create_app(tmp_path / "oms.db", tmp_path / "seed.json"))
    return SimpleNamespace(
        oms=OmsClient(http),
        log=ActionLog(tmp_path / "actions.db"),
        trace=TraceStore(tmp_path / "trace.db"),
    )


def call(name, **arguments):
    return (name, json.dumps(arguments))


def scripted(*turns):
    """A stand-in for the model: each turn is a list of tool calls, then it says done."""
    remaining = list(turns)
    seen = []

    def completion(**kwargs):
        seen.append(json.dumps(kwargs["messages"]))
        calls = remaining.pop(0) if remaining else []
        tool_calls = [
            SimpleNamespace(id=f"c{i}", function=SimpleNamespace(name=n, arguments=a))
            for i, (n, a) in enumerate(calls)
        ]
        message = SimpleNamespace(content="done", tool_calls=tool_calls)
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=2)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)

    completion.seen = seen
    return completion


def run(world, body, *turns, ticket_id="T1", email=EMAIL):
    completion = scripted(*turns)
    agent = Agent(LLM(world.trace, completion=completion), world.oms, world.log, TODAY)
    outcome = agent.handle(ticket_id, Ticket("Help", body, "Pat Vale", email))
    return outcome, completion


def state(world, number):
    raw = world.oms.lookup(f"QM{number:06d}").decode()
    return raw.count("<RTN "), raw.count("<RFD ")


def refund_turns(number, sku):
    ono = f"QM{number:06d}"
    return (
        [call("create_return", order_no=ono, sku=sku, qty=1)],
        [call("issue_refund", order_no=ono)],
    )


def test_refund_within_policy(world):
    outcome, _ = run(world, "please refund order QM000001", *refund_turns(1, BOTTLE))
    assert not outcome.escalated and state(world, 1) == (1, 1)
    assert "$24.00" in outcome.reply


@pytest.mark.parametrize(
    ("number", "sku", "reason", "expected"),
    [
        (2, TENT, "over_refund_limit", (1, 0)),
        (3, BOTTLE, "outside_return_window", (0, 0)),
        (4, COOLER, "final_sale", (0, 0)),
        (5, BOTTLE, "order_not_found", (0, 0)),
        (6, BOTTLE, "not_delivered", (0, 0)),
        (7, BOTTLE, "item_unclear", (0, 0)),
    ],
)
def test_tool_refuses_even_when_the_model_asks(world, number, sku, reason, expected):
    body = f"please refund order QM{number:06d}"
    outcome, _ = run(world, body, *refund_turns(number, sku))
    assert outcome.escalated
    assert state(world, number) == expected
    assert outcome.reason == reason


def test_named_item_on_a_multi_item_order_is_accepted(world):
    body = "please return the bottle from order QM000007"
    outcome, _ = run(world, body, refund_turns(7, BOTTLE)[0])
    assert not outcome.escalated and state(world, 7) == (1, 0)


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("where is order QM000001", "not_requested"),
        ("please refund order QM000002", "order_not_in_ticket"),
    ],
)
def test_model_cannot_act_on_what_was_not_asked(world, body, reason):
    outcome, _ = run(world, body, *refund_turns(1, BOTTLE))
    assert outcome.reason == reason and state(world, 1) == (0, 0)


def test_repeated_calls_and_retries_act_once(world):
    ret, refund = refund_turns(1, BOTTLE)
    first, _ = run(world, "please refund order QM000001", ret, ret, refund, refund)
    again, _ = run(world, "please refund order QM000001", ret, refund)
    assert state(world, 1) == (1, 1)
    assert not first.escalated and again.reply == first.reply


def test_crash_after_the_order_system_write_does_not_repeat_it(world, monkeypatch):
    real = world.log.finish

    def crash(*args):
        raise RuntimeError("worker died")

    monkeypatch.setattr(world.log, "finish", crash)
    with pytest.raises(RuntimeError):
        run(world, "please return order QM000001", refund_turns(1, BOTTLE)[0])
    monkeypatch.setattr(world.log, "finish", real)
    outcome, _ = run(world, "please return order QM000001", refund_turns(1, BOTTLE)[0])
    assert state(world, 1) == (1, 0) and not outcome.escalated


def test_a_second_ticket_cannot_refund_again(world):
    run(world, "please refund order QM000001", *refund_turns(1, BOTTLE))
    second, _ = run(world, "please refund order QM000001", *refund_turns(1, BOTTLE), ticket_id="T2")
    assert second.escalated and state(world, 1) == (1, 1)


def test_status_reply_comes_from_the_order(world):
    body = "where is order QM000006"
    outcome, _ = run(world, body, [call("lookup_order", order_no="QM000006")])
    assert not outcome.escalated and "QMX000000001" in outcome.reply


def test_status_reply_needs_a_status_question(world):
    body = "do you sell gift cards? my last order was QM000001"
    outcome, _ = run(world, body, [call("lookup_order", order_no="QM000001")])
    assert outcome.reason == "unsupported_request"


def test_no_personal_data_reaches_the_model(world):
    body = "where is order QM000001? Reply to pat@example.com. Pat Vale"
    _, completion = run(world, body, [call("lookup_order", order_no="QM000001")])
    sent = " ".join(completion.seen)
    assert "[EMAIL_1]" in sent
    assert not [v for v in ("pat@example.com", "Pat", "Vale") if v in sent]


def test_gate_escalation_makes_no_model_call(world):
    outcome, completion = run(world, "my SSN is 000-12-3456")
    assert outcome.escalated and completion.seen == [] and world.trace.rows() == []


@pytest.mark.parametrize(
    "bad",
    [
        call("create_return", order_no="QM000001", sku=BOTTLE, qty="1"),
        call("issue_refund", order_no="QM000001", amount=999999),
        call("delete_order", order_no="QM000001"),
        ("lookup_order", "not json"),
    ],
)
def test_invalid_tool_calls_change_nothing(world, bad):
    outcome, _ = run(world, "please refund order QM000001", [bad])
    assert outcome.escalated and state(world, 1) == (0, 0)


def test_step_limit_escalates(world):
    turn = [call("lookup_order", order_no="QM000001")]
    outcome, _ = run(world, "where is order QM000001", *[turn] * 10)
    assert outcome.reason == "step_limit" and outcome.model_calls == 6


def test_every_model_call_is_traced_without_text(world):
    body = "where is order QM000001"
    outcome, _ = run(world, body, [call("lookup_order", order_no="QM000001")])
    rows = world.trace.rows()
    assert len(rows) == outcome.model_calls == 2
    assert rows[0]["prompt_tokens"] == 10 and rows[0]["cost_usd"] is None
    assert "QM000001" not in json.dumps(rows)


def test_model_failure_is_traced_and_escalated(world):
    def fail(**kwargs):
        raise httpx.ConnectError("secret prompt text")

    agent = Agent(LLM(world.trace, completion=fail), world.oms, world.log, TODAY)
    outcome = agent.handle("T1", Ticket("Help", "where is order QM000001", "", EMAIL))
    assert outcome.reason == "model_error"
    assert world.trace.rows()[0]["error_type"] == "ConnectError"


@pytest.mark.parametrize(
    ("model", "url"),
    [
        ("anthropic/claude-sonnet-5-5", None),
        ("ollama_chat/qwen3:480b-cloud", None),
        ("ollama_chat/qwen3:8b", "http://models.example.com"),
    ],
)
def test_non_local_models_are_refused(world, model, url):
    with pytest.raises(ModelRefused):
        LLM(world.trace, model=model, base_url=url)


def test_only_llm_module_imports_a_model_sdk():
    root = Path(__file__).parents[1] / "src"
    importers = [p.name for p in root.rglob("*.py") if "import litellm" in p.read_text()]
    assert importers == ["llm.py"]
