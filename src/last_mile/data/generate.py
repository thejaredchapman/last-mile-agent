"""Generate deterministic synthetic data for the mock order system.

All people, addresses and orders are invented. Dates are relative to REFERENCE_DATE,
not to today, so a given seed always produces the same bytes.
"""

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

DEFAULT_SEED = 20261216
REFERENCE_DATE = date(2026, 12, 1)
DEFAULT_OUT = Path("data/generated/oms_seed.json")

FIRST_NAMES = "Ada Bram Cleo Dario Elin Farah Gus Hana Ivo Juno Kai Lena Milo Nia Oren Pia".split()
LAST_NAMES = "Ashdown Birch Calloway Dunmore Ellery Fenwick Garnet Holloway Ives Kestrel".split()
STREETS = ["Alder Way", "Basalt Road", "Cinder Lane", "Driftwood Court", "Ember Street"]
CITIES = [("Fernbrook", "CA"), ("Port Larkin", "OR"), ("Mossgate", "WA"), ("Red Hollow", "CO")]
AREA_CODES = ["212", "303", "415", "503"]
PRODUCTS = [
    ("QO-TNT-02", "Ridgeline 2P Tent", 18900),
    ("QO-BAG-15", "Frostfall Sleeping Bag", 12900),
    ("QO-PAK-40", "Switchback 40L Pack", 14900),
    ("QO-JKT-SH", "Squall Shell Jacket", 9900),
    ("QO-BTL-1L", "Trailhead Bottle 1L", 2400),
    ("QO-LMP-HD", "Beacon Headlamp", 3900),
    ("QO-CLR-SL", "Final Season Cooler", 5900),
]
FINAL_SALE_SKUS = {"QO-CLR-SL"}


def _ymd(day: date) -> str:
    return day.strftime("%Y%m%d")


def _card_number(rng: random.Random) -> str:
    """Return a 16-digit Luhn-valid test fixture."""
    digits = [4] + [rng.randrange(10) for _ in range(14)]
    total = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 0:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return "".join(map(str, digits)) + str((10 - total % 10) % 10)


def _customer(rng: random.Random, number: int) -> dict:
    first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
    city, state = rng.choice(CITIES)
    domain = rng.choice(["example.com", "example.org"])
    return {
        "id": f"C{number:05d}",
        "name": f"{first} {last}",
        "email": f"{first}.{last}{number}@{domain}".lower(),
        "phone": f"({rng.choice(AREA_CODES)}) 555-01{rng.randrange(100):02d}",
        # ZIP codes starting 000 are unassigned.
        "address": f"{rng.randrange(10, 999)} {rng.choice(STREETS)}, {city}, {state} "
        f"000{rng.randrange(100):02d}",
        "card": _card_number(rng),
    }


def _order(rng: random.Random, number: int, customers: list[dict]) -> dict:
    status = rng.choices(["P", "S", "D", "X"], weights=[10, 15, 70, 5])[0]
    age = {"P": rng.randrange(0, 3), "S": rng.randrange(2, 9)}.get(status, rng.randrange(8, 120))
    ordered = REFERENCE_DATE - timedelta(days=age)
    shipped = ordered + timedelta(days=1) if status in ("S", "D") else None
    delivered = shipped + timedelta(days=rng.randrange(2, 6)) if status == "D" else None
    items = [
        {
            "sku": sku,
            "description": name,
            "unit_cents": cents,
            "qty": rng.choices([1, 2], weights=[85, 15])[0],
            "final_sale": sku in FINAL_SALE_SKUS,
        }
        for sku, name, cents in rng.sample(PRODUCTS, rng.randrange(1, 4))
    ]
    return {
        "order_no": f"QM{number:06d}",
        "customer_id": rng.choice(customers)["id"],
        "status": status,
        "ordered": _ymd(ordered),
        "shipped": _ymd(shipped) if shipped else "",
        "delivered": _ymd(delivered) if delivered else "",
        "carrier": "QMX" if shipped else "",
        "tracking": f"QMX{rng.randrange(10**9):09d}" if shipped else "",
        "items": items,
    }


def generate(seed: int = DEFAULT_SEED) -> dict:
    rng = random.Random(seed)
    customers = [_customer(rng, n) for n in range(1, 51)]
    orders = [_order(rng, n, customers) for n in range(1, 121)]
    delivered = [o for o in orders if o["status"] == "D"]
    picked = rng.sample(delivered, 12)
    returns = [
        {"order_no": o["order_no"], "sku": o["items"][0]["sku"], "qty": 1, "client_ref": ""}
        for o in picked[:6]
    ]
    refunds = [
        {"order_no": o["order_no"], "amount_cents": o["items"][0]["unit_cents"], "client_ref": ""}
        for o in picked[6:]
    ]
    return {
        "seed": seed,
        "reference_date": _ymd(REFERENCE_DATE),
        "customers": customers,
        "orders": orders,
        "returns": returns,
        "refunds": refunds,
    }


def write(path: Path, seed: int = DEFAULT_SEED) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(generate(seed), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    write(args.out, args.seed)
    print(f"Wrote {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
