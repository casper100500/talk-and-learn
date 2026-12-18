"""Hosted models through OpenRouter's OpenAI-compatible API."""

import httpx
from django.conf import settings

from ..usage import count_request
from .base import ChatResult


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
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY is not set")
        # Least possible thinking, like think=False for Ollama (some free models cannot turn it
        # off), and no reasoning text in the answer.
        payload: dict = {
            "model": model,
            "messages": messages,
            "reasoning": {"effort": reasoning, "exclude": True},
        }
        fallbacks = [m for m in settings.OPENROUTER_FALLBACK_MODELS if m != model]
        if fallbacks:
            payload["models"] = [model, *fallbacks][:3]  # OpenRouter accepts at most 3
        if json_format:
            payload["response_format"] = {"type": "json_object"}
        options = options or {}
        if "temperature" in options:
            payload["temperature"] = options["temperature"]
        # No max_tokens: on thinking models it also caps the reasoning and can leave no answer.
        try:
            response = httpx.post(
                f"{settings.OPENROUTER_URL}/chat/completions",
                json=payload,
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
        return ChatResult(content, self.provider, data.get("model") or model)
