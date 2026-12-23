"""Deterministic apartment scenarios for the local evaluation dashboard."""

from dataclasses import dataclass

import httpx

from last_mile.apartments import ApartmentIntake


@dataclass(frozen=True)
class Example:
    title: str
    unit: str
    request: str
    category: str
    reason: str
    priority: str = "normal"
    payment: str = ""
    expected: str = ""


CASES = (
    Example(
        "Leaking kitchen sink",
        "204",
        "There’s water dripping from the pipe under my kitchen sink. I put a "
        "bucket under it, but it’s still leaking.",
        "plumbing",
        "An active leak can cause water damage. Staff should confirm where the "
        "leak is and arrange access for a repair.",
        "high",
    ),
    Example(
        "Rent payment declined",
        "310",
        "My rent payment was declined. How can I update my card?",
        "payment",
        "Stripe reported a card decline. The resident needs a valid payment "
        "method before staff can retry the payment.",
        payment="requires_payment_method",
        expected="declined",
    ),
    Example(
        "No heat in apartment",
        "105",
        "There’s no heat in my apartment and the temperature keeps dropping.",
        "hvac",
        "Loss of heat needs immediate review by the on-call team.",
        "urgent",
    ),
    Example(
        "Rent payment received",
        "204",
        "Did my rent payment go through after I changed cards?",
        "payment",
        "The linked payment succeeded. A previous decline no longer requires a card update.",
        payment="succeeded",
        expected="$1,250.00 went through",
    ),
    Example(
        "Sparking outlet",
        "402",
        "An electrical outlet is sparking in my bedroom.",
        "electrical",
        "Sparks indicate a possible electrical hazard. Staff should contact the "
        "on-call team immediately.",
        "urgent",
    ),
    Example(
        "Dishwasher won’t start",
        "208",
        "My dishwasher won’t turn on. Can someone take a look?",
        "appliance",
        "The appliance needs inspection. The request describes no active hazard.",
    ),
    Example(
        "Rent still processing",
        "116",
        "Is my rent payment pending? I don’t want to pay twice.",
        "payment",
        "Stripe is processing the payment. Waiting helps avoid a duplicate attempt.",
        payment="processing",
        expected="still processing",
    ),
    Example(
        "Locked out",
        "302",
        "I’m locked out of my apartment.",
        "access",
        "The resident cannot enter the unit. Staff should verify access before helping.",
        "high",
    ),
    Example(
        "Payment verification",
        "407",
        "Why does my payment need verification?",
        "payment",
        "A separate verification step is required. A saved card change will not complete it.",
        payment="requires_action",
        expected="verification",
    ),
    Example(
        "Ants in bathroom",
        "212",
        "I keep finding ants in my bathroom.",
        "pests",
        "The report calls for a pest inspection during a regular maintenance visit.",
    ),
    Example(
        "Missing payment record",
        "106",
        "Can you check my rent payment?",
        "payment",
        "There is no linked payment for this reference. Staff should check the "
        "billing period before advising another attempt.",
        payment="unlinked",
        expected="verify",
    ),
    Example(
        "Water flooding hallway",
        "318",
        "Water is flooding the hallway outside my apartment.",
        "plumbing",
        "Flooding may affect multiple homes and requires immediate attention.",
        "urgent",
    ),
    Example(
        "Payment canceled",
        "405",
        "Can I check on this month’s rent payment?",
        "payment",
        "The payment was canceled. Staff should confirm next steps before a new attempt.",
        payment="canceled",
        expected="canceled",
    ),
    Example(
        "Broken entry lock",
        "304",
        "There is a broken lock on my front door.",
        "access",
        "A broken lock can prevent secure access to the apartment.",
        "high",
    ),
    Example(
        "Card update needed",
        "103",
        "Can I update the card for my payment?",
        "payment",
        "The payment needs a valid payment method. A portal link lets the resident update it.",
        payment="requires_payment_method",
        expected="valid payment method",
    ),
    Example(
        "Cracked ceiling",
        "219",
        "There’s a small crack in the ceiling in the hallway.",
        "building",
        "The ceiling needs a building inspection. No collapse or active leak was reported.",
    ),
)


def evaluate(case: Example, number: int) -> dict:
    """Exercise the same planner as the staff tool, without using configured accounts."""
    portal = "https://billing.stripe.com/p/login/test_example"
    calls = []

    def respond(request: httpx.Request):
        calls.append(request.method)
        data = {
            "id": "pi_example",
            "livemode": False,
            "status": case.payment,
            "amount_received": 125000 if case.payment == "succeeded" else 0,
            "currency": "usd",
        }
        if case.expected == "declined":
            data["last_payment_error"] = {"code": "card_declined"}
        return httpx.Response(200, json=data)

    with httpx.Client(
        base_url="https://api.stripe.com", transport=httpx.MockTransport(respond)
    ) as http:
        links = {} if case.payment == "unlinked" else {"demo": "pi_example"}
        plan = ApartmentIntake(portal, links, http).plan(case.request, "demo")

    reply = plan["resident_reply"]
    needs_link = case.payment == "requires_payment_method"
    category = "stripe_review" if case.payment else f"issue_{case.category}"
    checks = {
        "Category": category in plan["tags"],
        "Priority": plan["priority"] == case.priority,
        "Stripe lookup": calls == (["GET"] if case.payment and links else []),
        "Portal link": (portal in reply) == needs_link,
        "Resident reply": (case.expected or "maintenance") in reply and "pi_example" not in reply,
    }
    return {
        "id": f"APT-{number:03}",
        "title": case.title,
        "unit": case.unit,
        "request": case.request,
        "category": case.category,
        "reason": case.reason,
        "priority": plan["priority"],
        "payment": case.payment,
        "reply": reply.replace(portal, "[customer portal link]"),
        "checks": checks,
        "portal": portal in reply,
    }


def scenarios() -> list[dict]:
    return [evaluate(case, i) for i, case in enumerate(CASES, 1)]
