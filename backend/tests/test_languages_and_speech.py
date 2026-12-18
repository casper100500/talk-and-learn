"""Tests for practice languages and the endpoint of Mira's voice."""

from unittest.mock import patch

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tutor.languages import LANGUAGES
from tutor.models import Conversation
from tutor.views import TutorSpeechView, TutorVoiceView

pytestmark = pytest.mark.django_db


@patch.object(TutorVoiceView.transcriber, "transcribe", return_value="J'aime le football.")
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_french_call_greets_and_transcribes_in_french(_post, transcribe, auth_client):
    """Verify a French call opens with the French greeting and transcribes in French."""
    audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
    response = auth_client.post(
        "/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart"
    )

    assert response.status_code == 201
    conversation = Conversation.objects.get(id=response.data["conversation_id"])
    assert conversation.language == "fr"
    assert (
        conversation.turns.order_by("created_at", "id").first().content == LANGUAGES["fr"].opening
    )
    assert transcribe.call_args.args[1] == "fr"


def test_unknown_language_is_rejected(auth_client):
    """Verify a voice turn in an unknown language is rejected."""
    audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
    response = auth_client.post(
        "/api/tutor/voice/", {"audio": audio, "language": "xx"}, format="multipart"
    )
    assert response.status_code == 400


@patch.object(TutorSpeechView.synthesizer, "synthesize", return_value=b"RIFFfake-wav")
def test_speech_returns_audio_in_requested_language(synthesize, auth_client):
    """Verify the speech endpoint returns audio in the requested language."""
    response = auth_client.get("/api/tutor/speech/", {"text": "Bonjour !", "language": "fr"})

    assert response.status_code == 200
    assert response["Content-Type"] == "audio/wav"
    assert response.content == b"RIFFfake-wav"
    synthesize.assert_called_once_with("Bonjour !", "fr", "normal")


@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("speech offline"))
def test_speech_reports_unavailable_service(_post, auth_client):
    """Verify an unreachable speech service is reported as unavailable."""
    response = auth_client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
    assert response.status_code == 503


def test_speech_requires_login(api_client):
    """Verify the speech endpoint rejects anonymous requests."""
    response = api_client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
    assert response.status_code == 401


def test_removed_language_is_rejected(auth_client):
    """Verify a language that is no longer offered is rejected."""
    response = auth_client.get("/api/tutor/speech/", {"text": "Hallo", "language": "de"})
    assert response.status_code == 400
