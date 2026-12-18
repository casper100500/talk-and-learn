"""Tests for the "Mira's AI" card in Settings: the status and the "check now" button."""

from unittest.mock import MagicMock, patch

import httpx
import pytest
from django.utils import timezone

from tutor.models import AiUsage, Conversation, ModelRun

pytestmark = pytest.mark.django_db


def completion(model):
    """Build a fake OpenRouter answer written by the given model."""
    response = MagicMock(status_code=200)
    response.json.return_value = {"model": model, "choices": [{"message": {"content": "Hi!"}}]}
    return response


def refusal():
    """Build a fake OpenRouter answer that says the model is busy."""
    response = MagicMock(status_code=429)
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "busy", request=MagicMock(), response=response
    )
    return response


def model_list(*ids):
    """Build a fake answer of OpenRouter's model list."""
    response = MagicMock()
    response.json.return_value = {"data": [{"id": model_id} for model_id in ids]}
    return response


def key_info(url, **kwargs):
    """Answer OpenRouter's GET requests: the model list, or the key on the free tier."""
    if url.endswith("/models"):
        return model_list("vendor/good:free", "other/new:free")
    response = MagicMock()
    response.json.return_value = {"data": {"is_free_tier": True}}
    return response


@pytest.fixture
def automatic_mode(settings):
    """Switch to OpenRouter in automatic mode with one preferred model."""
    settings.LLM_PROVIDER = "openrouter"
    settings.OPENROUTER_API_KEY = "test-key"
    settings.OPENROUTER_URL = "https://openrouter.test/api/v1"
    settings.OPENROUTER_MODEL = "auto"
    settings.OPENROUTER_FALLBACK_MODELS = ["vendor/good:free"]


def test_status_requires_login(api_client):
    """Verify the AI status is not shown to anonymous requests."""
    assert api_client.get("/api/tutor/ai/").status_code == 401
    assert api_client.post("/api/tutor/ai/check/").status_code == 401


def test_status_with_a_local_model(auth_client, settings):
    """Verify the status names the local model and has no free-model data."""
    settings.OLLAMA_MODEL = "local-model:4b"

    data = auth_client.get("/api/tutor/ai/").data

    assert (data["provider"], data["automatic"], data["model"]) == (
        "ollama",
        False,
        "local-model:4b",
    )
    assert data["free_models"] is None
    assert data["requests_today"] is None
    assert data["daily_limit"] is None


@pytest.mark.usefixtures("automatic_mode")
@patch("tutor.ai_status.httpx.get", side_effect=key_info)
def test_status_shows_the_last_answer_and_todays_requests(_get, auth_client, user):
    """Verify the status reports the last real answer and the request counter."""
    call = Conversation.objects.create(user=user, language="en")
    ModelRun.objects.create(
        conversation=call,
        purpose=ModelRun.Purpose.REPLY,
        provider="openrouter",
        model="vendor/good:free",
        latency_ms=2100,
        success=True,
    )
    AiUsage.objects.create(
        day=timezone.localdate(), provider="openrouter", requests=12, rate_limited=3
    )

    data = auth_client.get("/api/tutor/ai/").data

    assert data["automatic"]
    assert (data["model"], data["last_answer_ms"]) == ("vendor/good:free", 2100)
    assert (data["requests_today"], data["refused_today"], data["daily_limit"]) == (12, 3, 50)
    assert data["check"] is None


@pytest.mark.usefixtures("automatic_mode")
@patch("tutor.ai_status.httpx.get", side_effect=key_info)
@patch("tutor.ai_status.httpx.post")
def test_check_finds_a_free_model_that_answers(post, _get, auth_client):
    """Verify the check reads the free models again and keeps the one that answers."""
    post.side_effect = lambda url, json, headers, timeout: (
        refusal() if json["model"] == "vendor/good:free" else completion(json["model"])
    )

    data = auth_client.post("/api/tutor/ai/check/").data

    assert data["check"]["ok"]
    assert data["check"]["model"] == "other/new:free"
    assert data["model"] == "other/new:free"
    assert data["free_models"] == 2
    assert data["free_models_checked_at"]
    assert auth_client.get("/api/tutor/ai/").data["model"] == "other/new:free"


@pytest.mark.usefixtures("automatic_mode")
@patch("tutor.ai_status.httpx.get", side_effect=key_info)
@patch("tutor.ai_status.httpx.post", return_value=refusal())
def test_check_reports_when_no_free_model_answers(_post, _get, auth_client):
    """Verify the check says so when every free model refuses."""
    response = auth_client.post("/api/tutor/ai/check/")

    assert response.status_code == 200
    assert not response.data["check"]["ok"]
    assert response.data["check"]["model"] == ""
