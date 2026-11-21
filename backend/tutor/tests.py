from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Conversation, ConversationTurn, ModelRun
from .services import OPENING_MESSAGE
from .views import TutorFinishView, TutorVoiceView


class TutorTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_tutor_fallback_keeps_the_flow_usable(self, _post):
        response = self.client.post(
            "/api/tutor/messages/",
            {"message": "I go to cinema yesterday."},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["provider"], "fallback")
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(ConversationTurn.objects.count(), 3)
        first_turn = ConversationTurn.objects.order_by("created_at", "id").first()
        self.assertEqual(first_turn.role, "assistant")
        self.assertEqual(first_turn.content, OPENING_MESSAGE)
        self.assertEqual(ModelRun.objects.count(), 1)

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="I visited my friend yesterday.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_voice_turn_returns_transcript_and_progress(self, _post, _transcribe):
        audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
        response = self.client.post("/api/tutor/voice/", {"audio": audio}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["transcript"], "I visited my friend yesterday.")
        self.assertEqual(response.data["turn_count"], 1)
        self.assertEqual(response.data["max_turns"], 10)
        self.assertFalse(response.data["completed"])
        self.assertEqual(ConversationTurn.objects.filter(role="user").count(), 1)


    @patch.object(TutorFinishView.tutor, "feedback", return_value={"summary": "Nice chat.", "corrections": []})
    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="I want to talk about music.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_finish_ends_call_early_with_review(self, _post, _transcribe, _feedback):
        audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
        conversation_id = self.client.post(
            "/api/tutor/voice/", {"audio": audio}, format="multipart"
        ).data["conversation_id"]

        response = self.client.post(f"/api/tutor/conversations/{conversation_id}/finish/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["feedback"]["summary"], "Nice chat.")
        self.assertEqual(
            [turn["role"] for turn in response.data["turns"]],
            ["assistant", "user", "assistant"],
        )
        self.assertEqual(response.data["turns"][0]["content"], OPENING_MESSAGE)
        self.assertIsNotNone(Conversation.objects.get(id=conversation_id).completed_at)
