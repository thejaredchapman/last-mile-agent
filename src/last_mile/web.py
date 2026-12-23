"""Local apartment portal. Backend authorization applies independently of navigation."""

import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from last_mile.apartments import UNVERIFIED, ApartmentIntake
from last_mile.portal import LIFETIME, STATE, Portal
from last_mile.scenarios import scenarios

COOKIE = "last_mile_session"


class Maintenance(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=2000)


class Issue(Maintenance):
    resident_ref: str = Field(default="", pattern=r"^[A-Za-z0-9_-]{0,64}$")


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    role: Literal["staff", "resident"]


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=15, max_length=256)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(max_length=100, pattern=r"^[^\x00-\x1f\x7f]*$")
    email: str = Field(max_length=254, pattern=r"^(?:[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+)?$")
    phone: str = Field(max_length=32, pattern=r"^(?:\+?(?:[ ().-]*[0-9]){7,15}[ ().-]*)?$")


class Update(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["Submitted", "In progress", "Completed"]


def token(request: Request):
    return request.cookies.get(COOKIE, "")


def signed_in(request: Request):
    user = request.app.state.store.user(token(request))
    if not user:
        raise HTTPException(401, "Sign in required")
    return user


User = Annotated[dict, Depends(signed_in)]


def staff(user: User):
    if user["role"] != "staff":
        raise HTTPException(403, "Staff access required")
    return user


def resident(user: User):
    if user["role"] != "resident":
        raise HTTPException(403, "Resident access required")
    return user


Resident = Annotated[dict, Depends(resident)]


def open_invoices(service, invoices, customers, periods):
    """Only link a distinct period on the same verified Stripe sandbox customer."""
    if not service.http or len(customers) != 1 or not isinstance(invoices, dict):
        return []
    rows = []
    for label, invoice_id in invoices.items():
        if (
            label in periods
            or not isinstance(invoice_id, str)
            or not re.fullmatch("in_[A-Za-z0-9]+", invoice_id)
        ):
            continue
        try:
            response = service.http.get(f"/v1/invoices/{invoice_id}")
            response.raise_for_status()
            invoice = response.json()
            if not isinstance(invoice, dict):
                continue
            link = invoice.get("hosted_invoice_url")
            if (
                invoice.get("id") == invoice_id
                and invoice.get("livemode") is False
                and invoice.get("customer") == next(iter(customers))
                and invoice.get("status") == "open"
                and isinstance(invoice.get("amount_remaining"), int)
                and invoice["amount_remaining"] > 0
                and isinstance(link, str)
                and re.fullmatch(
                    r"https://invoice\.stripe\.com/i/acct_[a-zA-Z0-9]+/test_[A-Za-z0-9_=-]+(?:\?[^\s]*)?",
                    link,
                )
            ):
                rows.append(
                    {
                        "period": label,
                        "checkout": link,
                        "message": "Review this open sandbox invoice before paying.",
                    }
                )
        except (ValueError, httpx.HTTPError):
            continue
    return rows


def create_app(
    intake: ApartmentIntake | None = None, static: Path | None = None, store: Portal | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        service = intake or ApartmentIntake.from_env()
        app.state.service = service
        app.state.store = store or Portal(STATE)
        try:
            yield
        finally:
            if intake is None and service.http:
                service.http.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def local_api(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin and origin != f"http://{request.headers.get('host')}":
                return JSONResponse({"error": "Invalid origin"}, status_code=403)
            if request.method not in ("GET", "HEAD") and request.headers.get("x-portal") != "1":
                return JSONResponse({"error": "Invalid request"}, status_code=403)
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_body(request: Request, exc: RequestValidationError):
        # FastAPI's default validation errors include the rejected input.
        if request.url.path in ("/api/login", "/api/profile/password"):
            return JSONResponse({"detail": "Invalid request data"}, status_code=422)
        return await request_validation_exception_handler(request, exc)

    def set_session(response: Response, value: str):
        response.set_cookie(COOKIE, value, max_age=LIFETIME, httponly=True, samesite="strict")

    @app.post("/api/login")
    def login(body: Credentials, request: Request, response: Response):
        store = app.state.store
        value = store.login(body.username.strip(), body.password, body.role, token(request))
        if not value:
            raise HTTPException(401, "Check your role and credentials or wait a minute.")
        set_session(response, value)
        return store.user(value)

    @app.post("/api/profile/password")
    def change_password(body: PasswordChange, user: Resident, request: Request, response: Response):
        if not body.new_password.strip() or body.new_password == body.current_password:
            raise HTTPException(422, "Choose a different password")
        value = app.state.store.login(
            user["username"],
            body.current_password,
            "resident",
            token(request),
            new_password=body.new_password,
        )
        if not value:
            raise HTTPException(400, "Check your current password or wait a minute.")
        set_session(response, value)
        return {"changed": True}

    @app.get("/api/session")
    def session(request: Request):
        return app.state.store.user(token(request))

    @app.get("/api/profile")
    def profile(user: Resident):
        return app.state.store.profile(user["username"])

    @app.put("/api/profile")
    def save_profile(user: Resident, body: Profile):
        app.state.store.save_profile(user["username"], **body.model_dump())
        return body

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        app.state.store.logout(token(request))
        response.delete_cookie(COOKIE)

    @app.get("/api/rent")
    def rent(user: Resident):
        service = app.state.service
        rows = []
        customers = set()
        for payment in app.state.store.payments(user["username"]):
            ref = payment["ref"]
            # A local configuration change must never reassign a different user's payment.
            result = (
                service.lookup_payment(ref)
                if service.payments.get(ref) == payment["intent"]
                else None
            )
            if result and isinstance(result.customer, str) and result.customer.startswith("cus_"):
                customers.add(result.customer)
            rows.append(
                {
                    "period": payment["period"],
                    "message": result.resident_reply if result else UNVERIFIED,
                    "portal": service.portal if result and result.needs_method else None,
                }
            )
        invoices = json.loads(os.getenv("STRIPE_RENT_INVOICES") or "{}")
        return (
            open_invoices(
                service, invoices.get(user["username"]), customers, {r["period"] for r in rows}
            )
            + rows
        )

    @app.get("/api/maintenance")
    def requests(user: User):
        return app.state.store.requests(user)

    @app.post("/api/maintenance", status_code=201)
    def submit(body: Maintenance, user: Resident):
        # Maintenance text is never a payment lookup.
        plan = ApartmentIntake().plan(body.description)
        category = next((t[6:] for t in plan["tags"] if t.startswith("issue_")), "general")
        return {
            "id": app.state.store.submit(
                user["username"], body.description, plan["priority"], category
            )
        }

    @app.patch("/api/maintenance/{number}", dependencies=[Depends(staff)])
    def update(number: int, body: Update):
        if not app.state.store.update(number, body.status):
            raise HTTPException(404, "Request not found")
        return {"status": body.status}

    staff_only = [Depends(staff)]
    app.get("/api/examples", dependencies=staff_only)(scenarios)

    @app.get("/api/references", dependencies=staff_only)
    def references():
        return sorted(app.state.service.payments)

    @app.post("/api/plan", dependencies=staff_only)
    def plan(issue: Issue):
        return app.state.service.plan(issue.description, issue.resident_ref)

    if static:
        app.mount("/", StaticFiles(directory=static, html=True))
    return app


def app_from_env() -> FastAPI:
    return create_app(static=Path("ui/dist"))
