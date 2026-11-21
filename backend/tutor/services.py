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


OPENING_MESSAGE = "Hi there! I'm Mira. What topic would you like to talk about today?"
FAREWELL_MESSAGE = "It was really nice talking to you, but I have to go now. See you next time!"
CLOSING_INSTRUCTION = (
    "This is your last message of the call. React briefly to what the learner just said, "
    "then say warmly that you have to go and that it was nice talking to them. "
    "Do not ask a question."
)


class OllamaTutor:
    system_prompt = (
        "You are Mira, a friendly English tutor on a voice call. The learner chooses "
        "the topic, so follow their lead. Your words are spoken aloud: reply in one to "
        "three short sentences of plain spoken English with no markdown, lists, or emoji. "
        "Correct an important mistake gently when it helps, one point at a time, and "
        "finish with a natural question that keeps the learner talking in English."
    )

    def reply(self, conversation: Conversation, closing: bool = False) -> TutorReply:
        started = perf_counter()
        turns = list(conversation.turns.order_by("-created_at")[:12])
        turns.reverse()
        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend({"role": turn.role, "content": turn.content} for turn in turns)
        if closing:
            messages.append({"role": "system", "content": CLOSING_INSTRUCTION})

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
                content=FAREWELL_MESSAGE if closing else (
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

    def feedback(self, conversation: Conversation) -> dict:
        import json

        learner_lines = [
            turn.content
            for turn in conversation.turns.filter(role="user").order_by("created_at")
        ]
        prompt = (
            "Review this English learner conversation. Return only valid JSON with keys "
            '"summary" (one encouraging sentence) and "corrections" (an array of at most '
            'five objects with "original", "better", and "explanation"). Do not use markdown.\n\n'
            + "\n".join(f"Learner: {line}" for line in learner_lines)
        )
        try:
            response = httpx.post(
                f"{settings.OLLAMA_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "format": "json",
                    "stream": False,
                },
                timeout=90,
            )
            response.raise_for_status()
            data = json.loads(response.json()["message"]["content"])
            return {
                "summary": str(data.get("summary", "Good work completing the conversation.")),
                "corrections": list(data.get("corrections", []))[:5],
            }
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return {
                "summary": "Conversation completed. Start Ollama to generate detailed corrections.",
                "corrections": [],
            }


class WhisperTranscriber:
    def transcribe(self, uploaded_file) -> str:
        response = httpx.post(
            f"{settings.SPEECH_URL}/transcribe",
            files={
                "audio": (
                    uploaded_file.name,
                    uploaded_file.read(),
                    uploaded_file.content_type or "audio/mp4",
                )
            },
            timeout=120,
        )
        response.raise_for_status()
        text = response.json().get("text", "").strip()
        if not text:
            raise ValueError("No speech was detected.")
        return text

