"""Tests for the end-of-call review that checks the whole call in one request."""

import json
from unittest.mock import patch

import httpx
import pytest

from tutor.corrections import call_corrections
from tutor.models import Conversation
from tutor.services import Tutor


@pytest.fixture(autouse=True)
def openrouter_settings(settings):
    """Switch the provider to OpenRouter with a test key and a review model."""
    settings.LLM_PROVIDER = "openrouter"
    settings.OPENROUTER_API_KEY = "test-key"
    settings.OPENROUTER_REVIEW_MODEL = "vendor/review"


@pytest.fixture
def call(user):
    """Create a French call with two learner lines and Mira's answers."""
    call = Conversation.objects.create(user=user, language="fr")
    call.turns.create(role="assistant", content="Tu jouais à quoi ?")
    call.turns.create(role="user", content="Je le fais quand j'ai été petit.")
    call.turns.create(role="assistant", content="On dit plutôt : je le faisais. Et maintenant ?")
    call.turns.create(role="user", content="Je voudrais parler sur Mario.")
    return call


def answer(messages, **kwargs):
    """Play the model: answer the review, the double-check and the summary requests."""
    system = messages[0]["content"]
    if "double-checking" in system:
        return json.dumps({"invalid": [2]})
    if "reviewing what a learner said" in system:
        return json.dumps(
            {
                "corrections": [
                    {
                        "line": 1,
                        "better": "Je le faisais quand j'étais petit.",
                        "mistakes": [
                            {
                                "wrong": "je le fais",
                                "right": "je le faisais",
                                "why": "Past habit.",
                                "category": "Verb tense",
                            },
                            {
                                "wrong": "j'ai été",
                                "right": "j'étais",
                                "why": "Past state.",
                                "category": "Tenses?",
                            },
                        ],
                    },
                    {
                        "line": 2,
                        "better": "Je voudrais parler de Mario.",
                        "mistakes": [
                            {
                                "wrong": "sur",
                                "right": "de",
                                "why": "parler de.",
                                "category": "Prepositions",
                            },
                        ],
                    },
                ]
            }
        )
    if "like a chat title" in system:
        return json.dumps({"summary": "Belle discussion sur les jeux.", "title": "Les jeux vidéo"})
    return "Well done."


@pytest.mark.django_db
def test_all_mistakes_of_a_line_are_kept_and_rejected_ones_dropped(call):
    """Verify all mistakes of a line are kept and a rejected correction is dropped."""
    with patch.object(Tutor, "_chat", side_effect=answer) as chat:
        feedback = Tutor().feedback(call)
    assert feedback["reviewed"]
    assert [c["better"] for c in feedback["corrections"]] == ["Je le faisais quand j'étais petit."]
    assert "je le fais → je le faisais" in feedback["corrections"][0]["explanation"]
    assert "j'ai été → j'étais" in feedback["corrections"][0]["explanation"]
    # Categories group the review screen; an unknown one becomes "Other".
    assert [m["category"] for m in feedback["corrections"][0]["mistakes"]] == [
        "Verb tense",
        "Other",
    ]
    assert feedback["title"] == "Les jeux vidéo"
    assert feedback["summary"] == "Belle discussion sur les jeux."
    review_call = next(c for c in chat.call_args_list if "reviewing" in c.args[0][0]["content"])
    assert review_call.kwargs["reasoning"] == "medium"
    assert "tutor had said: Tu jouais à quoi ?" in review_call.args[0][1]["content"]
    # Mira's in-call correction comes right after the line it corrects.
    assert (
        "(tutor answered: On dit plutôt : je le faisais. Et maintenant ?)"
        in review_call.args[0][1]["content"]
    )


@pytest.mark.django_db
def test_a_check_without_a_clear_rejection_keeps_the_review(call):
    """Verify a double-check answer in the wrong shape rejects nothing."""

    def unclear_check(messages, **kwargs):
        if "double-checking" in messages[0]["content"]:
            return json.dumps({"valid": [1]})  # wrong shape: nothing is rejected
        return answer(messages, **kwargs)

    with patch.object(Tutor, "_chat", side_effect=unclear_check):
        feedback = Tutor().feedback(call)
    assert len(feedback["corrections"]) == 2


@pytest.mark.django_db
def test_a_failed_review_is_not_shown_as_no_mistakes(call):
    """Verify a failed review is retried once and never shown as 'no mistakes'."""

    def busy(messages, **kwargs):
        if "reviewing" in messages[0]["content"]:
            raise httpx.ConnectError("busy")
        return "Well done."

    with patch.object(Tutor, "_chat", side_effect=busy) as chat:
        feedback = Tutor().feedback(call)
    assert not feedback["reviewed"]
    # retried once
    assert sum("reviewing" in c.args[0][0]["content"] for c in chat.call_args_list) == 2


def test_corrections_must_point_at_a_real_line_and_change_it():
    """Verify corrections must point at a real line and really change it."""
    lines = ["Je vais au maison.", "Oui."]
    data = {
        "corrections": [
            {"line": 7, "better": "x", "mistakes": []},
            {"line": 2, "better": "oui", "mistakes": []},
            {
                "line": 1,
                "better": "Je vais à la maison.",
                "mistakes": [{"wrong": "au", "right": "à la", "why": "maison is feminine."}],
            },
        ]
    }
    assert call_corrections(lines, data) == [
        {
            "original": "Je vais au maison.",
            "better": "Je vais à la maison.",
            "explanation": "au → à la: maison is feminine.",
            "mistakes": [
                {
                    "wrong": "au",
                    "right": "à la",
                    "why": "maison is feminine.",
                    "category": "Other",
                }
            ],
        }
    ]


@pytest.mark.django_db
def test_openai_corrections_are_not_checked_again(call, settings):
    """Verify every OpenAI correction is kept: its second check rejected good ones."""
    settings.LLM_PROVIDER = "openai"
    with patch.object(Tutor, "_chat", side_effect=answer) as chat:
        feedback = Tutor().feedback(call)
    assert len(feedback["corrections"]) == 2
    assert not any("double-checking" in c.args[0][0]["content"] for c in chat.call_args_list)
