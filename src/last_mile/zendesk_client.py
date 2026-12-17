"""The few Zendesk calls the worker needs."""

import time

import httpx


class Conflict(Exception):
    """safe_update found the ticket had changed."""


class ZendeskClient:
    def __init__(self, http: httpx.Client, client_id: str, client_secret: str) -> None:
        self._http = http
        self._client_id = client_id
        self._client_secret = client_secret
        self._token = ""
        self._expires = 0.0

    def _authorization(self) -> str:
        if time.monotonic() >= self._expires:
            response = self._http.post(
                "/oauth/tokens",
                json={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "scope": "read write",
                    "expires_in": 1800,
                },
            )
            response.raise_for_status()
            self._token = response.json()["access_token"]
            self._expires = time.monotonic() + 1700
        return f"Bearer {self._token}"

    def _request(self, method: str, url: str, **kwargs) -> dict:
        for attempt in (1, 2):
            headers = {"Authorization": self._authorization()}
            response = self._http.request(method, url, headers=headers, **kwargs)
            if response.status_code != 401 or attempt == 2:
                break
            self._expires = 0.0  # the token was revoked or expired early
        if response.status_code == 409:
            raise Conflict
        response.raise_for_status()
        return response.json()

    def ticket(self, ticket_id: str) -> dict:
        return self._request("GET", f"/api/v2/tickets/{ticket_id}")["ticket"]

    def user(self, user_id: int) -> dict:
        return self._request("GET", f"/api/v2/users/{int(user_id)}")["user"]

    def comments(self, ticket_id: str) -> list[dict]:
        url, rows = f"/api/v2/tickets/{ticket_id}/comments", []
        while url:
            page = self._request("GET", url)
            rows += page["comments"]
            url = page.get("next_page")
        return rows

    def update(self, ticket_id: str, updated_at: str, **changes: object) -> None:
        ticket = {**changes, "updated_stamp": updated_at, "safe_update": True}
        self._request("PUT", f"/api/v2/tickets/{ticket_id}", json={"ticket": ticket})
