"""Tests for the practice API: saved mistakes, sessions and answers."""

from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model

from learning.models import Exercise, Lesson
from practice.models import Mistake, PracticeAttempt
from practice.services import record_call_mistakes, save_mistake
from tutor.models import Conversation
from tutor.views import TutorFinishView, complete_conversation

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def lesson_exercise():
    """Create one French lesson sentence."""
    lesson = Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
    return Exercise.objects.create(
        lesson=lesson,
        prompt="Je suis 20 ans.",
        expected_answer="J'ai 20 ans.",
        explanation="Age uses avoir.",
    )


def test_reviewed_call_corrections_become_mistakes_once(user):
    """Verify the corrections of a reviewed call are saved as mistakes only once."""
    call = Conversation.objects.create(
        user=user,
        language="fr",
        feedback={
            "reviewed": True,
            "corrections": [
                {
                    "original": "Tu as passé ton journée ?",
                    "better": "Tu as passé ta journée ?",
                    "explanation": "Journée is feminine.",
                },
            ],
        },
    )
    assert record_call_mistakes(call) == 1
    assert record_call_mistakes(call) == 0  # same mistake is stored once
    assert Mistake.objects.get().conversation == call


@patch("tutor.views.Tutor.feedback")
def test_finishing_a_call_saves_its_mistakes(feedback, user):
    """Verify finishing a call saves the mistakes from its review."""
    feedback.return_value = {
        "summary": "ok",
        "reviewed": True,
        "corrections": [
            {
                "original": "Je suis allé au maison.",
                "better": "Je suis allé à la maison.",
                "explanation": "à la",
            },
        ],
    }
    call = Conversation.objects.create(user=user, language="fr")

    complete_conversation(call, TutorFinishView.tutor)
    assert Mistake.objects.filter(user=user, language="fr").count() == 1


def test_session_puts_call_mistakes_first_then_lesson_sentences(auth_client, user, lesson_exercise):
    """Verify a session lists the learner's call mistakes first, then lesson sentences."""
    save_mistake(
        user,
        "fr",
        "Tu as passé ton journée ?",
        "Tu as passé ta journée ?",
        "Journée is feminine.",
    )
    save_mistake(user, "en", "She don't like coffee.", "She doesn't like coffee.")  # other language

    response = auth_client.get("/api/practice/session/?language=fr")

    assert response.status_code == 200
    exercises = response.data["exercises"]
    assert response.data["mistakes_saved"] == 1
    assert [item["source"] for item in exercises] == ["call", "lesson"]
    assert exercises[0]["better"] == "Tu as passé ta journée ?"
    assert exercises[0]["kind"] in ("gap", "order", "choose")
    assert exercises[1]["exercise_id"] == lesson_exercise.id


def test_unknown_language_is_rejected(auth_client):
    """Verify a session in an unknown language is rejected."""
    assert auth_client.get("/api/practice/session/?language=xx").status_code == 400


def test_answers_are_recorded_and_count_toward_mastery(auth_client, user):
    """Verify answers are recorded, count toward mastery and show in the progress."""
    mistake = save_mistake(user, "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?")
    for is_correct in (True, False, True):
        response = auth_client.post(
            "/api/practice/attempts/",
            {
                "language": "fr",
                "kind": "gap",
                "source": "call",
                "mistake_id": mistake.id,
                "prompt": "Tu as passé ____ journée ?",
                "answer": "ta" if is_correct else "ton",
                "expected": "ta",
                "is_correct": is_correct,
            },
            format="json",
        )
        assert response.status_code == 201
    mistake.refresh_from_db()
    assert (mistake.times_practised, mistake.times_correct) == (3, 2)
    assert mistake.mastered

    progress = auth_client.get("/api/progress/").data
    assert progress["sentences"]["answered"] == 3
    assert progress["mistakes"] == {"saved": 1, "mastered": 1}
    french = next(item for item in progress["languages"] if item["code"] == "fr")
    assert (french["sentences"], french["accuracy"], french["mistakes"]) == (3, 67, 1)


def test_wrong_correction_can_be_removed_by_its_owner_only(auth_client, user):
    """Verify a learner can delete only their own saved mistake."""
    mine = save_mistake(user, "fr", "Je suis allé.", "Je suis allée.")
    other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
    theirs = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
    assert auth_client.delete(f"/api/practice/mistakes/{theirs.id}/").status_code == 404
    assert auth_client.delete(f"/api/practice/mistakes/{mine.id}/").status_code == 204
    assert list(Mistake.objects.values_list("id", flat=True)) == [theirs.id]


def test_cannot_practise_someone_elses_mistake(auth_client):
    """Verify an answer to another learner's mistake does not change that mistake."""
    other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
    mistake = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
    auth_client.post(
        "/api/practice/attempts/",
        {
            "language": "fr",
            "kind": "choose",
            "source": "call",
            "mistake_id": mistake.id,
            "prompt": "Which sentence is correct?",
            "answer": "J'ai 20 ans.",
            "expected": "J'ai 20 ans.",
            "is_correct": True,
        },
        format="json",
    )
    mistake.refresh_from_db()
    assert mistake.times_practised == 0
    assert PracticeAttempt.objects.get().mistake is None
