"""Tests for the OpenAI provider, with the OpenAI API replaced by fakes."""

import time
from unittest.mock import MagicMock, patch

import httpx
import pytest

from tutor.chat_models import default_chat_model, fits_provider, review_model
from tutor.llm import get_client
from tutor.models import AiUsage

pytestmark = pytest.mark.django_db

MESSAGES = [{"role": "user", "content": "Hello"}]


def completion(content="Hi!", model="chat-model-2026"):
    """Build a fake OpenAI answer."""
    response = MagicMock(status_code=200)
    response.json.return_value = {
        "model": model,
        "choices": [{"message": {"content": content}}],
    }
    return response


@pytest.fixture(autouse=True)
def openai_settings(settings):
    """Switch the provider to OpenAI with a test key and test model names."""
    settings.LLM_PROVIDER = "openai"
    settings.OPENAI_API_KEY = "test-key"
    settings.OPENAI_URL = "https://openai.test/v1"
    settings.OPENAI_MODEL = "chat-model"
    settings.OPENAI_REVIEW_MODEL = "review-model"
    settings.OPENAI_REASONING_EFFORT = ""


def test_models_come_from_the_settings():
    """Verify the chat and the review use the configured OpenAI models."""
    assert default_chat_model() == "chat-model"
    assert review_model() == "review-model"


def test_model_of_another_provider_is_not_reused():
    """Verify a model name saved by an Ollama or OpenRouter call is not sent to OpenAI."""
    assert fits_provider("chat-model")
    assert not fits_provider("qwen2.5:7b")
    assert not fits_provider("vendor/model:free")


@patch("tutor.llm.base.httpx.post")
def test_request_is_sent_with_the_key_and_counted(post):
    """Verify the request format, the returned model name and the usage counter."""
    post.return_value = completion()

    result = get_client().chat(MESSAGES, timeout=20, model="chat-model", json_format=True)

    assert (result.content, result.provider, result.model) == ("Hi!", "openai", "chat-model-2026")
    assert post.call_args.args[0] == "https://openai.test/v1/chat/completions"
    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer test-key"}
    assert post.call_args.kwargs["json"] == {
        "model": "chat-model",
        "messages": MESSAGES,
        "response_format": {"type": "json_object"},
    }
    assert AiUsage.objects.get(provider="openai").requests == 1


@patch("tutor.llm.base.httpx.post")
def test_missing_key_sends_no_request(post, settings):
    """Verify nothing is sent to OpenAI without a key."""
    settings.OPENAI_API_KEY = ""

    with pytest.raises(ValueError):
        get_client().chat(MESSAGES, timeout=20, model="chat-model")

    post.assert_not_called()


@patch("tutor.llm.base.httpx.post")
def test_reasoning_effort_is_sent_only_when_configured(post, settings):
    """Verify the optional thinking setting reaches the request."""
    settings.OPENAI_REASONING_EFFORT = "low"
    post.return_value = completion()

    get_client().chat(MESSAGES, timeout=20, model="chat-model")

    assert post.call_args.kwargs["json"]["reasoning_effort"] == "low"


@patch("tutor.llm.base.httpx.post")
def test_empty_answer_is_an_error(post):
    """Verify an answer without text is not passed on as a reply."""
    post.return_value = completion(content="  ")

    with pytest.raises(ValueError):
        get_client().chat(MESSAGES, timeout=20, model="chat-model")


@patch("tutor.llm.base.httpx.post")
def test_slow_answer_is_given_up_after_the_time_limit(post):
    """Verify the time limit covers the whole request."""
    post.side_effect = lambda url, **kwargs: time.sleep(3)

    started = time.monotonic()
    with pytest.raises(httpx.TimeoutException):
        get_client().chat(MESSAGES, timeout=1, model="chat-model")

    assert time.monotonic() - started < 2


def test_status_card_names_openai(auth_client, openai_user):
    """Verify Settings shows OpenAI with its model, a request counter and no daily limit."""
    data = auth_client.get("/api/tutor/ai/").data

    assert (data["provider"], data["automatic"], data["model"]) == ("openai", False, "chat-model")
    assert data["requests_today"] == 0
    assert data["daily_limit"] is None
    assert data["free_models"] is None


def test_a_streamed_answer_comes_in_pieces_and_is_paid(settings):
    """Verify the pieces are passed on as they arrive and the token counts give the price."""
    from tutor.llm.openai import OpenAIClient
    from tutor.models import PaidRequest

    settings.OPENAI_PRICES = {
        "chat-model": {"input": "1", "cached": "0.5", "cache_write": "1.25", "output": "2"}
    }
    lines = [
        'data: {"choices": [{"delta": {"role": "assistant", "content": ""}}]}',
        "",
        'data: {"choices": [{"delta": {"content": "Hi "}}]}',
        'data: {"choices": [{"delta": {"content": "there!"}}]}',
        'data: {"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 10}}',
        "data: [DONE]",
    ]
    stream = MagicMock()
    stream.__enter__.return_value = MagicMock(status_code=200, iter_lines=lambda: iter(lines))
    with patch("tutor.llm.openai.httpx.stream", return_value=stream) as post:
        pieces = list(OpenAIClient().chat_stream(MESSAGES, timeout=30, model="chat-model"))

    assert pieces == ["Hi ", "there!"]
    assert post.call_args.kwargs["json"]["stream"] is True
    paid = PaidRequest.objects.get()
    assert (paid.input_tokens, paid.output_tokens, paid.purpose) == (100, 10, "chat")
    assert AiUsage.objects.get().requests == 1
