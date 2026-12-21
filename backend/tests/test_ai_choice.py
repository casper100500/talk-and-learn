"""Tests for each learner's own AI provider, and for calls without corrections."""

import threading
from contextvars import copy_context

import pytest

from tutor.llm import get_client
from tutor.llm.choice import provider, provider_for, using
from tutor.prompts import closing_instruction, system_prompt


@pytest.fixture(autouse=True)
def keys(settings):
    """Give the server both keys, with OpenAI as its default."""
    settings.LLM_PROVIDER = "openai"
    settings.OPENAI_API_KEY = "test"
    settings.OPENROUTER_API_KEY = "test"


def test_the_owner_decides_who_may_use_which_ai(user):
    """Verify a new learner gets a free provider until the owner ticks OpenAI."""
    assert provider_for(user) == "openrouter"
    user.may_use_openai = True
    assert provider_for(user) == "openai"
    user.ai_provider = "ollama"
    assert provider_for(user) == "ollama"
    user.may_use_ollama = False  # unticked later: the saved choice no longer counts
    assert provider_for(user) == "openai"


def test_without_any_key_the_local_model_answers(user, settings):
    """Verify a missing key never leaves the learner without a provider."""
    settings.OPENAI_API_KEY = settings.OPENROUTER_API_KEY = ""
    assert provider_for(user) == "ollama"


def test_choice_reaches_worker_threads_and_ends_with_the_request():
    """Verify threads started for a request use its provider, and later code does not."""
    seen = []
    with using("ollama"):
        thread = threading.Thread(
            target=copy_context().run, args=(lambda: seen.append(get_client().provider),)
        )
        thread.start()
        thread.join()
    assert seen == ["ollama"]
    assert provider() == "openai"


def test_learner_chooses_the_provider_in_settings(auth_client, user, monkeypatch):
    """Verify the choice is saved and used, and OpenAI is refused without permission."""
    refused = auth_client.patch("/api/auth/me/", {"ai_provider": "openai"}, format="json")
    assert refused.status_code == 400
    saved = auth_client.patch("/api/auth/me/", {"ai_provider": "ollama"}, format="json")
    assert saved.data["ai_provider"] == "ollama"

    monkeypatch.setattr("tutor.ai_status.ollama_ready", lambda: False)
    status = auth_client.get("/api/tutor/ai/").data
    assert status["provider"] == "ollama"
    assert status["spending"] is None
    assert status["options"] == [
        {"provider": "openrouter", "ready": True},
        {"provider": "ollama", "ready": False},  # not running here
    ]
    assert provider() == "openai"  # the choice ended with the request


def test_corrections_during_the_call_can_be_switched_off(auth_client, user):
    """Verify the switch is saved and changes what Mira is told."""
    saved = auth_client.patch("/api/auth/me/", {"correct_during_call": False}, format="json")
    assert saved.data["correct_during_call"] is False
    assert "never correct them" in system_prompt("French", correct=False)
    assert "never correct them" not in system_prompt("French")
    assert "main mistakes" not in closing_instruction("French", correct=False)
