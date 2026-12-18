"""Tests for choosing the local model that answers a call."""

from unittest.mock import MagicMock, patch

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tutor import chat_models
from tutor.models import Conversation, ModelRun
from tutor.views import TutorVoiceView

GB = 1024**3
TAGS = {
    "models": [
        {
            "name": "qwen3-vl:4b-instruct-q4_K_M",
            "size": int(3.1 * GB),
            "details": {"family": "qwen3vl", "parameter_size": "4.4B"},
        },
        {
            "name": "gemma3:4b",
            "size": int(3.1 * GB),
            "details": {"family": "gemma3", "parameter_size": "3.9B"},
        },
        {
            "name": "gemma3:12b",
            "size": int(7.6 * GB),
            "details": {"family": "gemma3", "parameter_size": "12.2B"},
        },
        {
            "name": "nomic-embed-text:latest",
            "size": int(0.3 * GB),
            "details": {"family": "nomic-bert"},
        },
        {
            "name": "qwen3:4b",
            "size": int(2.3 * GB),
            "details": {"family": "qwen3", "parameter_size": "4.0B"},
        },
    ]
}
CAPABILITIES = {
    "qwen3-vl:4b-instruct-q4_K_M": ["completion", "vision", "tools"],
    "gemma3:4b": ["completion", "vision"],
    "gemma3:12b": ["completion", "vision"],
    "nomic-embed-text:latest": ["embedding"],
    "qwen3:4b": ["completion", "tools", "thinking"],
}


def tags_response():
    """Build a fake Ollama answer that lists the installed models."""
    response = MagicMock()
    response.json.return_value = TAGS
    return response


def show_response(url, json, timeout):
    """Build a fake Ollama answer with the capabilities of one model."""
    response = MagicMock()
    response.json.return_value = {"capabilities": CAPABILITIES[json["model"]]}
    return response


@override_settings(OLLAMA_MODEL="qwen3-vl:4b-instruct-q4_K_M", CHAT_MODEL_MAX_GB=5.5)
class ChatModelTests(APITestCase):
    """Tests for the local models a learner may pick for a call."""

    def setUp(self):
        """Clear the model cache and create a signed-in learner."""
        chat_models._cache.update(at=0.0, models=None)
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @patch("tutor.chat_models.httpx.post", side_effect=show_response)
    @patch("tutor.chat_models.httpx.get", return_value=tags_response())
    def test_only_installed_models_that_fit_are_offered(self, _get, _show):
        """Verify only installed chat models that fit and do not think are offered."""
        data = self.client.get("/api/tutor/models/").data
        names = [model["name"] for model in data["models"]]
        # no 12B (too big), no embedding model, no thinking model (too slow for a call)
        self.assertEqual(sorted(names), ["gemma3:4b", "qwen3-vl:4b-instruct-q4_K_M"])
        self.assertEqual(data["default"], "qwen3-vl:4b-instruct-q4_K_M")
        self.assertTrue(next(m for m in data["models"] if m["name"] == data["default"])["default"])

    @patch("tutor.chat_models.httpx.get", side_effect=httpx.ConnectError("offline"))
    def test_default_is_offered_when_ollama_is_unreachable(self, _get):
        """Verify the default model is still offered when Ollama is unreachable."""
        names = [model["name"] for model in self.client.get("/api/tutor/models/").data["models"]]
        self.assertEqual(names, ["qwen3-vl:4b-instruct-q4_K_M"])

    @patch("tutor.chat_models.httpx.get", return_value=tags_response())
    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="J'aime la radio.")
    @patch("httpx.post")
    def test_picked_model_answers_and_is_recorded(self, post, _transcribe, _get):
        """Verify the picked model answers the call and is recorded with the call."""
        # One mock for every httpx.post: /api/show for the model list, /api/chat for Mira.
        chat_answers = iter(['{"end": false}', "Quelle radio écoutes-tu ?"])

        def ollama(url, json, timeout):
            if url.endswith("/api/show"):
                return show_response(url, json, timeout)
            response = MagicMock()
            response.json.return_value = {"message": {"content": next(chat_answers)}}
            return response

        post.side_effect = ollama
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/",
            {"audio": audio, "language": "fr", "model": "gemma3:4b"},
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["model"], "gemma3:4b")
        chat_calls = [call for call in post.call_args_list if call.args[0].endswith("/api/chat")]
        self.assertEqual(len(chat_calls), 2)
        self.assertEqual({call.kwargs["json"]["model"] for call in chat_calls}, {"gemma3:4b"})
        self.assertTrue(all(call.kwargs["json"]["think"] is False for call in chat_calls))
        self.assertEqual(Conversation.objects.get().chat_model, "gemma3:4b")
        self.assertEqual(set(ModelRun.objects.values_list("model", flat=True)), {"gemma3:4b"})

    @patch("tutor.chat_models.httpx.post", side_effect=show_response)
    @patch("tutor.chat_models.httpx.get", return_value=tags_response())
    def test_too_large_thinking_or_unknown_model_is_rejected(self, _get, _show):
        """Verify a too large, thinking or unknown model is rejected."""
        for name in ("gemma3:12b", "qwen3:4b", "made-up:1b"):
            audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
            response = self.client.post(
                "/api/tutor/voice/", {"audio": audio, "model": name}, format="multipart"
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("model", response.data)
