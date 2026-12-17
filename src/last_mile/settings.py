"""Environment settings shared by the API and worker."""

import os

STUB_SECRET = "local-stub-only"


def _secret(name: str) -> str:
    """Read a required secret, and refuse the stand-in value against a real HTTPS account."""
    value = os.environ.get(name, "")
    real = os.environ.get("ZENDESK_BASE_URL", "").startswith("https://")
    if not value or (real and value == STUB_SECRET):
        raise RuntimeError(f"{name} is not set")
    return value


def webhook_secret() -> str:
    return _secret("ZENDESK_WEBHOOK_SECRET")


def client_secret() -> str:
    return _secret("ZENDESK_CLIENT_SECRET")
