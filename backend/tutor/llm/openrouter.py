"""Hosted models through OpenRouter's OpenAI-compatible API.

Free models come and go: one stops being free, another is too busy for an hour. So the
client never depends on one model. It asks the candidates one by one, skips a model that
just refused, and in automatic mode reads the list of free models from OpenRouter itself.
"""

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from time import monotonic

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from ..usage import count_request
from .base import ChatResult

# OPENROUTER_MODEL=auto: any free model that answers. For the review only the preferred
# models (OPENROUTER_FALLBACK_MODELS) are used: it needs a model known to be good enough.
AUTO = "auto"
AUTO_REVIEW = "auto-review"

# A model that answered "busy" is skipped for this long, so the next requests go straight
# to a model that works. Free models are often busy for minutes at a time.
BUSY_SECONDS = 300
# A model that cannot serve this kind of request at all is skipped for longer.
UNUSABLE_SECONDS = 3600
# Too many requests, or the model's provider is down at the moment.
BUSY_STATUSES = {429, 502, 503}
# The model takes no plain chat request, or has no free provider left.
UNUSABLE_STATUSES = {400, 404}
# Each try counts against the daily limit of free requests, so one request tries only a few.
MAX_TRIES = 4
# How long the list of free models from OpenRouter is kept.
LIST_SECONDS = 3600

FREE_MODELS_KEY = "openrouter_free_models"
FREE_MODELS_AT_KEY = "openrouter_free_models_at"
CURRENT_KEY = "openrouter_current_model"

# httpx's timeout only limits the wait for the next bytes, and OpenRouter keeps a slow
# request alive with empty lines. The pool lets the caller stop waiting after a fixed time.
_pool = ThreadPoolExecutor(max_workers=32, thread_name_prefix="openrouter")


def is_auto(model: str) -> bool:
    return model in (AUTO, AUTO_REVIEW)


def busy_key(model: str) -> str:
    return f"openrouter_busy:{model}"


def free_models(refresh: bool = False) -> list[str]:
    """Ids of the free chat models OpenRouter offers now; the list is kept for an hour."""
    cached = cache.get(FREE_MODELS_KEY)
    if cached is not None and not refresh:
        return cached
    try:
        response = httpx.get(f"{settings.OPENROUTER_URL}/models", timeout=10)
        response.raise_for_status()
        models = [
            item["id"]
            for item in response.json()["data"]
            if item["id"].endswith(":free")
            # "openrouter/..." are routers and "~vendor/..." are aliases of a listed model.
            and not item["id"].startswith(("openrouter/", "~"))
            and "text" in ((item.get("architecture") or {}).get("output_modalities") or ["text"])
        ]
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return cached or []
    cache.set(FREE_MODELS_KEY, models, LIST_SECONDS)
    cache.set(FREE_MODELS_AT_KEY, timezone.now().isoformat(), None)
    return models


def candidates(model: str) -> list[str]:
    """Every model that may answer a request for `model`, best first."""
    preferred = list(settings.OPENROUTER_FALLBACK_MODELS)
    if model == AUTO_REVIEW:
        models = preferred
    elif model == AUTO:
        current = cache.get(CURRENT_KEY)
        models = [*preferred, *([current] if current else []), *free_models()]
    else:
        models = [model, *preferred]
    return list(dict.fromkeys(models))


def models_to_try(model: str) -> list[str]:
    """The first few candidates; models known to be busy go last."""
    models = candidates(model)
    busy = cache.get_many([busy_key(m) for m in models])
    free = [m for m in models if busy_key(m) not in busy]
    return (free + [m for m in models if m not in free])[:MAX_TRIES]


def forget_busy_models(model: str) -> None:
    """Give every candidate a new chance (used by the "check now" button)."""
    cache.delete_many([busy_key(m) for m in candidates(model)])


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
        """Ask the model; when it is busy, ask the next candidate at once.

        `timeout` is a hard limit for the whole call, however many models are tried.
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
        deadline = monotonic() + timeout
        error: Exception = ValueError("No OpenRouter model answered")
        for candidate in models_to_try(model):
            remaining = deadline - monotonic()
            if remaining < 0.5:
                break
            try:
                result = self._ask(candidate, payload, remaining, json_format)
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                error = exc
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 0
                if status in BUSY_STATUSES or isinstance(exc, httpx.TimeoutException):
                    cache.set(busy_key(candidate), True, BUSY_SECONDS)
                elif status in UNUSABLE_STATUSES:
                    cache.set(busy_key(candidate), True, UNUSABLE_SECONDS)
                elif status:
                    break  # a wrong key or no credit fails the same way on every model
            else:
                if is_auto(model):
                    cache.set(CURRENT_KEY, candidate, None)
                return result
        raise error

    def _ask(self, model: str, payload: dict, timeout: float, json_format: bool) -> ChatResult:
        """One request to one model, given up after `timeout` seconds."""
        future = _pool.submit(
            httpx.post,
            f"{settings.OPENROUTER_URL}/chat/completions",
            json={"model": model, **payload},
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "X-Title": "Talk and Learn",
            },
            timeout=timeout,
        )
        try:
            response = future.result(timeout=timeout)
        except FutureTimeout:
            raise httpx.ReadTimeout(f"{model} gave no answer in {timeout:.0f} seconds") from None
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
        cache.delete(busy_key(model))
        return ChatResult(content, self.provider, data.get("model") or model)
