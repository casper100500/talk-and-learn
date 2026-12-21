"""Local models through Ollama running on the host computer."""

import httpx
from django.conf import settings

from .base import ChatResult


class OllamaClient:
    provider = "ollama"
    reviews_whole_call = False
    double_checks_review = True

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
        # think=False: thinking models (qwen3) would otherwise reason for seconds before a
        # one-line reply; models without thinking accept and ignore it.
        payload: dict = {"model": model, "messages": messages, "stream": False, "think": False}
        if json_format:
            payload["format"] = "json"
        if options:
            payload["options"] = options
        response = httpx.post(f"{settings.OLLAMA_URL}/api/chat", json=payload, timeout=timeout)
        response.raise_for_status()
        return ChatResult(response.json()["message"]["content"], self.provider, model)
