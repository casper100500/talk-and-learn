"""Tests for the end-of-call review that checks one learner line at a time."""

from unittest.mock import patch

import httpx
import pytest

from tutor.corrections import line_correction
from tutor.models import Conversation, ConversationTurn
from tutor.services import Tutor


@pytest.fixture
def conversation(user):
    """Create a French call with three learner lines."""
    conversation = Conversation.objects.create(user=user, language="fr")
    for line in ("Je suis allé au maison.", "Oui.", "J'écoute la radio Chérie FM."):
        ConversationTurn.objects.create(conversation=conversation, role="user", content=line)
    return conversation


@pytest.mark.django_db
def test_each_line_is_reviewed_and_corrections_are_double_checked(conversation):
    """Verify each long enough line is reviewed and every correction is double-checked."""
    answers = [
        '{"mistake": true, "better": "Je suis allé à la maison.", "explanation": "Maison is feminine: à la."}',
        '{"valid": true}',  # second opinion on the first correction
        # "Oui." is too short to review; the third line only gets punctuation changed.
        '{"mistake": true, "better": "J’écoute la radio « Chérie FM » !", "explanation": "Add quotes."}',
        "Nice chat about the radio.",
    ]
    with patch.object(Tutor, "_chat", side_effect=answers) as chat:
        feedback = Tutor().feedback(conversation)

    assert feedback["reviewed"]
    assert feedback["summary"] == "Nice chat about the radio."
    assert feedback["corrections"] == [
        {
            "original": "Je suis allé au maison.",
            "better": "Je suis allé à la maison.",
            "explanation": "Maison is feminine: à la.",
        }
    ]
    assert chat.call_count == 4


@pytest.mark.django_db
def test_correction_rejected_by_second_opinion_is_dropped(conversation):
    """Verify a correction rejected by the second opinion is dropped."""
    answers = [
        '{"mistake": true, "better": "Je suis allé à la maisson.", "explanation": "Use à la."}',
        '{"valid": false}',
        '{"mistake": false}',
        "Good effort.",
    ]
    with patch.object(Tutor, "_chat", side_effect=answers):
        feedback = Tutor().feedback(conversation)
    assert feedback["corrections"] == []
    assert feedback["reviewed"]


@pytest.mark.django_db
@patch("tutor.services.httpx.post")
def test_review_uses_the_review_model(post, conversation, settings):
    """Verify the review uses the review model, not the chat model."""
    settings.OLLAMA_MODEL = "chat-model"
    settings.OLLAMA_REVIEW_MODEL = "review-model"
    post.return_value.json.return_value = {"message": {"content": '{"mistake": false}'}}
    Tutor().feedback(conversation)
    assert {call.kwargs["json"]["model"] for call in post.call_args_list} == {"review-model"}


@pytest.mark.django_db
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_offline_review_is_marked_unreviewed(post, conversation):
    """Verify an offline review is marked as not reviewed and stops after the first line."""
    feedback = Tutor().feedback(conversation)
    assert not feedback["reviewed"]
    assert post.call_count == 2  # first line, then the summary; not every line


def test_line_correction_ignores_punctuation_only_changes():
    """Verify punctuation-only changes, rewrites and impossible fixes are not corrections."""
    assert (
        line_correction(
            "Oh, hyper marché !",
            {"mistake": True, "better": "Oh hyper marché.", "explanation": "x"},
        )
        is None
    )
    assert line_correction("Je vais bien.", {"mistake": False}) is None
    assert (
        line_correction(  # a rewrite, not a correction
            "Un fort, mesdables, je suis fort, mesdables.",
            {"mistake": True, "better": "Je suis fort, merci.", "explanation": "Rephrased."},
        )
        is None
    )
    assert (
        line_correction(
            "Je voudrais parler sur d'autres sujets.",
            {
                "mistake": True,
                "better": "Je voudrais parler de d'autres sujets.",
                "explanation": "sur -> de",
            },
        )
        is None
    )
    assert (
        line_correction(
            "Je vais bien.",
            {
                "mistake": True,
                "better": "Je vais très bien.",
                "explanation": "No mistake here.",
            },
        )
        is None
    )
    assert (
        line_correction(
            "Tu as passé ton journée ?",
            {
                "mistake": True,
                "better": "Tu as passé ta journée ?",
                "explanation": "Journée is feminine.",
            },
        )["better"]
        == "Tu as passé ta journée ?"
    )
