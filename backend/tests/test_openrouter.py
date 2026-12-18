"""Tests for the OpenRouter provider."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from tutor.chat_models import chat_models
from tutor.llm import openrouter
from tutor.models import Conversation
from tutor.services import Tutor, chat_model_for

pytestmark = pytest.mark.django_db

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


def busy(status=429):
    """Build a fake OpenRouter answer that says the model is busy."""
    response = MagicMock(status_code=status)
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "busy", request=MagicMock(), response=response
    )
    return response


@pytest.fixture(autouse=True)
def openrouter_settings(settings):
    """Switch the provider to OpenRouter with test models and a test key."""
    for name, value in OPENROUTER.items():
        setattr(settings, name, value)
    openrouter._busy_until.clear()


@pytest.fixture
def conversation(user):
    """Create an English call with one learner line."""
    conversation = Conversation.objects.create(user=user, language="en")
    conversation.turns.create(role="user", content="Hello Mira")
    return conversation


@patch("tutor.services.httpx.post", return_value=completion("Hi! How are you?"))
def test_reply_goes_through_openrouter(post, conversation):
    """Verify a reply is requested from OpenRouter with the key and the picked model."""
    reply = Tutor().reply(conversation)
    assert reply.success
    assert (reply.provider, reply.model, reply.content) == (
        "openrouter",
        "vendor/chat",
        "Hi! How are you?",
    )
    url = post.call_args.args[0]
    assert url == "https://openrouter.test/api/v1/chat/completions"
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer test-key"
    payload = post.call_args.kwargs["json"]
    assert payload["model"] == "vendor/chat"
    assert "models" not in payload
    assert post.call_count == 1
    assert payload["reasoning"] == {"effort": "minimal", "exclude": True}


@patch("tutor.services.httpx.post")
def test_busy_model_is_replaced_by_the_fallback_at_once(post, conversation):
    """Verify a busy model is followed by the fallback model, and is skipped next time."""
    post.side_effect = lambda url, json, headers, timeout: (
        busy() if json["model"] == "vendor/chat" else completion("Hello!")
    )

    first = Tutor().reply(conversation)
    second = Tutor().reply(conversation)

    assert (first.success, first.content) == (True, "Hello!")
    assert second.content == "Hello!"
    asked = [call.kwargs["json"]["model"] for call in post.call_args_list]
    assert asked == ["vendor/chat", "vendor/spare", "vendor/spare"]


@patch("tutor.services.httpx.post", return_value=busy(401))
def test_wrong_key_is_not_tried_on_every_model(post, conversation):
    """Verify a rejected key gives the fallback reply after one request."""
    reply = Tutor().reply(conversation)

    assert reply.provider == "fallback"
    assert post.call_count == 1


@patch("tutor.services.httpx.post", return_value=completion('```json\n{"end": true}\n```'))
def test_json_answers_are_parsed(post, conversation):
    """Verify a JSON answer wrapped in a code fence is still parsed."""
    decision = Tutor().wants_to_end(conversation, "bye")
    assert decision.end
    assert post.call_args.kwargs["json"]["response_format"] == {"type": "json_object"}


@patch("tutor.services.httpx.post")
def test_missing_key_falls_back_without_a_request(post, conversation, settings):
    """Verify a missing key gives the fallback reply without sending a request."""
    settings.OPENROUTER_API_KEY = ""
    reply = Tutor().reply(conversation)
    assert reply.provider == "fallback"
    post.assert_not_called()


def test_local_model_pick_is_replaced_by_the_openrouter_default(conversation):
    """Verify a local model picked earlier is replaced by the OpenRouter default."""
    conversation.chat_model = "gemma3:4b"
    assert chat_model_for(conversation) == "vendor/chat"
    conversation.chat_model = "vendor/other"
    assert chat_model_for(conversation) == "vendor/other"


@pytest.mark.usefixtures("conversation")
def test_configured_models_are_offered():
    """Verify the configured OpenRouter models are offered for a call."""
    assert [m["name"] for m in chat_models()] == ["vendor/chat", "vendor/other"]


@patch("tutor.services.httpx.post")
def test_end_check_and_reply_are_asked_together(post, conversation):
    """Verify the end-of-call check and the reply are requested together."""

    def openrouter(url, json, headers, timeout):
        return completion('{"end": false}' if "response_format" in json else "Ça va bien, et toi ?")

    post.side_effect = openrouter
    decision, reply = Tutor().respond(conversation, "Ça va ?")
    assert not decision.end
    assert (reply.provider, reply.content) == ("openrouter", "Ça va bien, et toi ?")
    assert post.call_count == 2


@patch("tutor.services.httpx.post")
def test_no_chat_reply_is_kept_when_the_learner_leaves(post, conversation):
    """Verify the chat reply is dropped when the learner is leaving."""
    post.side_effect = lambda url, json, headers, timeout: completion(
        '{"end": true}' if "response_format" in json else "Bonne idée !"
    )
    decision, reply = Tutor().respond(conversation, "Au revoir !")
    assert decision.end
    assert reply is None
