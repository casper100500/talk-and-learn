"""Clients of the local speech service: Whisper (speech to text) and Piper (Mira's voice)."""

import httpx
from django.conf import settings


class SpeechSynthesizer:
    """Mira's voice: native neural voices (Piper) from the local speech service."""

    # Learner's choice -> Piper length scale (higher = slower).
    SPEEDS = {"slower": 1.2, "normal": 1.0, "faster": 0.87}

    def synthesize(self, text: str, language: str, speed: str = "normal") -> bytes:
        response = httpx.post(
            f"{settings.SPEECH_URL}/synthesize",
            json={"text": text, "language": language, "length_scale": self.SPEEDS.get(speed, 1.0)},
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
