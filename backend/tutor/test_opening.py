from datetime import timedelta
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .languages import get_language
from .models import Conversation, ModelRun
from .services import OllamaTutor


class CallStartTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("caller@example.com", "StrongPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")

    @patch.object(OllamaTutor, "_chat", return_value="Salut ! On parle de cuisine ou de voyages ?")
    def test_mira_opens_with_a_written_greeting_and_topics(self, chat):
        response = self.client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["opening"], "Salut ! On parle de cuisine ou de voyages ?")
        call = Conversation.objects.get(id=response.data["conversation_id"])
        self.assertEqual(call.turns.get().content, response.data["opening"])
        self.assertEqual(call.model_runs.get().purpose, ModelRun.Purpose.OPENING)
        self.assertIn("then suggest today's topic", chat.call_args.args[0][0]["content"])

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline_falls_back_to_the_fixed_greeting(self, _post):
        response = self.client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
        self.assertEqual(response.data["opening"], get_language("fr").opening)
        self.assertEqual(response.data["provider"], "fallback")
        self.assertIsNone(
            Conversation.objects.get(id=response.data["conversation_id"]).completed_at
        )


class CallListTests(APITestCase):
    def test_recent_finished_calls_of_the_language_newest_first(self):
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


class SpokenReviewTests(APITestCase):
    def _request(self, said):
        from tutor.services import OllamaTutor

        user = get_user_model().objects.create_user(f"spoken{said}@example.com", "StrongPass123!")
        conversation = Conversation.objects.create(user=user, language="fr")
        for n in range(said):
            conversation.turns.create(role="assistant", content=f"Question {n} ?")
            conversation.turns.create(role="user", content=f"Réponse {n}.")
        return [
            m["content"]
            for m in OllamaTutor()._reply_request(conversation, "chat")["messages"]
            if m["role"] == "system"
        ]

    def test_offer_after_five_messages_then_review_on_the_next(self):
        self.assertFalse(any("short review" in m for m in self._request(4)))
        self.assertTrue(any("would like a short review" in m for m in self._request(5)))
        self.assertTrue(
            any("You just offered the learner a short review" in m for m in self._request(6))
        )
        self.assertFalse(any("short review" in m for m in self._request(7)))

    def test_offer_comes_back_every_six_replies(self):
        self.assertTrue(any("would like a short review" in m for m in self._request(11)))
        self.assertTrue(
            any("You just offered the learner a short review" in m for m in self._request(12))
        )
        self.assertFalse(any("short review" in m for m in self._request(13)))

    def test_mira_life_is_the_same_for_the_whole_call(self):
        from tutor.services import mira_life

        self.assertEqual(mira_life(42), mira_life(42))
        self.assertNotEqual(mira_life(42), mira_life(43))


class NoSpeechTests(APITestCase):
    def test_silence_is_reported_as_no_speech_not_as_a_failure(self):
        import httpx
        from django.core.files.uploadedfile import SimpleUploadedFile

        from tutor.services import WhisperTranscriber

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
