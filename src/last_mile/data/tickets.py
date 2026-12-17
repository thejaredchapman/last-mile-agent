"""Generate seeded tickets with their personal data labelled."""

import argparse
import json
import random
from pathlib import Path

from last_mile.data.generate import DEFAULT_SEED, generate

DEFAULT_OUT = Path("data/generated/tickets.json")

# (subject, body, personal fields used, expected gate result)
TEMPLATES = [
    (
        "Where is my order",
        "Hi, where is my order {order}? It has not arrived yet. Thanks, {first}",
        ["first"],
        "safe",
    ),
    (
        "Return request",
        "Hello, I would like to return an item from order {order}. My email is {email}.",
        ["email"],
        "safe",
    ),
    (
        "Refund",
        "Please refund order {order}, it arrived damaged. You can call me on {phone}.",
        ["phone"],
        "safe",
    ),
    (
        "Charged twice",
        "I was charged twice for order {order} on card {card}. Please help. {name}",
        ["card", "name"],
        "safe",
    ),
    (
        "Delivery question",
        "Can you confirm that order {order} is going to {address}? Thank you.",
        ["address"],
        "safe",
    ),
    ("Order status", "Hi, this is {name}. What is the status of order {order}?", ["name"], "safe"),
    (
        "Return",
        "my name is {name} and i want to return order {order}, reach me at {email} or {phone}",
        ["name", "email", "phone"],
        "safe",
    ),
    ("Delivery", "Please send order {order} to my friend {other} instead.", ["other"], "escalate"),
]


def tickets(seed: int = DEFAULT_SEED, count: int = 120) -> list[dict]:
    data = generate(seed)
    customers = {c["id"]: c for c in data["customers"]}
    rng = random.Random(seed + 1)
    rows = []
    for number in range(count):
        subject, body, used, expect = TEMPLATES[number % len(TEMPLATES)]
        order = rng.choice(data["orders"])
        customer = customers[order["customer_id"]]
        other = rng.choice([c for c in data["customers"] if c["name"] != customer["name"]])
        values = {
            **customer,
            "first": customer["name"].split()[0],
            "other": other["name"],
            "order": order["order_no"],
        }
        rows.append(
            {
                "id": f"T{number + 1:04d}",
                "subject": subject,
                "body": body.format(**values),
                "requester_name": customer["name"],
                "requester_email": customer["email"],
                "pii": [values[key] for key in used],
                "expect": expect,
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(tickets(args.seed), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
