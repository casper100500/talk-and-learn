"""Hosted models through OpenRouter's OpenAI-compatible API."""

from time import monotonic

import httpx
from django.conf import settings

from ..usage import count_request
from .base import ChatResult

# A model that answered "busy" is skipped for this long, so the next requests go straight
# to a model that works. Free models are often busy for minutes at a time.
BUSY_SECONDS = 300
# Too many requests, or the model has no working provider at the moment.
BUSY_STATUSES = {404, 429, 502, 503}

_busy_until: dict[str, float] = {}


def models_to_try(model: str) -> list[str]:
    """The picked model, then the fallback models; models known to be busy go last."""
    models = [model, *(m for m in settings.OPENROUTER_FALLBACK_MODELS if m != model)]
    now = monotonic()
    free = [m for m in models if _busy_until.get(m, 0) <= now]
    busy = [m for m in models if m not in free]
    return free + busy


class OpenRouterClient:
    provider = "openrouter"
    reviews_whole_call = True

    def chat(
        self,
        messages: list[dict],
        *,
        timeout: int,
        model: str,
        json_format: bool = False,
        options: dict | None = None,
        reasoning: str = "minimal",
    ) -> ChatResult:
        """Ask the model; when it is busy, ask the next fallback model at once.

        OpenRouter can also fall back by itself (the "models" field), but it first retries
        a busy model for a long time: a reply then took minutes instead of seconds.
        """
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY is not set")
        # Least possible thinking, like think=False for Ollama (some free models cannot turn it
        # off), and no reasoning text in the answer.
        payload: dict = {
            "messages": messages,
            "reasoning": {"effort": reasoning, "exclude": True},
        }
        if json_format:
            payload["response_format"] = {"type": "json_object"}
        options = options or {}
        if "temperature" in options:
            payload["temperature"] = options["temperature"]
        # No max_tokens: on thinking models it also caps the reasoning and can leave no answer.
        error: Exception = ValueError("No OpenRouter model is configured")
        for candidate in models_to_try(model):
            try:
                return self._ask(candidate, payload, timeout, json_format)
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                error = exc
                busy = (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code in BUSY_STATUSES
                )
                if busy or isinstance(exc, httpx.TimeoutException):
                    _busy_until[candidate] = monotonic() + BUSY_SECONDS
                elif isinstance(exc, httpx.HTTPStatusError):
                    break  # a wrong key or request fails the same way on every model
        raise error

    def _ask(self, model: str, payload: dict, timeout: int, json_format: bool) -> ChatResult:
        """One request to one model."""
        try:
            response = httpx.post(
                f"{settings.OPENROUTER_URL}/chat/completions",
                json={"model": model, **payload},
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "X-Title": "Talk and Learn",
                },
                timeout=timeout,
            )
        finally:
            count_request(self.provider)
        if response.status_code == 429:
            count_request(self.provider, rate_limited=True)
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        if not content or not content.strip():
            raise ValueError("OpenRouter returned an empty response")
        if json_format:
            content = (
                content.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
            )
        _busy_until.pop(model, None)
        return ChatResult(content, self.provider, data.get("model") or model)
