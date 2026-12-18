"""Tests for the OpenRouter provider."""

from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from tutor.chat_models import chat_models
from tutor.models import Conversation
from tutor.services import Tutor, chat_model_for

OPENROUTER = dict(
    LLM_PROVIDER="openrouter",
    OPENROUTER_API_KEY="test-key",
    OPENROUTER_URL="https://openrouter.test/api/v1",
    OPENROUTER_MODEL="vendor/chat",
    OPENROUTER_REVIEW_MODEL="vendor/review",
    OPENROUTER_CHAT_MODELS=["vendor/other"],
    OPENROUTER_FALLBACK_MODELS=["vendor/chat", "vendor/spare"],
)


def completion(content):
    """Build a fake OpenRouter answer with the given content."""
    response = MagicMock()
    response.json.return_value = {
        "model": "vendor/chat",
        "choices": [{"message": {"content": content}}],
    }
    return response


@override_settings(**OPENROUTER)
class OpenRouterTests(TestCase):
    """Tests for hosted models through OpenRouter."""

    def setUp(self):
        """Create an English call with one learner line."""
        user = get_user_model().objects.create_user(email="or@example.com", password="x")
        self.conversation = Conversation.objects.create(user=user, language="en")
        self.conversation.turns.create(role="user", content="Hello Mira")

    @patch("tutor.services.httpx.post", return_value=completion("Hi! How are you?"))
    def test_reply_goes_through_openrouter(self, post):
        """Verify a reply is requested from OpenRouter with the key and the fallback models."""
        reply = Tutor().reply(self.conversation)
        self.assertTrue(reply.success)
        self.assertEqual(
            (reply.provider, reply.model, reply.content),
            ("openrouter", "vendor/chat", "Hi! How are you?"),
        )
        url = post.call_args.args[0]
        self.assertEqual(url, "https://openrouter.test/api/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer test-key")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "vendor/chat")
        self.assertEqual(payload["models"], ["vendor/chat", "vendor/spare"])
        self.assertEqual(payload["reasoning"], {"effort": "minimal", "exclude": True})

    @patch("tutor.services.httpx.post", return_value=completion('```json\n{"end": true}\n```'))
    def test_json_answers_are_parsed(self, post):
        """Verify a JSON answer wrapped in a code fence is still parsed."""
        decision = Tutor().wants_to_end(self.conversation, "bye")
        self.assertTrue(decision.end)
        self.assertEqual(post.call_args.kwargs["json"]["response_format"], {"type": "json_object"})

    @override_settings(OPENROUTER_API_KEY="")
    @patch("tutor.services.httpx.post")
    def test_missing_key_falls_back_without_a_request(self, post):
        """Verify a missing key gives the fallback reply without sending a request."""
        reply = Tutor().reply(self.conversation)
        self.assertEqual(reply.provider, "fallback")
        post.assert_not_called()

    def test_local_model_pick_is_replaced_by_the_openrouter_default(self):
        """Verify a local model picked earlier is replaced by the OpenRouter default."""
        self.conversation.chat_model = "gemma3:4b"
        self.assertEqual(chat_model_for(self.conversation), "vendor/chat")
        self.conversation.chat_model = "vendor/other"
        self.assertEqual(chat_model_for(self.conversation), "vendor/other")

    def test_configured_models_are_offered(self):
        """Verify the configured OpenRouter models are offered for a call."""
        self.assertEqual([m["name"] for m in chat_models()], ["vendor/chat", "vendor/other"])

    @patch("tutor.services.httpx.post")
    def test_end_check_and_reply_are_asked_together(self, post):
        """Verify the end-of-call check and the reply are requested together."""

        def openrouter(url, json, headers, timeout):
            return completion(
                '{"end": false}' if "response_format" in json else "Ça va bien, et toi ?"
            )

        post.side_effect = openrouter
        decision, reply = Tutor().respond(self.conversation, "Ça va ?")
        self.assertFalse(decision.end)
        self.assertEqual((reply.provider, reply.content), ("openrouter", "Ça va bien, et toi ?"))
        self.assertEqual(post.call_count, 2)

    @patch("tutor.services.httpx.post")
    def test_no_chat_reply_is_kept_when_the_learner_leaves(self, post):
        """Verify the chat reply is dropped when the learner is leaving."""
        post.side_effect = lambda url, json, headers, timeout: completion(
            '{"end": true}' if "response_format" in json else "Bonne idée !"
        )
        decision, reply = Tutor().respond(self.conversation, "Au revoir !")
        self.assertTrue(decision.end)
        self.assertIsNone(reply)
