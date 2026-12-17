"""Webhook handler: verify, validate, enqueue, return. Nothing else (CLAUDE.md rule 7)."""

import hmac
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from last_mile.queue import Queue
from last_mile.settings import webhook_secret
from last_mile.signature import SIGNATURE_HEADER, TIMESTAMP_HEADER, sign

MAX_BODY_BYTES = 4096
MAX_AGE_SECONDS = 300
log = logging.getLogger("last_mile.api")


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket_id: str = Field(pattern=r"^[0-9]{1,18}$")


def _fresh(timestamp: str, now: datetime) -> bool:
    # Assumption: ISO 8601. Zendesk's verification page does not state the format.
    try:
        sent = datetime.fromisoformat(timestamp)
        return abs((now - sent).total_seconds()) <= MAX_AGE_SECONDS
    except (ValueError, TypeError):
        return False


def create_app(
    queue: Queue, secret: str, now: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> FastAPI:
    if not secret:
        raise ValueError("a webhook secret is required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/webhooks/zendesk")
    async def webhook(request: Request) -> Response:
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY_BYTES:
                return Response(status_code=413)
        timestamp = request.headers.get(TIMESTAMP_HEADER, "")
        given = request.headers.get(SIGNATURE_HEADER, "")
        expected = sign(secret, timestamp, bytes(body))
        if not hmac.compare_digest(expected.encode(), given.encode()) or not _fresh(
            timestamp, now()
        ):
            return Response(status_code=401)
        try:
            payload = Payload.model_validate_json(bytes(body))
        except ValidationError:
            return Response(status_code=400)
        try:
            queue.enqueue(payload.ticket_id)
        except Exception as error:
            log.error("enqueue failed: %s", type(error).__name__)
            return Response(status_code=503)
        return Response(status_code=200)

    return app


def app_from_env() -> FastAPI:
    return create_app(Queue(Path(os.environ["STATE_DIR"]) / "queue.db"), webhook_secret())
