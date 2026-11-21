from dataclasses import dataclass
from time import perf_counter

import httpx
from django.conf import settings

from .models import Conversation


@dataclass(frozen=True)
class TutorReply:
    content: str
    provider: str
    model: str
    latency_ms: int
    success: bool
    error: str = ""


class OllamaTutor:
    system_prompt = (
        "You are a friendly English tutor. Keep replies short and conversational. "
        "Correct important mistakes gently, explain one point at a time, and finish "
        "with a natural question that encourages the learner to answer in English."
    )

    def reply(self, conversation: Conversation) -> TutorReply:
        started = perf_counter()
        turns = list(conversation.turns.order_by("-created_at")[:12])
        turns.reverse()
        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend({"role": turn.role, "content": turn.content} for turn in turns)

        try:
            response = httpx.post(
                f"{settings.OLLAMA_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": messages,
                    "stream": False,
                },
                timeout=60,
            )
            response.raise_for_status()
            content = response.json()["message"]["content"].strip()
            if not content:
                raise ValueError("Ollama returned an empty response")
            return TutorReply(
                content=content,
                provider="ollama",
                model=settings.OLLAMA_MODEL,
                latency_ms=int((perf_counter() - started) * 1000),
                success=True,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            last_message = turns[-1].content if turns else ""
            return TutorReply(
                content=(
                    "The local tutor is offline, but your message was saved. "
                    f'You wrote: “{last_message}” Start Ollama and send another message '
                    "to continue the AI conversation."
                ),
                provider="fallback",
                model=settings.OLLAMA_MODEL,
                latency_ms=int((perf_counter() - started) * 1000),
                success=False,
                error=str(exc),
            )

