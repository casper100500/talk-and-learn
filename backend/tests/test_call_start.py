"""Tests for starting a call, the list of recent calls, and silent recordings."""

from datetime import timedelta
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tutor.languages import get_language
from tutor.models import Conversation, ModelRun
from tutor.services import Tutor


class CallStartTests(APITestCase):
    """Tests for starting a call."""

    def setUp(self):
        """Create a signed-in learner."""
        user = get_user_model().objects.create_user("caller@example.com", "StrongPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")

    @patch.object(Tutor, "_chat", return_value="Salut ! On parle de cuisine ou de voyages ?")
    def test_mira_opens_with_a_written_greeting_and_topics(self, chat):
        """Verify Mira opens with a model-written greeting that is saved as the first turn."""
        response = self.client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["opening"], "Salut ! On parle de cuisine ou de voyages ?")
        call = Conversation.objects.get(id=response.data["conversation_id"])
        self.assertEqual(call.turns.get().content, response.data["opening"])
        self.assertEqual(call.model_runs.get().purpose, ModelRun.Purpose.OPENING)
        self.assertIn("then suggest today's topic", chat.call_args.args[0][0]["content"])

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline_falls_back_to_the_fixed_greeting(self, _post):
        """Verify the fixed greeting is used when the model is offline."""
        response = self.client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
        self.assertEqual(response.data["opening"], get_language("fr").opening)
        self.assertEqual(response.data["provider"], "fallback")
        self.assertIsNone(
            Conversation.objects.get(id=response.data["conversation_id"]).completed_at
        )


class CallListTests(APITestCase):
    """Tests for the list of recent calls."""

    def test_recent_finished_calls_of_the_language_newest_first(self):
        """Verify only finished calls of the language are listed, newest first."""
        from django.utils import timezone

        user = get_user_model().objects.create_user("lister@example.com", "StrongPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
        older = Conversation.objects.create(
            user=user,
            language="fr",
            completed_at=timezone.now() - timedelta(days=1),
            memory="Talked about Luigi.",
        )
        older.turns.create(role="user", content="Je préfère Luigi.")
        newer = Conversation.objects.create(
            user=user,
            language="fr",
            completed_at=timezone.now(),
            feedback={
                "reviewed": True,
                "title": "Les jeux vidéo",
                "corrections": [{"original": "a", "better": "b", "mistakes": [{}, {}]}],
            },
        )
        newer.turns.create(role="user", content="Je vais au maison.")
        Conversation.objects.create(user=user, language="fr")  # unfinished: not listed
        Conversation.objects.create(
            user=user, language="en", completed_at=timezone.now()
        )  # other language

        calls = self.client.get("/api/tutor/conversations/?language=fr").data["calls"]
        self.assertEqual([c["id"] for c in calls], [newer.id, older.id])
        self.assertEqual(
            (calls[0]["title"], calls[0]["mistakes"], calls[0]["replies"]), ("Les jeux vidéo", 2, 1)
        )
        self.assertEqual(calls[1]["title"], "Je préfère Luigi.")


class NoSpeechTests(APITestCase):
    """Tests for a recording with no speech in it."""

    def test_silence_is_reported_as_no_speech_not_as_a_failure(self):
        """Verify silence is reported as 'no speech', not as a server failure."""
        import httpx
        from django.core.files.uploadedfile import SimpleUploadedFile

        from tutor.speech import WhisperTranscriber

        user = get_user_model().objects.create_user("quiet@example.com", "StrongPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
        silence = httpx.HTTPStatusError(
            "422", request=httpx.Request("POST", "http://speech"), response=httpx.Response(422)
        )
        with patch.object(WhisperTranscriber, "transcribe", side_effect=silence):
            response = self.client.post(
                "/api/tutor/transcribe/",
                {
                    "audio": SimpleUploadedFile("a.m4a", b"0" * 64, content_type="audio/mp4"),
                    "language": "fr",
                },
            )
        self.assertEqual((response.status_code, response.data["detail"]), (422, "No speech heard."))
