from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Conversation, ConversationTurn, ModelRun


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
        self.assertEqual(ConversationTurn.objects.count(), 2)
        self.assertEqual(ModelRun.objects.count(), 1)

