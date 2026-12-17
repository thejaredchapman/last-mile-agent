"""In-memory stand-in for Zendesk, including safe_update and signed webhooks."""

import json
import os
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from last_mile.signature import SIGNATURE_HEADER, TIMESTAMP_HEADER, sign


class NewTicket(BaseModel):
    subject: str
    description: str
    name: str
    email: str


class State:
    def __init__(self) -> None:
        self.tickets: dict[int, dict] = {}
        self.users: dict[int, dict] = {}
        self.comments: dict[int, list[dict]] = {}
        self._clock = datetime(2026, 12, 1, tzinfo=UTC)

    def stamp(self) -> str:
        self._clock += timedelta(seconds=1)
        return self._clock.strftime("%Y-%m-%dT%H:%M:%SZ")

    def create(self, new: NewTicket) -> int:
        number = len(self.tickets) + 1
        self.users[number] = {"id": number, "name": new.name, "email": new.email}
        self.tickets[number] = {
            "id": number,
            "subject": new.subject,
            "description": new.description,
            "requester_id": number,
            "status": "new",
            "tags": [],
            "updated_at": self.stamp(),
        }
        self.comments[number] = [{"body": new.description, "public": True}]
        return number


def create_app(state: State, webhook_url: str = "", secret: str = "") -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def authorised(request: Request) -> None:
        if request.headers.get("Authorization") != "Bearer stub-token":
            raise HTTPException(401)

    def found(table: dict, number: int):
        if number not in table:
            raise HTTPException(404)
        return table[number]

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/oauth/tokens", status_code=201)
    def token() -> dict:
        return {"access_token": "stub-token", "token_type": "bearer"}

    @app.get("/api/v2/tickets/{number}")
    def ticket(number: int, request: Request) -> dict:
        authorised(request)
        return {"ticket": found(state.tickets, number)}

    @app.get("/api/v2/tickets/{number}/comments")
    def comments(number: int, request: Request) -> dict:
        authorised(request)
        return {"comments": found(state.comments, number), "next_page": None}

    @app.get("/api/v2/users/{number}")
    def user(number: int, request: Request) -> dict:
        authorised(request)
        return {"user": found(state.users, number)}

    @app.put("/api/v2/tickets/{number}")
    async def update(number: int, request: Request) -> dict:
        authorised(request)
        ticket = found(state.tickets, number)
        changes = (await request.json())["ticket"]
        if changes.get("safe_update") and changes.get("updated_stamp") != ticket["updated_at"]:
            raise HTTPException(409, "UpdateConflict")
        if "comment" in changes:
            state.comments[number].append(changes["comment"])
        ticket.update({k: changes[k] for k in ("status", "tags") if k in changes})
        ticket["updated_at"] = state.stamp()
        return {"ticket": ticket}

    # Test controls, not part of Zendesk.
    @app.post("/stub/tickets")
    def create(new: NewTicket) -> dict:
        number = state.create(new)
        delivered = None
        if webhook_url:
            body = json.dumps({"ticket_id": str(number)}).encode()
            timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            headers = {
                TIMESTAMP_HEADER: timestamp,
                SIGNATURE_HEADER: sign(secret, timestamp, body),
            }
            delivered = httpx.post(webhook_url, content=body, headers=headers).status_code
        return {"id": number, "webhook_status": delivered}

    @app.get("/stub/tickets/{number}")
    def show(number: int) -> dict:
        return {"ticket": found(state.tickets, number), "comments": state.comments[number]}

    return app


def app_from_env() -> FastAPI:
    return create_app(
        State(), os.environ.get("WEBHOOK_URL", ""), os.environ.get("ZENDESK_WEBHOOK_SECRET", "")
    )
