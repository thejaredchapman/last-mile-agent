import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from test_agent import BOTTLE, EMAIL, TODAY, call, refund_turns, scripted, state, world  # noqa: F401

from last_mile.agent import Agent
from last_mile.api import create_app
from last_mile.llm import LLM
from last_mile.queue import Queue
from last_mile.settings import STUB_SECRET, webhook_secret
from last_mile.signature import SIGNATURE_HEADER, TIMESTAMP_HEADER, sign
from last_mile.worker import MAX_ATTEMPTS, Worker
from last_mile.zendesk_client import ZendeskClient
from zendesk_stub.app import NewTicket, State
from zendesk_stub.app import create_app as create_stub

SECRET = "test-secret"
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
STAMP = "2026-12-01T12:00:00Z"


@pytest.fixture
def queue(tmp_path):
    return Queue(tmp_path / "queue.db")


def post(queue, body=b'{"ticket_id": "1"}', stamp=STAMP, signature=None):
    client = TestClient(create_app(queue, SECRET, now=lambda: NOW))
    headers = {
        TIMESTAMP_HEADER: stamp,
        SIGNATURE_HEADER: signature or sign(SECRET, stamp, body),
    }
    return client.post("/webhooks/zendesk", content=body, headers=headers).status_code


def test_valid_delivery_is_queued_once(queue):
    assert post(queue) == 200 and post(queue) == 200
    assert queue.claim(0).ticket_id == "1" and queue.claim(0) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"signature": "wrong"},
        {"signature": b"n\xf8t-ascii"},
        {"stamp": "2026-12-01T11:00:00Z"},
        {"stamp": "yesterday"},
        {"stamp": ""},
    ],
)
def test_unverified_delivery_is_rejected(queue, kwargs):
    assert post(queue, **kwargs) == 401
    assert queue.claim(0) is None


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"not json", 400),
        (b'{"ticket_id": "1; drop"}', 400),
        (b'{"ticket_id": "1", "body": "x"}', 400),
        (b"x" * 5000, 413),
    ],
)
def test_bad_payload_is_not_queued(queue, body, status):
    assert post(queue, body) == status
    assert queue.claim(0) is None


def test_failed_enqueue_is_not_acknowledged(queue, monkeypatch):
    def fail(ticket_id):
        raise OSError("disk full")

    monkeypatch.setattr(queue, "enqueue", fail)
    assert post(queue) == 503


def test_stand_in_secret_is_refused_for_a_real_account(monkeypatch):
    monkeypatch.setenv("ZENDESK_WEBHOOK_SECRET", STUB_SECRET)
    monkeypatch.setenv("ZENDESK_BASE_URL", "https://d3v-example.zendesk.com")
    with pytest.raises(RuntimeError):
        webhook_secret()


@pytest.fixture
def desk(world, queue):  # noqa: F811
    stub = State()
    zendesk = ZendeskClient(TestClient(create_stub(stub)), "id", "secret")
    clock = [1000.0]

    def worker(*turns):
        llm = LLM(world.trace, completion=scripted(*turns))
        agent = Agent(llm, world.oms, world.log, TODAY)
        return Worker(queue, zendesk, agent, world.log, clock=lambda: clock[0])

    def open_ticket(body):
        number = stub.create(NewTicket(subject="Help", description=body, name="Pat", email=EMAIL))
        queue.enqueue(str(number))
        return number

    return SimpleNamespace(
        stub=stub,
        zendesk=zendesk,
        worker=worker,
        open=open_ticket,
        clock=clock,
        queue=queue,
        world=world,
    )


def replies(desk, number):
    return [c for c in desk.stub.comments[number][1:]]


REFUND = "please refund order QM000001"


def test_resolved_ticket_gets_one_public_reply(desk):
    number = desk.open(REFUND)
    desk.stub.tickets[number]["tags"] = ["vip"]
    assert desk.worker(*refund_turns(1, BOTTLE)).run_one()
    ticket = desk.stub.tickets[number]
    assert [c["public"] for c in replies(desk, number)] == [True]
    assert ticket["status"] == "pending" and ticket["tags"] == ["ai_processed", "vip"]
    assert desk.queue.get(str(number))["status"] == "done"


def test_escalation_is_a_private_note(desk):
    number = desk.open("my SSN is 000-12-3456")
    desk.worker().run_one()
    assert [c["public"] for c in replies(desk, number)] == [False]
    assert "000-12-3456" not in replies(desk, number)[0]["body"]
    assert desk.stub.tickets[number]["tags"] == ["ai_escalated", "ai_processed"]
    assert desk.stub.tickets[number]["status"] == "open"


def test_escalation_after_an_action_also_tells_the_customer(desk):
    number = desk.open("please refund order QM000002")
    desk.worker(*refund_turns(2, "QO-TNT-02")).run_one()
    assert [c["public"] for c in replies(desk, number)] == [True, False]


def test_crash_after_the_zendesk_write_does_not_repeat_anything(desk, monkeypatch):
    number = desk.open(REFUND)
    real = desk.zendesk.update

    def write_then_die(*args, **kwargs):
        real(*args, **kwargs)
        raise KeyboardInterrupt  # not caught, like a killed process

    monkeypatch.setattr(desk.zendesk, "update", write_then_die)
    with pytest.raises(KeyboardInterrupt):
        desk.worker(*refund_turns(1, BOTTLE)).run_one()
    monkeypatch.setattr(desk.zendesk, "update", real)
    desk.queue.recover()
    restarted = desk.worker()  # a model call now would be a bug
    assert restarted.run_one()
    assert len(replies(desk, number)) == 1 and state(desk.world, 1) == (1, 1)
    assert desk.queue.get(str(number))["status"] == "done"


def test_ticket_changed_during_the_write_is_reread(desk, monkeypatch):
    number = desk.open(REFUND)
    real = desk.zendesk.comments

    def change_once(ticket_id):
        rows = real(ticket_id)
        monkeypatch.setattr(desk.zendesk, "comments", real)
        desk.stub.tickets[number]["tags"] = ["added_by_agent"]
        desk.stub.tickets[number]["updated_at"] = desk.stub.stamp()
        return rows

    monkeypatch.setattr(desk.zendesk, "comments", change_once)
    desk.worker(*refund_turns(1, BOTTLE)).run_one()
    assert desk.stub.tickets[number]["tags"] == ["added_by_agent", "ai_processed"]
    assert len(replies(desk, number)) == 1


def test_already_tagged_ticket_is_left_alone(desk):
    number = desk.open(REFUND)
    desk.stub.tickets[number]["tags"] = ["ai_processed"]
    desk.worker().run_one()
    assert replies(desk, number) == [] and state(desk.world, 1) == (0, 0)


def test_failures_back_off_then_stop(desk, monkeypatch):
    number = desk.open(REFUND)

    def fail(ticket_id):
        raise OSError(EMAIL)

    monkeypatch.setattr(desk.zendesk, "ticket", fail)
    worker = desk.worker()
    for _ in range(MAX_ATTEMPTS):
        assert worker.run_one()
        assert not worker.run_one()  # waiting for the delay
        desk.clock[0] += 1000
    job = desk.queue.get(str(number))
    assert job["status"] == "failed" and job["error"] == "OSError"


def test_retry_after_an_action_cannot_hide_it(desk, monkeypatch):
    number = desk.open(REFUND)
    real = desk.queue.save_plan

    def fail(*args):
        raise OSError

    monkeypatch.setattr(desk.queue, "save_plan", fail)
    desk.worker(*refund_turns(1, BOTTLE)).run_one()
    monkeypatch.setattr(desk.queue, "save_plan", real)
    desk.clock[0] += 1000
    desk.worker([call("escalate")]).run_one()
    note = replies(desk, number)[-1]
    assert not note["public"] and "Action refund on QM000001: done" in note["body"]
    assert state(desk.world, 1) == (1, 1) and json.dumps(replies(desk, number)).count(EMAIL) == 0
