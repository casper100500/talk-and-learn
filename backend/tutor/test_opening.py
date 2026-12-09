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
        self.assertIn("suggest two or three possible topics", chat.call_args.args[0][0]["content"])

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline_falls_back_to_the_fixed_greeting(self, _post):
        response = self.client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
        self.assertEqual(response.data["opening"], get_language("fr").opening)
        self.assertEqual(response.data["provider"], "fallback")
        self.assertIsNone(Conversation.objects.get(id=response.data["conversation_id"]).completed_at)
