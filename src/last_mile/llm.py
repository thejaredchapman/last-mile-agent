"""The only module that calls a model (CLAUDE.md rule 5). Local Ollama models only for now."""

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


class ModelRefused(Exception):
    """The configured model or endpoint is not local."""


class ModelError(Exception):
    """The model call failed. The message carries no prompt text."""


class LLM:
    def __init__(
        self,
        trace: TraceStore,
        model: str | None = None,
        base_url: str | None = None,
        completion: Callable | None = None,
    ) -> None:
        self.model = model or os.environ.get("LLM_MODEL") or DEFAULT_MODEL
        self.base_url = base_url or os.environ.get("OLLAMA_BASE_URL") or DEFAULT_BASE_URL
        # Ollama "cloud" models run remotely even though the server is local.
        if not self.model.startswith(("ollama/", "ollama_chat/")) or "cloud" in self.model:
            raise ModelRefused("only local Ollama models are allowed")
        if urlparse(self.base_url).hostname not in LOCAL_HOSTS:
            raise ModelRefused("the model endpoint must be on this machine")
        self._trace = trace
        self._completion = completion or litellm.completion

    def complete(self, ticket_id: str, messages: list[dict], tools: list[dict]):
        """Return the model's message. Every attempt is traced, without any prompt text."""
        started = time.perf_counter()
        try:
            response = self._completion(
                model=self.model,
                api_base=self.base_url,
                messages=messages,
                tools=tools,
                temperature=0,
                seed=0,
                think=False,
                num_retries=0,
                timeout=180,
            )
            message = response.choices[0].message
        except Exception as error:
            self._trace.record(
                ticket_id, self.model, "error", _elapsed(started), error_type=type(error).__name__
            )
            raise ModelError(type(error).__name__) from None
        usage = getattr(response, "usage", None)
        hidden = getattr(response, "_hidden_params", None) or {}
        self._trace.record(
            ticket_id,
            self.model,
            "ok",
            _elapsed(started),
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            cost_usd=hidden.get("response_cost"),
        )
        return message


def _elapsed(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
