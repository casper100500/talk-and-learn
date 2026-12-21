"""Paid models through the OpenAI API. Each request costs a little of the account's credit."""

import json
from collections.abc import Iterator
from time import monotonic

import httpx
from django.conf import settings
from django.db import connections

from ..spending import check_allowed, record_request
from ..usage import count_request
from .base import ChatResult, post_with_deadline


class OpenAIClient:
    provider = "openai"
    reviews_whole_call = True
    # Measured with gpt-6-luna on 40 sentences: no false corrections without the check, and the
    # check rejected 2 of 20 good ones, and nearly all of them in real calls.
    double_checks_review = False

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

    def chat_stream(
        self, messages: list[dict], *, timeout: int, model: str, purpose: str = "chat"
    ) -> Iterator[str]:
        """The answer in pieces, as the model writes it; `timeout` limits the whole answer."""
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")
        check_allowed(model)
        payload: dict = {
            "model": model,
            "messages": messages,
            "stream": True,
            # The last piece then carries the token counts, which give the price.
            "stream_options": {"include_usage": True},
        }
        if settings.OPENAI_REASONING_EFFORT:
            payload["reasoning_effort"] = settings.OPENAI_REASONING_EFFORT
        deadline = monotonic() + timeout
        try:
            with httpx.stream(
                "POST",
                f"{settings.OPENAI_URL}/chat/completions",
                timeout=timeout,
                json=payload,
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            ) as response:
                if response.status_code == 429:
                    count_request(self.provider, rate_limited=True)
                response.raise_for_status()
                for line in response.iter_lines():
                    if monotonic() > deadline:
                        raise httpx.ReadTimeout(f"No full answer in {timeout} seconds")
                    if not line.startswith("data:") or line.strip() == "data: [DONE]":
                        continue
                    data = json.loads(line[5:])
                    if data.get("usage"):
                        record_request(model, purpose, data)
                    for choice in data.get("choices") or []:
                        piece = (choice.get("delta") or {}).get("content")
                        if piece:
                            yield piece
        finally:
            count_request(self.provider)
