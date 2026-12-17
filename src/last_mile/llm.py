"""The only module that calls a model (CLAUDE.md rule 5).

Local Ollama models by default. A listed paid model needs allow_paid, which only the evaluation
command passes, after it has shown a cost estimate and been told yes.
"""

import logging
import os
import time
from collections.abc import Callable
from urllib.parse import urlparse

# Stop LiteLLM fetching its price list over the network at import.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import litellm  # noqa: E402

from last_mile.trace import TraceStore  # noqa: E402

litellm.telemetry = False
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

DEFAULT_MODEL = "ollama_chat/qwen3:8b"
DEFAULT_BASE_URL = "http://127.0.0.1:11434"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "host.docker.internal"}


# Dollars per million input and output tokens.
PRICES = {
    "anthropic/claude-haiku-5-5": (0.10, 0.50),
    "anthropic/claude-sonnet-5-5": (2.00, 10.00),
}
PRICES_CHECKED = "2026-12-17"


class ModelRefused(Exception):
    """The configured model or endpoint is not allowed."""


class ModelError(Exception):
    """The model call failed. The message carries no prompt text."""


class LLM:
    def __init__(
        self,
        trace: TraceStore,
        model: str | None = None,
        base_url: str | None = None,
        completion: Callable | None = None,
        allow_paid: bool = False,
        observer: Callable[[list[dict]], None] | None = None,
    ) -> None:
        self.model = model or os.environ.get("LLM_MODEL") or DEFAULT_MODEL
        self.base_url = base_url or os.environ.get("OLLAMA_BASE_URL") or DEFAULT_BASE_URL
        self.paid = self.model in PRICES
        if self.paid:
            if not (allow_paid and os.environ.get("ANTHROPIC_API_KEY")):
                raise ModelRefused("a paid model needs explicit permission and an API key")
        else:
            # Ollama "cloud" models run remotely even though the server is local.
            if not self.model.startswith(("ollama/", "ollama_chat/")) or "cloud" in self.model:
                raise ModelRefused("only local Ollama models are allowed")
            if urlparse(self.base_url).hostname not in LOCAL_HOSTS:
                raise ModelRefused("the model endpoint must be on this machine")
        self._observer = observer
        self._trace = trace
        self._completion = completion or litellm.completion

    def complete(self, ticket_id: str, messages: list[dict], tools: list[dict]):
        """Return the model's message. Every attempt is traced, without any prompt text."""
        if self._observer:
            self._observer(messages)
        # Claude thinks by default, which rules out the sampling settings used locally.
        options = (
            {"max_tokens": 4096}
            if self.paid
            else {"api_base": self.base_url, "temperature": 0, "seed": 0, "think": False}
        )
        started = time.perf_counter()
        try:
            response = self._completion(
                model=self.model,
                messages=messages,
                tools=tools,
                num_retries=0,
                timeout=180,
                **options,
            )
            message = response.choices[0].message
        except Exception as error:
            self._trace.record(
                ticket_id, self.model, "error", _elapsed(started), error_type=type(error).__name__
            )
            raise ModelError(type(error).__name__) from None
        usage = getattr(response, "usage", None)
        hidden = getattr(response, "_hidden_params", None) or {}
        prompt = getattr(usage, "prompt_tokens", None)
        output = getattr(usage, "completion_tokens", None)
        cost = hidden.get("response_cost")
        if self.paid and prompt is not None and output is not None:
            price_in, price_out = PRICES[self.model]
            cost = (prompt * price_in + output * price_out) / 1_000_000
        self._trace.record(
            ticket_id,
            self.model,
            "ok",
            _elapsed(started),
            prompt_tokens=prompt,
            completion_tokens=output,
            cost_usd=cost,
        )
        return message


def _elapsed(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
