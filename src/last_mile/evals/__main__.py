"""Command line for make eval and make eval-paid."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from last_mile.evals.dataset import cases, user_cases
from last_mile.evals.run import LABEL, Aborted, evaluate
from last_mile.llm import DEFAULT_MODEL, PRICES, PRICES_CHECKED

OUT = Path("data/generated/eval")
UI_RESULTS = Path("ui/public/results.json")
UI_TICKETS = Path("ui/public/tickets.json")
USER_TICKETS = Path("eval/user_tickets.json")
PAID = {"haiku": "anthropic/claude-haiku-5-5", "sonnet": "anthropic/claude-sonnet-5-5"}
# Assumptions for the estimate. Output includes thinking.
CALLS_PER_TICKET, INPUT_TOKENS, OUTPUT_TOKENS = 3, 1500, 600
HEADROOM = 1.5


def estimate(model: str, tickets: int) -> float:
    price_in, price_out = PRICES[model]
    calls = tickets * CALLS_PER_TICKET
    return calls * (INPUT_TOKENS * price_in + OUTPUT_TOKENS * price_out) / 1_000_000


def confirm(model: str, tickets: int, allow_paid: bool) -> float | None:
    """Return the spend limit only if all three conditions are met."""
    if not allow_paid:
        print("Paid evaluation needs --allow-paid: make eval-paid EVAL_ARGS=--allow-paid")
    elif not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set.")
    elif not sys.stdin.isatty():
        print("Confirmation needs an interactive terminal.")
    else:
        cost = estimate(model, tickets)
        price_in, price_out = PRICES[model]
        print(
            f"Model: {model}\nTickets: {tickets}\n"
            f"Estimated cost: ${cost:.2f}, assuming {CALLS_PER_TICKET} calls a ticket, "
            f"{INPUT_TOKENS} input and {OUTPUT_TOKENS} output tokens a call, at ${price_in} and "
            f"${price_out} per million (list prices checked {PRICES_CHECKED}).\n"
            f"The run stops if spend passes ${cost * HEADROOM:.2f}."
        )
        if input('Type "yes" to spend this: ').strip() == "yes":
            return cost * HEADROOM
    print("Nothing was spent.")
    return None


def export() -> None:
    """Combine the latest complete run of each model for the scorecard."""
    runs = [json.loads(p.read_text()) for p in sorted(OUT.glob("*.json"))]
    UI_RESULTS.parent.mkdir(parents=True, exist_ok=True)
    UI_RESULTS.write_text(json.dumps(runs, indent=1) + "\n")
    tickets = [json.loads(p.read_text()) for p in sorted((OUT / "tickets").glob("*.json"))]
    UI_TICKETS.write_text(json.dumps(tickets) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paid", choices=PAID, help="run a paid Claude model")
    parser.add_argument("--allow-paid", action="store_true")
    parser.add_argument("--limit", type=int, help="run only the first N tickets")
    args = parser.parse_args()

    rows = cases()
    if USER_TICKETS.exists():
        rows += user_cases(json.loads(USER_TICKETS.read_text()))
    holdout = [r for r in rows if r["split"] == "holdout"]
    if args.limit:
        rows = rows[: args.limit]

    limit = None
    if args.paid:
        model = PAID[args.paid]
        limit = confirm(model, len(rows), args.allow_paid)
        if limit is None:
            return 1
    else:
        model = os.environ.get("LLM_MODEL") or DEFAULT_MODEL

    def progress(done: int, total: int) -> None:
        if done % 10 == 0 or done == total:
            print(f"{done}/{total}", flush=True)

    try:
        report = evaluate(
            rows, model, allow_paid=bool(args.paid), spend_limit=limit, progress=progress
        )
    except Aborted as error:
        print(f"Stopped: {error}")
        return 1
    report["holdout_sha256"] = hashlib.sha256(
        json.dumps(holdout, sort_keys=True).encode()
    ).hexdigest()

    print(f"\nResults on the {LABEL}, model {model}:")
    for split, summary in report["splits"].items():
        print(f"  {split}: {json.dumps(summary)}")
    print(
        f"  calls {report['model_calls']}, errors {report['model_errors']}, "
        f"cost {report['cost_usd']}, median {report['median_latency_ms']} ms"
    )
    if args.limit:
        print("Partial run: not saved to the scorecard.")
        return 0
    name = f"{model.replace('/', '_').replace(':', '_')}.json"
    tickets = {
        "label": LABEL,
        "model": model,
        "run_at": report["run_at"],
        "tickets": report.pop("explanations"),
    }
    (OUT / "tickets").mkdir(parents=True, exist_ok=True)
    (OUT / "tickets" / name).write_text(json.dumps(tickets) + "\n")
    (OUT / name).write_text(json.dumps(report, indent=1) + "\n")
    export()
    print(f"Saved. Scorecard data: {UI_RESULTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
