"""Tests for practice languages and the endpoint of Mira's voice."""

from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tutor.languages import LANGUAGES
from tutor.models import Conversation
from tutor.views import TutorSpeechView, TutorVoiceView


class TutorLanguageAndSpeechTests(APITestCase):
    """Tests for the call language and the endpoint of Mira's voice."""

    def setUp(self):
        """Create a signed-in learner."""
        user = get_user_model().objects.create_user("speaker@example.com", "StrongPass123!")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="J'aime le football.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_french_call_greets_and_transcribes_in_french(self, _post, transcribe):
        """Verify a French call opens with the French greeting and transcribes in French."""
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart"
        )

        self.assertEqual(response.status_code, 201)
        conversation = Conversation.objects.get(id=response.data["conversation_id"])
        self.assertEqual(conversation.language, "fr")
        self.assertEqual(
            conversation.turns.order_by("created_at", "id").first().content, LANGUAGES["fr"].opening
        )
        self.assertEqual(transcribe.call_args.args[1], "fr")

    def test_unknown_language_is_rejected(self):
        """Verify a voice turn in an unknown language is rejected."""
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/", {"audio": audio, "language": "xx"}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)

    @patch.object(TutorSpeechView.synthesizer, "synthesize", return_value=b"RIFFfake-wav")
    def test_speech_returns_audio_in_requested_language(self, synthesize):
        """Verify the speech endpoint returns audio in the requested language."""
        response = self.client.get("/api/tutor/speech/", {"text": "Bonjour !", "language": "fr"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "audio/wav")
        self.assertEqual(response.content, b"RIFFfake-wav")
        synthesize.assert_called_once_with("Bonjour !", "fr", "normal")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("speech offline"))
    def test_speech_reports_unavailable_service(self, _post):
        """Verify an unreachable speech service is reported as unavailable."""
        response = self.client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
        self.assertEqual(response.status_code, 503)

    def test_speech_requires_login(self):
        """Verify the speech endpoint rejects anonymous requests."""
        self.client.credentials()
        response = self.client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
        self.assertEqual(response.status_code, 401)

    def test_removed_language_is_rejected(self):
        """Verify a language that is no longer offered is rejected."""
        response = self.client.get("/api/tutor/speech/", {"text": "Hallo", "language": "de"})
        self.assertEqual(response.status_code, 400)
