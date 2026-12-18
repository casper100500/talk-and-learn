"""Tests for automatic mode: the backend finds a free OpenRouter model that answers."""

import time
from unittest.mock import MagicMock, patch

import httpx
import pytest

from tutor.chat_models import default_chat_model, review_model
from tutor.llm import get_client, openrouter

pytestmark = pytest.mark.django_db

MESSAGES = [{"role": "user", "content": "Hello"}]
LISTED = ["vendor/good:free", "vendor/spare:free", "other/new:free"]


def model_list(*ids):
    """Build a fake answer of OpenRouter's model list."""
    response = MagicMock()
    response.json.return_value = {"data": [{"id": model_id} for model_id in ids]}
    return response


def completion(model):
    """Build a fake OpenRouter answer written by the given model."""
    response = MagicMock(status_code=200)
    response.json.return_value = {"model": model, "choices": [{"message": {"content": "Hi!"}}]}
    return response


def refusal(status=429):
    """Build a fake OpenRouter answer that refuses the request."""
    response = MagicMock(status_code=status)
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "refused", request=MagicMock(), response=response
    )
    return response


def answers(working):
    """Build a fake OpenRouter where only the models in `working` answer."""
    return lambda url, json, headers, timeout: (
        completion(json["model"]) if json["model"] in working else refusal()
    )


def asked(post):
    """Return the models that were asked, in order."""
    return [call.kwargs["json"]["model"] for call in post.call_args_list]


@pytest.fixture(autouse=True)
def automatic_mode(settings):
    """Switch to OpenRouter in automatic mode with two preferred models."""
    settings.LLM_PROVIDER = "openrouter"
    settings.OPENROUTER_API_KEY = "test-key"
    settings.OPENROUTER_URL = "https://openrouter.test/api/v1"
    settings.OPENROUTER_MODEL = "auto"
    settings.OPENROUTER_REVIEW_MODEL = "auto"
    settings.OPENROUTER_FALLBACK_MODELS = ["vendor/good:free", "vendor/spare:free"]


@patch("tutor.llm.openrouter.httpx.get")
def test_free_models_are_read_from_openrouter_once(get):
    """Verify only free chat models are kept, and the list is not asked for again."""
    get.return_value = model_list(
        "vendor/good:free", "vendor/paid", "openrouter/free", "~vendor/latest:free"
    )

    assert openrouter.free_models() == ["vendor/good:free"]
    assert openrouter.free_models() == ["vendor/good:free"]
    assert get.call_count == 1


@patch("tutor.llm.openrouter.httpx.get", side_effect=httpx.ConnectError("offline"))
def test_no_list_still_leaves_the_preferred_models(_get):
    """Verify the preferred models are tried when the list cannot be read."""
    assert openrouter.models_to_try(default_chat_model()) == [
        "vendor/good:free",
        "vendor/spare:free",
    ]


@patch("tutor.llm.openrouter.httpx.get", return_value=model_list(*LISTED))
@patch("tutor.llm.openrouter.httpx.post")
def test_chat_moves_on_to_any_free_model_that_answers(post, _get):
    """Verify a chat request reaches a listed free model when the preferred ones refuse."""
    post.side_effect = answers({"other/new:free"})

    first = get_client().chat(MESSAGES, timeout=20, model=default_chat_model())
    second = get_client().chat(MESSAGES, timeout=20, model=default_chat_model())

    assert (first.model, second.model) == ("other/new:free", "other/new:free")
    # The second request skips the two models that just refused.
    assert asked(post) == ["vendor/good:free", "vendor/spare:free", "other/new:free"] + [
        "other/new:free"
    ]


@patch("tutor.llm.openrouter.httpx.get", return_value=model_list(*LISTED))
@patch("tutor.llm.openrouter.httpx.post")
def test_review_uses_only_the_preferred_models(post, _get):
    """Verify the review is never written by a model outside the preferred list."""
    post.side_effect = answers({"other/new:free"})

    with pytest.raises(httpx.HTTPStatusError):
        get_client().chat(MESSAGES, timeout=20, model=review_model())

    assert asked(post) == ["vendor/good:free", "vendor/spare:free"]


@patch("tutor.llm.openrouter.httpx.get", return_value=model_list(*LISTED))
@patch("tutor.llm.openrouter.httpx.post")
def test_model_that_cannot_chat_is_skipped(post, _get):
    """Verify a model that rejects a plain chat request is passed over."""
    post.side_effect = lambda url, json, headers, timeout: (
        refusal(400) if json["model"] == "vendor/good:free" else completion(json["model"])
    )

    result = get_client().chat(MESSAGES, timeout=20, model=default_chat_model())

    assert result.model == "vendor/spare:free"


@patch("tutor.llm.openrouter.httpx.post")
def test_slow_model_is_given_up_after_the_time_limit(post, settings):
    """Verify the time limit covers the whole request, even when bytes keep arriving."""
    settings.OPENROUTER_MODEL = "vendor/slow"
    settings.OPENROUTER_FALLBACK_MODELS = []
    post.side_effect = lambda url, json, headers, timeout: time.sleep(3)

    started = time.monotonic()
    with pytest.raises(httpx.TimeoutException):
        get_client().chat(MESSAGES, timeout=1, model="vendor/slow")

    assert time.monotonic() - started < 2
