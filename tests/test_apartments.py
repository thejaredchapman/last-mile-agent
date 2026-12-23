import json

import httpx
import pytest

from last_mile.apartments import ApartmentIntake, main

PORTAL = "https://billing.stripe.com/p/login/test_123"


@pytest.mark.parametrize(
    ("text", "tag", "priority"),
    [
        ("Sink is leaking", "issue_plumbing", "high"),
        ("No heat", "issue_hvac", "urgent"),
        ("Smoke coming from the outlet", "issue_electrical", "urgent"),
        ("The fridge stopped working", "issue_appliance", "normal"),
        ("I am locked out", "issue_access", "high"),
        ("There are bed bugs", "issue_pests", "normal"),
        ("Noise from upstairs", "issue_community", "normal"),
        ("Mold in the bathroom", "issue_building", "normal"),
        ("Question about my lease", "property_review", "normal"),
    ],
)
def test_categories(text, tag, priority):
    plan = ApartmentIntake().plan(text)
    assert tag in plan["tags"]
    assert plan["priority"] == priority


def test_payment_handoff():
    calls = []

    def stripe(req):
        calls.append((req.method, req.url.path))
        return httpx.Response(
            200,
            json={
                "id": "pi_123",
                "livemode": False,
                "status": "requires_payment_method",
                "client_secret": "secret123",
            },
        )

    intake = ApartmentIntake(
        PORTAL,
        {"1": "pi_123"},
        httpx.Client(base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)),
    )
    plan = intake.plan("Rent payment failed pi_injected and a leak", "1")
    assert calls == [("GET", "/v1/payment_intents/pi_123")]
    assert {"issue_plumbing", "stripe_review"} <= set(plan["tags"])
    assert "requires_payment_method" in plan["staff_note"] and "pi_123" in plan["staff_note"]
    assert PORTAL in plan["resident_reply"] and "pi_123" not in plan["resident_reply"]
    assert "requires_payment_method" not in plan["resident_reply"]
    assert "secret123" not in json.dumps(plan)


@pytest.mark.parametrize(
    "text", ["Refund my rent", "Rent credit for no heat", "I want my money back"]
)
def test_no_refund_or_stripe_call(text):
    plan = ApartmentIntake(PORTAL, {"1": "pi_123"}, object()).plan(text, "1")
    assert "refund_review" in plan["tags"]
    assert PORTAL not in json.dumps(plan)
    assert "No refund has been issued" in plan["resident_reply"]


@pytest.mark.parametrize(
    "result",
    [
        None,
        {"id": "pi_other", "status": "succeeded", "livemode": False},
        {"id": "pi_123", "status": "succeeded", "livemode": True},
    ],
)
def test_lookup_failure(result):
    def stripe(req):
        if result is None:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(200, json=result)

    intake = ApartmentIntake(
        PORTAL,
        {"1": "pi_123"},
        httpx.Client(base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)),
    )
    plan = intake.plan("My card was declined", "1")
    assert PORTAL not in plan["resident_reply"] and "verify" in plan["resident_reply"]
    assert "stripe_portal" not in plan["tags"]
    assert "unavailable" in plan["staff_note"]
    assert "succeeded" not in json.dumps(plan)
    assert "No linked" in intake.lookup_payment("2").staff_note


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("STRIPE_READ_KEY", "sk_live_no"),
        ("STRIPE_READ_KEY", "sk_test_no"),
        ("STRIPE_PORTAL_URL", "https://billing.stripe.com.example.org/p/login/test_bad"),
        ("STRIPE_PAYMENT_MAP", '{"1":"pi_bad/other"}'),
    ],
)
def test_bad_config(monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        ApartmentIntake.from_env()


def test_urgent_issue_skips_payment_lookup_and_portal():
    plan = ApartmentIntake(PORTAL, {"1": "pi_123"}, object()).plan(
        "Gas leak and rent payment failed", "1"
    )
    assert {"urgent_review", "billing_review"} <= set(plan["tags"])
    assert plan["priority"] == "urgent"
    assert PORTAL not in json.dumps(plan)


def test_stripe_command(monkeypatch, capsys):
    monkeypatch.setenv("STRIPE_PORTAL_URL", PORTAL)
    monkeypatch.setenv("STRIPE_PAYMENT_MAP", "{}")
    monkeypatch.setenv("STRIPE_READ_KEY", "")
    monkeypatch.setattr("builtins.input", lambda _: "Rent payment failed")
    main()
    resident, staff = capsys.readouterr().out.split("Staff only")
    assert PORTAL not in resident and "No linked" in staff
    assert "verify" in resident


def test_local_mapping(monkeypatch):
    monkeypatch.setenv("STRIPE_PAYMENT_MAP", '{"demo-1":"pi_abc"}')
    monkeypatch.setenv("STRIPE_READ_KEY", "rk_test_dummy")
    intake = ApartmentIntake.from_env()
    with intake.http:
        assert intake.payments == {"demo-1": "pi_abc"}


@pytest.mark.parametrize(
    ("status", "message"),
    [
        ("succeeded", "$1,250.00 went through"),
        ("processing", "still processing"),
        ("requires_capture", "authorized"),
        ("requires_confirmation", "awaiting confirmation"),
        ("requires_action", "verification step"),
        ("canceled", "was canceled"),
        ("unknown", "verify this payment"),
    ],
)
def test_status_without_portal(status, message):
    def stripe(request):
        return httpx.Response(
            200,
            json={
                "id": "pi_demo",
                "livemode": False,
                "status": status,
                "amount_received": 125000,
                "currency": "usd",
                "last_payment_error": {"code": "card_declined"},
            },
        )

    with httpx.Client(
        base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)
    ) as client:
        plan = ApartmentIntake(PORTAL, {"demo": "pi_demo"}, client).plan(
            "My rent payment was declined. Did it go through?", "demo"
        )
    reply = plan["resident_reply"]
    assert message in reply
    assert "stripe_portal" not in plan["tags"]
    assert all(word not in reply for word in ("Stripe", "https://", "pi_demo", "declined"))
    if status == "succeeded":
        assert "contact property staff" not in reply


@pytest.mark.parametrize("portal", [PORTAL, ""])
def test_decline_and_recovery(portal):
    statuses = iter(["requires_payment_method", "succeeded"])

    def stripe(request):
        assert request.method == "GET"
        return httpx.Response(
            200,
            json={
                "id": "pi_demo",
                "livemode": False,
                "status": next(statuses),
                "last_payment_error": {"code": "card_declined", "message": "private detail"},
            },
        )

    with httpx.Client(
        base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)
    ) as client:
        intake = ApartmentIntake(portal, {"demo": "pi_demo"}, client)
        failed = intake.plan("Did my rent payment go through?", "demo")
        recovered = intake.plan("My card was declined", "demo")
    assert "card was declined" in failed["resident_reply"]
    assert "private detail" not in json.dumps(failed)
    assert (PORTAL in failed["resident_reply"]) == bool(portal)
    assert ("stripe_portal" in failed["tags"]) == bool(portal)
    assert recovered["resident_reply"] == "Your payment went through."
