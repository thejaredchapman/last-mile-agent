"""Take a queued ticket, run the agent once, and write the result to Zendesk once.

One worker process only.
"""

import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from last_mile.agent import Agent, Outcome
from last_mile.gate import Ticket
from last_mile.llm import LLM
from last_mile.oms_client import OmsClient
from last_mile.queue import Job, Queue
from last_mile.settings import client_secret
from last_mile.tools.actions import ActionLog
from last_mile.trace import TraceStore
from last_mile.zendesk_client import Conflict, ZendeskClient

MAX_ATTEMPTS = 5
PROCESSED, ESCALATED = "ai_processed", "ai_escalated"
log = logging.getLogger("last_mile.worker")


def build_plan(outcome: Outcome, logged: list[dict]) -> dict:
    """Decide what to write. Holds no customer data, so it is safe to store."""
    reason = outcome.reason
    if not reason and len(logged) > len(outcome.returns) + len(outcome.refunds):
        reason = "unreported_action"
    if not reason:
        return {"status": "pending", "tags": [PROCESSED], "comments": [[True, outcome.reply]]}
    note = [f"AI escalation. Reason: {reason}."]
    note += [
        f"Action {a['op']} on {a['order_no']}: {a['status']}"
        f" (number {a['result'] or 'unknown'}). Check the order system."
        for a in logged
    ]
    comments = [[False, "\n".join(note)]]
    if outcome.returns or outcome.refunds:
        comments.insert(0, [True, outcome.reply])
    return {"status": "open", "tags": [PROCESSED, ESCALATED], "comments": comments}


def _same(left: str, right: str) -> bool:
    return " ".join(left.split()) == " ".join(right.split())


class Worker:
    def __init__(
        self,
        queue: Queue,
        zendesk: ZendeskClient,
        agent: Agent,
        actions: ActionLog,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._queue = queue
        self._zendesk = zendesk
        self._agent = agent
        self._actions = actions
        self._clock = clock

    def run_one(self) -> bool:
        job = self._queue.claim(self._clock())
        if job is None:
            return False
        try:
            self._process(job)
        except Exception as error:
            # Only the type is kept: messages can quote ticket text.
            name = type(error).__name__
            if job.attempts >= MAX_ATTEMPTS:
                self._queue.fail(job.ticket_id, name)
                log.error("ticket %s failed for good: %s", job.ticket_id, name)
            else:
                self._queue.retry(job.ticket_id, self._clock() + 5 * 2**job.attempts, name)
                log.warning("ticket %s will retry: %s", job.ticket_id, name)
        else:
            self._queue.done(job.ticket_id)
            log.info("ticket %s done", job.ticket_id)
        return True

    def _process(self, job: Job) -> None:
        plan = job.plan
        if plan is None:
            ticket = self._zendesk.ticket(job.ticket_id)
            if PROCESSED in ticket["tags"] or ticket.get("status") == "closed":
                return
            requester = self._zendesk.user(ticket["requester_id"])
            outcome = self._agent.handle(
                job.ticket_id,
                Ticket(
                    ticket.get("subject") or "",
                    ticket.get("description") or "",
                    requester.get("name") or "",
                    requester.get("email") or "",
                ),
            )
            plan = build_plan(outcome, self._actions.for_ticket(job.ticket_id))
            self._queue.save_plan(job.ticket_id, plan)
        for number, (public, body) in enumerate(plan["comments"]):
            self._post_once(job.ticket_id, plan, public, body, first=number == 0)

    def _post_once(self, ticket_id: str, plan: dict, public: bool, body: str, first: bool) -> None:
        for _ in range(3):
            # Read the ticket before the comments: a change in between then causes a 409.
            ticket = self._zendesk.ticket(ticket_id)
            if any(
                c["public"] == public and _same(c.get("plain_body") or c["body"], body)
                for c in self._zendesk.comments(ticket_id)
            ):
                return
            changes = {
                "comment": {"body": body, "public": public},
                "tags": sorted({*ticket["tags"], *plan["tags"]}),
            }
            if first:
                changes["status"] = plan["status"]
            try:
                self._zendesk.update(ticket_id, ticket["updated_at"], **changes)
                return
            except Conflict:
                continue
        raise Conflict


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    state = Path(os.environ["STATE_DIR"])
    queue = Queue(state / "queue.db")
    actions = ActionLog(state / "actions.db")
    agent = Agent(
        LLM(TraceStore(state / "trace.db")),
        OmsClient(httpx.Client(base_url=os.environ["OMS_URL"], timeout=10)),
        actions,
    )
    zendesk = ZendeskClient(
        httpx.Client(base_url=os.environ["ZENDESK_BASE_URL"], timeout=15),
        os.environ["ZENDESK_CLIENT_ID"],
        client_secret(),
    )
    worker = Worker(queue, zendesk, agent, actions)
    queue.recover()
    log.info("worker ready")
    while True:
        if not worker.run_one():
            time.sleep(1)


if __name__ == "__main__":
    main()
