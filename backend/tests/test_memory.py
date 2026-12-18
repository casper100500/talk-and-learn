"""Tests for Mira's memory: notes about earlier calls and weak points."""

from datetime import timedelta
from unittest.mock import patch

import httpx
import pytest
from django.utils import timezone

from practice.services import save_mistake
from tutor.memory import build_briefing
from tutor.models import Conversation, ConversationTurn
from tutor.services import Tutor
from tutor.views import TutorFinishView, complete_conversation

pytestmark = pytest.mark.django_db


def finished_call(user, language, memory, days_ago):
    """Create a call with a memory note that was completed `days_ago` days ago."""
    return Conversation.objects.create(
        user=user,
        language=language,
        memory=memory,
        completed_at=timezone.now() - timedelta(days=days_ago),
    )


def test_briefing_has_recent_notes_and_weak_points(user):
    """Verify the briefing has recent notes, newest first, and weak points of that language."""
    finished_call(user, "fr", "Talked about Chérie FM; listens in the morning.", 3)
    finished_call(user, "en", "Owns a Hyundai and a VW Transporter; sold a Renault.", 1)
    finished_call(user, "fr", "", 0)  # no note: not included
    save_mistake(user, "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?")
    save_mistake(user, "en", "She don't like coffee.", "She doesn't like coffee.")  # other language

    briefing = build_briefing(user, "fr")

    # newest first, any language
    assert briefing.index("Hyundai") < briefing.index("Chérie FM")
    assert '"Tu as passé ton journée ?" should be "Tu as passé ta journée ?"' in briefing
    assert "coffee" not in briefing


def test_no_briefing_for_a_new_learner(user):
    """Verify a new learner's briefing only says how to speak at their level."""
    # Only how to speak at the learner's level: nothing to remember yet.
    assert build_briefing(user, "en").startswith("The learner is intermediate")
    assert "remember" not in build_briefing(user, "en")


@patch("tutor.services.httpx.post")
def test_mira_gets_the_briefing_but_not_her_own_current_call(post, user):
    """Verify Mira gets the notes of earlier calls but not of the current call."""
    finished_call(user, "fr", "Loves fishing for pike.", 2)
    current = Conversation.objects.create(user=user, language="fr", memory="should not appear")
    ConversationTurn.objects.create(conversation=current, role="user", content="Salut !")
    post.return_value.json.return_value = {
        "message": {"content": "Salut ! Tu es allé à la pêche ?"}
    }

    Tutor().reply(current)

    system = post.call_args.kwargs["json"]["messages"][0]["content"]
    assert "Loves fishing for pike." in system
    assert "should not appear" not in system


@patch.object(TutorFinishView.tutor, "remember", return_value="Talked about radio shows.")
@patch.object(
    TutorFinishView.tutor,
    "feedback",
    return_value={"summary": "ok", "corrections": [], "reviewed": True},
)
def test_finished_call_keeps_a_memory_note(_feedback, _remember, user):
    """Verify a finished call stores its memory note."""
    call = Conversation.objects.create(user=user, language="fr")
    complete_conversation(call, TutorFinishView.tutor)
    call.refresh_from_db()
    assert call.memory == "Talked about radio shows."


@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_memory_note_is_empty_when_ollama_is_offline(_post, user):
    """Verify the memory note is empty when the model is offline."""
    call = Conversation.objects.create(user=user, language="fr")
    ConversationTurn.objects.create(conversation=call, role="user", content="J'aime la pêche.")
    assert Tutor().remember(call) == ""


def test_learner_can_see_and_forget_the_memory(auth_client, user):
    """Verify the learner can read the notes and weak points, and delete the notes."""
    finished_call(user, "fr", "Talked about Chérie FM.", 1)
    save_mistake(user, "fr", "Je suis 20 ans.", "J'ai 20 ans.")

    data = auth_client.get("/api/tutor/memory/?language=fr").data
    assert [note["memory"] for note in data["notes"]] == ["Talked about Chérie FM."]
    assert data["weak_points"][0]["better"] == "J'ai 20 ans."

    assert auth_client.delete("/api/tutor/memory/").data == {"forgotten": 1}
    assert auth_client.get("/api/tutor/memory/?language=fr").data["notes"] == []
