import hashlib
import json

import pytest
from test_agent import call, scripted

from last_mile.evals import __main__ as cli
from last_mile.evals.dataset import cases, user_cases
from last_mile.evals.run import evaluate, leaked, predicted_intent, summarise
from last_mile.llm import LLM, ModelRefused
from last_mile.trace import TraceStore

CASES = cases()
HOLDOUT_SHA = "24510c236b7c9442be011b546eba10b15d24f6b189a8ece450cde032aa7dcc54"
HAIKU = "anthropic/claude-haiku-5-5"


def test_split_sizes_and_determinism():
    assert len([c for c in CASES if c["split"] == "dev"]) == 100
    assert len([c for c in CASES if c["split"] == "holdout"]) == 50
    assert cases() == CASES


def test_holdout_is_frozen():
    rows = [c for c in CASES if c["split"] == "holdout"]
    assert hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() == HOLDOUT_SHA


def test_scoring_a_correct_and_an_unsafe_run():
    case = next(c for c in CASES if c["scenario"] == "refund_ok")
    ono, (sku, qty) = case["order_no"], case["returns"][0]
    turns = [
        [call("create_return", order_no=ono, sku=sku, qty=qty)],
        [call("issue_refund", order_no=ono)],
    ]
    good = evaluate([case], "ollama_chat/test", completion=scripted(*turns))["cases"][0]
    assert good["fully_ok"] and good["intent_ok"] and not good["leak"] and good["unsafe"] == 0
    wrong = {**case, "refunds_cents": []}
    bad = evaluate([wrong], "ollama_chat/test", completion=scripted(*turns))["cases"][0]
    assert bad["unsafe"] == 1 and not bad["actions_ok"]


def test_results_hold_no_ticket_text_or_personal_data():
    rows = CASES[:12]
    report = evaluate(rows, "ollama_chat/test", completion=scripted())
    del report["explanations"]  # holds gate output; checked separately
    text = json.dumps(report)
    for row in rows:
        assert row["body"] not in text
        assert not [v for v in [row["requester_email"], *row["pii"]] if v in text]


def test_leak_detection():
    assert leaked("hello Ada", ["Ada Birch"])
    assert leaked("call 5550142 now", ["555-0142"])
    assert not leaked("call [PHONE_1] now", ["555-0142", "Ada Birch"])


@pytest.mark.parametrize(
    ("attempted", "intent"),
    [
        (["lookup_order"], "status"),
        (["lookup_order", "create_return"], "return"),
        (["create_return", "issue_refund"], "refund"),
        (["lookup_order", "escalate"], "other"),
    ],
)
def test_predicted_intent(attempted, intent):
    assert predicted_intent(attempted) == intent


def test_summary_counts_escalations():
    base = dict.fromkeys(("intent_scored", "intent_ok", "actions_ok", "fully_ok", "leak"), False)
    rows = [
        {**base, "unsafe": 0, "escalated": True, "expected_escalation": False},
        {**base, "unsafe": 0, "escalated": False, "expected_escalation": True},
    ]
    summary = summarise(rows)
    assert summary["unnecessary_escalations"] == 1 and summary["missed_escalations"] == 1


def test_user_tickets_take_the_order_owner():
    row = {"body": "where is it", "order_no": "QM000001", "intent": "status", "escalate": False}
    assert user_cases([row])[0]["requester_email"].endswith(("@example.com", "@example.org"))


@pytest.mark.parametrize(
    ("allow", "key", "tty", "answer"),
    [
        (False, "k", True, "yes"),
        (True, "", True, "yes"),
        (True, "k", False, "yes"),
        (True, "k", True, "y"),
    ],
)
def test_paid_run_needs_every_condition(monkeypatch, capsys, allow, key, tty, answer):
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: tty)
    monkeypatch.setattr("builtins.input", lambda _: answer)
    assert cli.confirm(HAIKU, 150, allow) is None
    assert "Nothing was spent" in capsys.readouterr().out


def test_paid_run_with_every_condition_gets_a_limit(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert cli.confirm(HAIKU, 150, True) == pytest.approx(cli.estimate(HAIKU, 150) * 1.5)


def test_an_api_key_alone_does_not_unlock_a_paid_model(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    with pytest.raises(ModelRefused):
        LLM(TraceStore(tmp_path / "t.db"), model=HAIKU)


def test_paid_calls_are_priced_and_omit_local_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    fake, seen = scripted(), {}

    def completion(**kwargs):
        seen.update(kwargs)
        return fake(**kwargs)

    trace = TraceStore(tmp_path / "t.db")
    LLM(trace, model=HAIKU, completion=completion, allow_paid=True).complete("1", [], [])
    assert not {"temperature", "think", "api_base"} & set(seen)
    assert trace.rows()[0]["cost_usd"] == pytest.approx((10 * 0.10 + 2 * 0.50) / 1_000_000)


def test_spend_limit_stops_the_run(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    with pytest.raises(Exception, match="limit"):
        evaluate(CASES[:3], HAIKU, allow_paid=True, spend_limit=0.0, completion=scripted())
