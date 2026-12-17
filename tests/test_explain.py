import json
import re
from pathlib import Path

from test_agent import call, scripted

from last_mile.evals.dataset import cases
from last_mile.evals.explain import REASONS, explain
from last_mile.evals.run import evaluate

CASES = cases()


def run(case, *turns):
    report = evaluate([case], "ollama_chat/test", completion=scripted(*turns))
    return report["explanations"][0]


def first(scenario):
    return next(c for c in CASES if c["scenario"] == scenario)


def test_every_reason_code_has_plain_words():
    source = Path(__file__).parents[1] / "src/last_mile"
    files = [
        source / "agent.py",
        source / "worker.py",
        source / "tools/actions.py",
        source / "tools/policy.py",
        source / "gate/gate.py",
        source / "gate/detect.py",
    ]
    text = "\n".join(f.read_text() for f in files)
    codes = set(re.findall(r'(?:reason = |Escalate\(|return |"error": )"([a-z]+_[a-z_]+)"', text))
    codes |= set(re.findall(r'return 0, "([a-z_]+)"', text))
    assert len(codes) > 15
    assert codes <= set(REASONS), codes - set(REASONS)


def test_raw_personal_data_never_reaches_the_page():
    records = [run(case) for case in CASES[:30]]
    text = json.dumps(records)
    for case in CASES[:30]:
        assert not [v for v in [case["requester_email"], *case["pii"]] if v in text]


def test_a_gate_handover_shows_no_ticket_text():
    record = run(first("third_party"))
    assert record["model_saw"] is None and record["steps"] == [] and record["reply"] is None
    assert record["summary"].startswith("Handed to a person.")


def test_refused_steps_are_explained_and_bad_arguments_dropped():
    case = first("return_outside_window")
    ono, sku = case["order_no"], "QO-TNT-02"
    record = run(
        case,
        [call("create_return", order_no=ono, sku=sku, qty=1, note="jo@example.com")],
        [call("create_return", order_no=ono, sku=sku, qty=1)],
    )
    assert [s["allowed"] for s in record["steps"]] == [False, False]
    assert record["steps"][0]["details"] == {} and "example.com" not in json.dumps(record)


def test_text_is_withheld_if_something_leaked():
    from last_mile.agent import Outcome

    outcome = Outcome("1", seen=("Help", "dana can sign"), reply="x")
    assert explain(outcome, leaked=True)["model_saw"] is None
