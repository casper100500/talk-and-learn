"""Paid models through the OpenAI API. Each request costs a little of the account's credit."""

import httpx
from django.conf import settings
from django.db import connections

from ..spending import check_allowed, record_request
from ..usage import count_request
from .base import ChatResult, post_with_deadline


class OpenAIClient:
    provider = "openai"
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
        purpose: str = "chat",
    ) -> ChatResult:
        """Ask one model; `timeout` is a hard limit for the whole request."""
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")
        check_allowed(model)
        # No temperature: the newer models accept only their default value. How long a model
        # thinks is set once for all requests (OPENAI_REASONING_EFFORT), not per request.
        payload: dict = {"model": model, "messages": messages}
        if json_format:
            payload["response_format"] = {"type": "json_object"}
        if settings.OPENAI_REASONING_EFFORT:
            payload["reasoning_effort"] = settings.OPENAI_REASONING_EFFORT

        def record_late(late: httpx.Response) -> None:
            """An answer after the time limit is paid too. This runs in a worker thread."""
            try:
                if late.status_code == 200:
                    record_request(model, purpose, late.json())
            finally:
                connections.close_all()

        try:
            response = post_with_deadline(
                f"{settings.OPENAI_URL}/chat/completions",
                timeout=timeout,
                on_late=record_late,
                json=payload,
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            )
        finally:
            count_request(self.provider)
        if response.status_code == 429:
            count_request(self.provider, rate_limited=True)
        response.raise_for_status()
        data = response.json()
        record_request(model, purpose, data)
        content = data["choices"][0]["message"]["content"]
        if not content or not content.strip():
            raise ValueError("OpenAI returned an empty response")
        return ChatResult(content, self.provider, data.get("model") or model)
