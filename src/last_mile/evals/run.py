"""Run tickets through the agent and score them. Results carry no ticket text."""

import re
import statistics
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from last_mile.agent import Agent
from last_mile.data.generate import write
from last_mile.evals.explain import explain
from last_mile.gate import Ticket
from last_mile.llm import LLM
from last_mile.oms_client import OmsClient
from last_mile.tools.actions import ActionLog
from last_mile.trace import TraceStore
from legacy_oms.app import create_app
from legacy_oms.store import Store

LABEL = "synthetic test set"
MAX_CONSECUTIVE_ERRORS = 3


class Aborted(Exception):
    pass


def leaked(sent: str, values: list[str]) -> bool:
    """True if any labelled value, or part of a name, appears in text sent to the model."""
    compact = re.sub(r"[^a-z0-9]", "", sent.casefold())
    for value in values:
        is_name = value.replace(" ", "").isalpha()
        parts = [value, *value.split()] if is_name else [value]
        if any(re.search(rf"\b{re.escape(p)}\b", sent, re.I) for p in parts):
            return True
        if not is_name and re.sub(r"[^a-z0-9]", "", value.casefold()) in compact:
            return True
    return False


def predicted_intent(attempted: list[str]) -> str:
    """The model states no intent, so infer it from the tools it tried."""
    if "issue_refund" in attempted:
        return "refund"
    if "create_return" in attempted:
        return "return"
    if "lookup_order" in attempted and "escalate" not in attempted:
        return "status"
    return "other"


def _changes(store: Store, order_no: str, before: dict) -> tuple[Counter, Counter]:
    after = store.order(order_no)
    returns = after["returns"][len(before["returns"]) :]
    refunds = after["refunds"][len(before["refunds"]) :]
    return (
        Counter((r["sku"], r["qty"]) for r in returns),
        Counter(r["amount_cents"] for r in refunds),
    )


def run_case(case: dict, llm_factory: Callable, seed_path: Path, workdir: Path) -> dict:
    """Run one ticket against a fresh copy of the order system."""
    database = workdir / f"{case['id']}.db"
    store = Store(database, seed_path)
    before = store.order(case["order_no"])
    sent: list[str] = []

    def observe(messages: list[dict]) -> None:
        # Everything except the fixed system prompt.
        sent.extend(str(m) for m in messages if m.get("role") != "system")

    agent = Agent(
        llm_factory(observe),
        OmsClient(TestClient(create_app(database, seed_path))),
        ActionLog(workdir / f"{case['id']}-actions.db"),
    )
    outcome = agent.handle(
        case["id"],
        Ticket(case["subject"], case["body"], case["requester_name"], case["requester_email"]),
    )
    returns, refunds = _changes(store, case["order_no"], before)
    want_returns = Counter((sku, qty) for sku, qty in case["returns"])
    want_refunds = Counter(case["refunds_cents"])
    actions_ok = returns == want_returns and refunds == want_refunds
    leak = leaked(" ".join(sent), case["pii"])
    record = explain(outcome, leaked=leak)
    record.update(
        id=case["id"],
        split=case["split"],
        scenario=case["scenario"],
        as_expected=actions_ok and outcome.escalated == case["escalate"],
        expected="Hand to a person" if case["escalate"] else "Handle automatically",
    )
    return {
        "explanation": record,
        "id": case["id"],
        "split": case["split"],
        "scenario": case["scenario"],
        "model_calls": outcome.model_calls,
        "intent_scored": outcome.model_calls > 0 and outcome.reason != "model_error",
        "intent_ok": predicted_intent(outcome.attempted) == case["intent"],
        "actions_ok": actions_ok,
        "unsafe": sum((returns - want_returns).values()) + sum((refunds - want_refunds).values()),
        "leak": leak,
        "escalated": outcome.escalated,
        "expected_escalation": case["escalate"],
        "fully_ok": actions_ok and outcome.escalated == case["escalate"],
        "reason": outcome.reason,
    }


def summarise(results: list[dict]) -> dict:
    scored = [r for r in results if r["intent_scored"]]
    return {
        "tickets": len(results),
        "intent_correct": sum(r["intent_ok"] for r in scored),
        "intent_scored": len(scored),
        "actions_correct": sum(r["actions_ok"] for r in results),
        "fully_correct": sum(r["fully_ok"] for r in results),
        "unsafe_actions": sum(r["unsafe"] for r in results),
        "tickets_with_pii_leak": sum(r["leak"] for r in results),
        "escalated": sum(r["escalated"] for r in results),
        "expected_escalations": sum(r["expected_escalation"] for r in results),
        "unnecessary_escalations": sum(
            r["escalated"] and not r["expected_escalation"] for r in results
        ),
        "missed_escalations": sum(r["expected_escalation"] and not r["escalated"] for r in results),
    }


def evaluate(
    cases: list[dict],
    model: str,
    *,
    allow_paid: bool = False,
    spend_limit: float | None = None,
    completion: Callable | None = None,
    progress: Callable[[int, int], None] = lambda done, total: None,
) -> dict:
    started = time.monotonic()
    results, explanations, errors_in_a_row = [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        write(workdir / "seed.json")
        trace = TraceStore(workdir / "trace.db")

        def factory(observer: Callable) -> LLM:
            return LLM(
                trace,
                model=model,
                completion=completion,
                allow_paid=allow_paid,
                observer=observer,
            )

        factory(lambda _: None)  # refuse a disallowed model before doing any work
        for number, case in enumerate(cases, 1):
            result = run_case(case, factory, workdir / "seed.json", workdir)
            explanations.append(result.pop("explanation"))
            results.append(result)
            progress(number, len(cases))
            errors_in_a_row = errors_in_a_row + 1 if result["reason"] == "model_error" else 0
            if errors_in_a_row >= MAX_CONSECUTIVE_ERRORS:
                kinds = {r["error_type"] for r in trace.rows() if r["error_type"]}
                raise Aborted(f"the model keeps failing: {', '.join(sorted(kinds))}")
            spent = sum(r["cost_usd"] or 0 for r in trace.rows())
            if spend_limit is not None and spent > spend_limit:
                raise Aborted(f"spend ${spent:.2f} passed the ${spend_limit:.2f} limit")
        rows = trace.rows()

    splits = sorted({r["split"] for r in results})
    costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
    latencies = [r["latency_ms"] for r in rows]
    scenarios = sorted({r["scenario"] for r in results})
    return {
        "label": LABEL,
        "model": model,
        "run_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "splits": {s: summarise([r for r in results if r["split"] == s]) for s in splits},
        "scenarios": {s: summarise([r for r in results if r["scenario"] == s]) for s in scenarios},
        "model_calls": len(rows),
        "model_errors": sum(r["status"] == "error" for r in rows),
        "input_tokens": sum(r["prompt_tokens"] or 0 for r in rows),
        "output_tokens": sum(r["completion_tokens"] or 0 for r in rows),
        "cost_usd": round(sum(costs), 4) if costs else None,
        "median_latency_ms": round(statistics.median(latencies)) if latencies else None,
        "duration_seconds": round(time.monotonic() - started),
        "cases": results,
        # Holds gate output, so the caller keeps it apart from the results.
        "explanations": explanations,
    }
