"""Tests for the short spoken review Mira offers during a call."""

import pytest
from django.contrib.auth import get_user_model

from tutor.models import Conversation
from tutor.prompts import mira_life
from tutor.services import Tutor


def _request(said):
    """Return the system messages Mira gets after the learner has said `said` lines."""
    user = get_user_model().objects.create_user(f"spoken{said}@example.com", "StrongPass123!")
    conversation = Conversation.objects.create(user=user, language="fr")
    for n in range(said):
        conversation.turns.create(role="assistant", content=f"Question {n} ?")
        conversation.turns.create(role="user", content=f"Réponse {n}.")
    return [
        m["content"]
        for m in Tutor()._reply_request(conversation, "chat")["messages"]
        if m["role"] == "system"
    ]


@pytest.mark.django_db
def test_offer_after_five_messages_then_review_on_the_next():
    """Verify the offer comes with the fifth message and the review with the next one."""
    assert not any("short review" in m for m in _request(4))
    assert any("would like a short review" in m for m in _request(5))
    assert any("You just offered the learner a short review" in m for m in _request(6))
    assert not any("short review" in m for m in _request(7))


@pytest.mark.django_db
def test_offer_comes_back_every_six_replies():
    """Verify the offer comes back every six replies."""
    assert any("would like a short review" in m for m in _request(11))
    assert any("You just offered the learner a short review" in m for m in _request(12))
    assert not any("short review" in m for m in _request(13))


def test_mira_life_is_the_same_for_the_whole_call():
    """Verify Mira's life details stay the same within a call and differ between calls."""
    assert mira_life(42) == mira_life(42)
    assert mira_life(42) != mira_life(43)
