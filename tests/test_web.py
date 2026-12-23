import httpx
import pytest
from fastapi.testclient import TestClient

from last_mile.apartments import ApartmentIntake
from last_mile.portal import Portal
from last_mile.web import create_app, open_invoices

PORTAL = "https://billing.stripe.com/p/login/test_example"


@pytest.fixture
def browser(tmp_path):
    store = Portal(tmp_path)
    store.add_user("office", "test-only")

    def stripe(request):
        assert request.method == "GET"
        assert request.url.path == "/v1/payment_intents/pi_demo"
        return httpx.Response(
            200,
            json={
                "id": "pi_demo",
                "livemode": False,
                "status": "requires_payment_method",
                "client_secret": "never_expose",
                "last_payment_error": {"code": "card_declined"},
            },
        )

    with httpx.Client(
        base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)
    ) as http:
        service = ApartmentIntake(PORTAL, {"demo": "pi_demo"}, http)
        with TestClient(
            create_app(service, store=store),
            base_url="http://127.0.0.1:8081",
            headers={"X-Portal": "1"},
        ) as c:
            yield c


def signin(c, name="office", role="staff"):
    return c.post("/api/login", json={"username": name, "password": "test-only", "role": role})


@pytest.fixture
def client(browser):
    assert signin(browser).status_code == 200
    return browser


def test_staff_flow(client):
    assert client.get("/api/references").json() == ["demo"]
    r = client.post(
        "/api/plan", json={"description": "My rent payment failed", "resident_ref": "demo"}
    )
    assert r.headers["cache-control"] == "no-store"
    assert "never_expose" not in r.text
    plan = r.json()
    assert "pi_demo" in plan["staff_note"] and "pi_demo" not in plan["resident_reply"]
    assert PORTAL in plan["resident_reply"] and "declined" in plan["resident_reply"]


@pytest.mark.parametrize(
    ("description", "tag", "priority"),
    [
        ("Sink leaking", "issue_plumbing", "high"),
        ("No heat and payment problem", "urgent_review", "urgent"),
        ("Refund my rent", "refund_review", "normal"),
        ("Did I pay rent?", "billing_review", "normal"),
    ],
)
def test_no_handoff(client, description, tag, priority):
    r = client.post("/api/plan", json={"description": description})
    assert r.json()["priority"] == priority and tag in r.json()["tags"]
    assert "https://" not in r.text


def test_local_only(client):
    assert client.get("/api/references", headers={"host": "example.com"}).status_code == 400
    r = client.post(
        "/api/plan", headers={"origin": "https://example.com"}, json={"description": "rent"}
    )
    assert r.status_code == 403
    for payload in [{"description": " "}, {"description": "rent", "payment_id": "pi_bad"}]:
        assert client.post("/api/plan", json=payload).status_code == 422


def test_examples_are_offline_and_match_rules(client):
    response = client.get("/api/examples")
    assert response.status_code == 200
    assert "https://" not in response.text
    tickets = response.json()
    assert len({t["id"] for t in tickets}) == len(tickets) == 16
    assert all(all(t["checks"].values()) for t in tickets)
    assert {t["priority"] for t in tickets} == {"urgent", "high", "normal"}
    assert {t["payment"] for t in tickets if t["portal"]} == {"requires_payment_method"}
    assert any(t["payment"] == "succeeded" for t in tickets)


def test_roles_and_ownership(browser):
    c = browser
    store = c.app.state.store
    store.add_user("alex", "test-only", "204", [("demo", "January", "pi_demo")])
    store.add_user("sam", "test-only", "101")
    for url in ["references", "examples", "maintenance", "rent"]:
        assert c.get("/api/" + url).status_code == 401
    assert c.post("/api/plan", json={"description": "rent"}).status_code == 401
    assert signin(c, "alex", "staff").status_code == 401
    assert signin(c, "alex", "resident").status_code == 200
    for url in ["references", "examples"]:
        assert c.get("/api/" + url).status_code == 403
    assert c.post("/api/plan", json={"description": "rent"}).status_code == 403
    payment = c.get("/api/rent")
    assert payment.json()[0]["portal"] == PORTAL
    assert "pi_demo" not in payment.text and "never_expose" not in payment.text
    assert (
        c.post("/api/maintenance", json={"description": "test", "unit": "101"}).status_code == 422
    )
    assert c.post("/api/maintenance", json={"description": "No heat"}).status_code == 201
    assert c.patch("/api/maintenance/1", json={"status": "Completed"}).status_code == 403
    assert c.get("/api/maintenance").json()[0]["priority"] == "urgent"
    assert signin(c, "sam", "resident").status_code == 200
    assert c.get("/api/rent?username=alex").json() == []
    assert c.get("/api/maintenance").json() == []
    assert signin(c).status_code == 200
    assert c.get("/api/rent").status_code == 403
    assert c.get("/api/maintenance").json()[0]["unit"] == "204"
    assert c.patch("/api/maintenance/1", json={"status": "In progress"}).status_code == 200
    assert signin(c, "alex", "resident").status_code == 200
    assert c.get("/api/maintenance").json()[0]["status"] == "In progress"
    old = c.cookies["last_mile_session"]
    assert c.post("/api/logout").status_code == 200
    assert store.user(old) is None
    assert c.get("/api/maintenance").status_code == 401


def test_checkout_verification():
    def stripe(req):
        assert req.method == "GET"
        return httpx.Response(
            200,
            json={
                "id": "in_123",
                "customer": "cus_demo",
                "status": "open",
                "livemode": False,
                "amount_remaining": 125000,
                "hosted_invoice_url": "https://invoice.stripe.com/i/acct_123/test_abc?s=em",
            },
        )

    with httpx.Client(
        base_url="https://api.stripe.com", transport=httpx.MockTransport(stripe)
    ) as http:
        service = ApartmentIntake(http=http)
        config = {"Feb": "in_123"}
        assert len(open_invoices(service, config, {"cus_demo"}, set())) == 1
        assert not open_invoices(service, config, {"cus_other"}, set())
        assert not open_invoices(service, config, {"cus_demo"}, {"Feb"})


def test_private_profile(browser):
    store = browser.app.state.store
    store.add_user("alice", "test-only", "204")
    store.add_user("ben", "test-only", "205")
    url = "/api/profile"
    empty = {"name": "", "email": "", "phone": ""}
    details = {"name": "Alice", "email": "a@example.org", "phone": "+1 (313) 555-0100"}
    for status in (401, 403):
        assert browser.get(url).status_code == status
        assert browser.put(url, json=details).status_code == status
        if status == 401:
            signin(browser)
    signin(browser, "alice", "resident")
    assert browser.get(url).json() == empty
    assert browser.put(url, json={**details, "name": " Alice "}).json() == details
    for invalid in (
        {"owner": "ben"},
        {"username": "ben"},
        {"unit": "205"},
        {"role": "staff"},
        {"email": "a@"},
        {"phone": "abc"},
        {"name": "x" * 101},
    ):
        assert browser.put(url, json=details | invalid).status_code == 422
    assert Portal(store.path.parent).profile("alice") == details
    signin(browser, "ben", "resident")
    assert browser.get(url).json() == empty
    assert browser.put(url, json={**empty, "name": "Ben"}).status_code == 200
    signin(browser, "alice", "resident")
    assert browser.get(url).json() == details
    assert browser.put(url, json=empty).json() == empty
    assert browser.get(url).json() == empty


def test_resident_password_change(browser):
    store = browser.app.state.store
    store.add_user("alice", "test-only", "204")
    store.add_user("ben", "test-only", "205")
    url = "/api/profile/password"
    data = {"current_password": "test-only", "new_password": "new test passphrase 123"}
    assert browser.post(url, json=data).status_code == 401
    signin(browser)
    assert browser.post(url, json=data).status_code == 403
    ben = store.login("ben", "test-only", "resident", "")
    other = store.login("alice", "test-only", "resident", "")
    signin(browser, "alice", "resident")
    old = browser.cookies["last_mile_session"]
    for change in [
        {"username": "ben"},
        {"new_password": "short"},
        {"new_password": " " * 15},
        {"new_password": "a" * 257},
    ]:
        result = browser.post(url, json=data | change)
        assert result.status_code == 422
        assert (
            "test-only" not in result.text and change.get("new_password", "ben") not in result.text
        )
    assert browser.post(url, json=data | {"current_password": "wrong"}).status_code == 400
    assert store.user(other) and store.user(old)
    response = browser.post(url, json=data)
    assert response.json() == {"changed": True}
    assert browser.get("/api/session").json()["username"] == "alice"
    assert not store.user(old) and not store.user(other)
    assert store.user(ben)["username"] == "ben"
    reuse = data | {"current_password": data["new_password"]}
    assert browser.post(url, json=reuse).status_code == 422
    browser.post("/api/logout")
    assert signin(browser, "alice", "resident").status_code == 401
    assert (
        browser.post(
            "/api/login",
            json={"username": "alice", "password": data["new_password"], "role": "resident"},
        ).status_code
        == 200
    )
