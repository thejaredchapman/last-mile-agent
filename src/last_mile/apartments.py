"""Rule-based apartment intake. No model or money movement."""

import json
import os
import re
from dataclasses import dataclass, field

import httpx

CATEGORIES = {
    "plumbing": r"leak\w*|drip\w*|pipes?|clog\w*|drain\w*|toilets?|sink|faucet|shower|sewage|water",
    "hvac": r"heat\w*|a/c|ac|air condition\w*|hvac|furnace|thermostat|cooling",
    "electrical": r"electric\w*|outlets?|breaker|wiring|power|lights?|sparks?|sparking",
    "appliance": r"fridge|refrigerator|freezer|stove|oven|dishwasher|washer|dryer|appliance\w*",
    "access": r"locks?|locked out|door\w*|keys?|fob|gate|windows?|elevator",
    "pests": r"pests?|roaches|cockroach\w*|bed ?bugs?|mice|mouse|rats?|ants?",
    "building": r"mold|mould|ceiling|roof|floors?|walls?|trash|garbage|maintenance|repair\w*",
    "community": r"noise|noisy|loud|neighbors?|parking|mailbox|package\w*",
}
URGENT = (
    r"fire|smoke|burning|gas|carbon monoxide|co alarm|sparks?|sparking|exposed wires?|"
    r"flood\w*|burst\w*|sewage|overflow\w*|gushing|pouring|emergency|danger\w*|"
    r"break.in|intruder|trapped|collapse\w*|no heat|no (?:running )?water|no power|"
    r"power outage|(?:heater|heat|furnace) (?:is |has )?(?:not working|out|broken|stopped)"
)
BILLING = (
    r"payments?|pay|paying|paid|rent|billing|bills?|charged?|charges|card|declined?|stripe|"
    r"autopay|invoice\w*|balance|fees?|deposit|ach|debit|transaction\w*"
)
REFUND = r"refund\w*|money back|reimburse\w*|chargeback\w*|rent credit|reverse (?:the )?charge"
PAYMENT_REPLIES = {
    "succeeded": "Your payment went through.",
    "processing": "Your payment is still processing. Please wait before trying again.",
    "requires_confirmation": "Your payment is awaiting confirmation from property staff.",
    "requires_capture": "Your payment was authorized. Property staff still need to collect it.",
    "requires_action": (
        "Your payment needs an additional verification step. "
        "Please contact property staff for help completing it."
    ),
    "canceled": "This payment was canceled. Please contact property staff about next steps.",
    "requires_payment_method": "This payment needs a valid payment method.",
}
UNVERIFIED = "We couldn’t verify this payment. Please contact property staff before trying again."


@dataclass(frozen=True)
class PaymentResult:
    staff_note: str
    resident_reply: str = UNVERIFIED
    needs_method: bool = False
    customer: str | None = field(default=None, repr=False)


def matches(pattern: str, text: str) -> bool:
    return bool(re.search(rf"\b(?:{pattern})\b", text))


@dataclass
class ApartmentIntake:
    portal: str = ""
    payments: dict[str, str] = field(default_factory=dict, repr=False)
    http: httpx.Client | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls):
        portal = os.getenv("STRIPE_PORTAL_URL", "")
        if portal and not re.fullmatch(
            r"https://billing\.stripe\.com/p/login/test_[A-Za-z0-9]+", portal
        ):
            raise ValueError("Expected a Stripe test portal login URL")
        key = os.getenv("STRIPE_READ_KEY", "")
        if key and not re.fullmatch(r"rk_test_[A-Za-z0-9_]+", key):
            raise ValueError("Expected a restricted Stripe sandbox key")
        try:
            links = json.loads(os.getenv("STRIPE_PAYMENT_MAP") or "{}")
        except ValueError:
            raise ValueError("Invalid STRIPE_PAYMENT_MAP JSON") from None
        if (
            not isinstance(links, dict)
            or any(
                not re.fullmatch("[A-Za-z0-9_-]{1,64}", user)
                or not isinstance(pi, str)
                or not re.fullmatch("pi_[A-Za-z0-9]+", pi)
                for user, pi in links.items()
            )
            or len(set(links.values())) != len(links)
        ):
            raise ValueError("Expected unique PaymentIntent IDs keyed by local resident reference")
        if links and not key:
            raise ValueError("STRIPE_READ_KEY required for payment lookup")
        http = (
            httpx.Client(base_url="https://api.stripe.com", auth=(key, ""), timeout=5)
            if key
            else None
        )
        return cls(portal, links, http)

    def lookup_payment(self, resident_ref: str) -> PaymentResult:
        pi = self.payments.get(resident_ref)
        if not pi or not self.http:
            return PaymentResult(
                "No linked sandbox payment. Verify the account manually in Stripe."
            )
        try:
            response = self.http.get(f"/v1/payment_intents/{pi}")
            response.raise_for_status()
            payment = response.json()
            if (
                isinstance(payment, dict)
                and payment.get("id") == pi
                and payment.get("livemode") is False
                and isinstance(payment.get("status"), str)
                and payment["status"] in PAYMENT_REPLIES
            ):
                status = payment["status"]
                reply = PAYMENT_REPLIES[status]
                cents = payment.get("amount_received")
                if (
                    status == "succeeded"
                    and payment.get("currency") == "usd"
                    and type(cents) is int
                    and cents > 0
                ):
                    reply = f"Your payment of ${cents // 100:,}.{cents % 100:02d} went through."
                needs_method = status == "requires_payment_method"
                error = payment.get("last_payment_error")
                if (
                    needs_method
                    and isinstance(error, dict)
                    and error.get("code") == "card_declined"
                ):
                    reply = "Your card was declined. This payment did not go through."
                return PaymentResult(
                    f"Linked sandbox payment status: {status}. "
                    f"Verify the billing period in https://dashboard.stripe.com/test/payments/{pi}",
                    reply,
                    needs_method,
                    payment.get("customer"),
                )
        except (httpx.HTTPError, ValueError):
            pass
        return PaymentResult("Stripe lookup unavailable. Verify the payment manually.")

    def plan(self, description: str, resident_ref: str = "") -> dict:
        text = " ".join(description.casefold().split())
        categories = [name for name, pattern in CATEGORIES.items() if matches(pattern, text)]
        urgent = matches(URGENT, text)
        refund = matches(REFUND, text)
        billing = refund or matches(BILLING, text)
        tags = []
        notes = []
        reply = []
        priority = "normal"
        if categories or urgent:
            tags += ["maintenance", *[f"issue_{name}" for name in categories]]
            reply.append("Please contact property staff about the maintenance issue.")
            notes.append("Maintenance review. Confirm location and access permission before entry.")
            if matches(r"leak\w*|locked out|no hot water|outage|broken lock", text):
                priority = "high"
        if urgent:
            priority = "urgent"
            tags.append("urgent_review")
            notes.append("Contact the on-call team immediately. Dispatch is not automated.")
            reply.append(
                "If there is immediate danger, contact local emergency services now. "
                "Do not wait for a ticket response."
            )
        if billing:
            tags.append("billing_review")
            if refund:
                tags.append("refund_review")
                notes.append("Billing team review required. No financial action taken.")
                reply.append("Staff must review refund requests. No refund has been issued.")
            elif urgent:
                notes.append("Review billing after addressing the urgent issue.")
            else:
                tags.append("stripe_review")
                payment = self.lookup_payment(resident_ref)
                notes.append(payment.staff_note)
                reply.append(payment.resident_reply)
                if payment.needs_method:
                    if self.portal:
                        reply.append(f"Update your payment method in Stripe: {self.portal}")
                        reply.append("Then contact property staff to retry this payment.")
                        tags.append("stripe_portal")
                    else:
                        reply.append("Please contact property staff to update your payment method.")
                        notes.append("Set STRIPE_PORTAL_URL to include the Stripe login link.")
        if not notes:
            reply.append("Please contact property staff for assistance.")
            tags.append("property_review")
            notes.append("Property manager to review and route this request.")
        return {
            "priority": priority,
            "tags": tags,
            "staff_note": " ".join(notes),
            "resident_reply": " ".join(reply),
        }


def main() -> None:
    try:
        intake = ApartmentIntake.from_env()
    except ValueError as error:
        raise SystemExit(str(error)) from None
    try:
        print("Stripe sandbox • Local staff tool • Use fictional details only.")
        description = input("Describe the issue without card or bank details: ").strip()
        if not description:
            raise SystemExit("An issue description is required.")
        ref = input("Local resident reference (optional): ").strip() if intake.payments else ""
        plan = intake.plan(description, ref)
        print("\nResident guidance")
        print(plan["resident_reply"])
        print("\nStaff only")
        print(plan["priority"].upper(), ", ".join(plan["tags"]))
        print(plan["staff_note"])
    finally:
        if intake.http:
            intake.http.close()


if __name__ == "__main__":
    main()
