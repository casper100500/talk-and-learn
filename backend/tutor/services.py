import json
from dataclasses import dataclass
from time import perf_counter

import httpx
from django.conf import settings

from .languages import LANGUAGES, get_language
from .models import Conversation


@dataclass(frozen=True)
class TutorReply:
    content: str
    provider: str
    model: str
    latency_ms: int
    success: bool
    error: str = ""


OPENING_MESSAGE = LANGUAGES["en"].opening
FAREWELL_MESSAGE = LANGUAGES["en"].farewell


def system_prompt(language: str) -> str:
    return (
        f"You are Mira, a friendly {language} tutor on a voice call. The learner is practising "
        f"{language} and chooses the topic, so follow their lead. Speak only in {language}. "
        "Your words are spoken aloud: reply in one to three short, simple sentences with no "
        "markdown, lists, or emoji. Correct an important mistake gently when it helps, one "
        "point at a time, and finish with a natural question that keeps the learner talking."
    )


def closing_instruction(language: str) -> str:
    return (
        f"This is your last message of the call. In {language}, react briefly to what the "
        "learner just said, then say warmly that you have to go and that it was nice talking "
        "to them. Do not ask a question."
    )


class OllamaTutor:
    def reply(self, conversation: Conversation, closing: bool = False) -> TutorReply:
        started = perf_counter()
        language = get_language(conversation.language)
        turns = list(conversation.turns.order_by("-created_at")[:12])
        turns.reverse()
        messages = [{"role": "system", "content": system_prompt(language.name)}]
        messages.extend({"role": turn.role, "content": turn.content} for turn in turns)
        if closing:
            messages.append({"role": "system", "content": closing_instruction(language.name)})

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
                content=language.farewell if closing else (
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
        language = get_language(conversation.language).name
        learner_lines = [
            turn.content
            for turn in conversation.turns.filter(role="user").order_by("created_at")
        ]
        prompt = (
            f"Review this {language} learner conversation. Return only valid JSON with keys "
            '"summary" (one encouraging sentence in English) and "corrections" (an array of at '
            'most five objects with "original" (the learner\'s words), "better" (a corrected '
            f'version in {language}), and "explanation" (one short sentence in English)). '
            "Only include real mistakes. Do not use markdown.\n\n"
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
                "reviewed": True,
            }
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return {
                "summary": "Conversation completed. Start Ollama to generate detailed corrections.",
                "corrections": [],
                "reviewed": False,
            }


class SpeechSynthesizer:
    """Mira's voice: native neural voices (Piper) from the local speech service."""

    def synthesize(self, text: str, language: str) -> bytes:
        response = httpx.post(
            f"{settings.SPEECH_URL}/synthesize",
            json={"text": text, "language": language},
            timeout=60,
        )
        response.raise_for_status()
        return response.content


class WhisperTranscriber:
    def transcribe(self, uploaded_file, language: str = "en") -> str:
        response = httpx.post(
            f"{settings.SPEECH_URL}/transcribe",
            files={
                "audio": (
                    uploaded_file.name,
                    uploaded_file.read(),
                    uploaded_file.content_type or "audio/mp4",
                )
            },
            data={"language": language},
            timeout=120,
        )
        response.raise_for_status()
        text = response.json().get("text", "").strip()
        if not text:
            raise ValueError("No speech was detected.")
        return text
