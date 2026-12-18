"""Tests for the progress page: calls, answers, streak and languages."""

from datetime import date

import pytest
from django.utils import timezone

from learning.models import Attempt, Exercise, Lesson
from tutor.models import Conversation
from tutor.progress import streak_days


@pytest.mark.django_db
def test_progress_counts_finished_calls_and_sentence_answers(auth_client, user):
    """Verify progress counts finished calls and sentence answers, also per language."""
    now = timezone.now()
    Conversation.objects.create(
        user=user,
        language="fr",
        completed_at=now,
        score={"overall": 80, "label": "Great job"},
    )
    Conversation.objects.create(
        user=user, language="fr", completed_at=now, score={"overall": 60, "label": "Good"}
    )
    Conversation.objects.create(user=user, language="en")  # left without a review: not counted
    # A call in a language that is no longer offered stays stored but is not shown.
    Conversation.objects.create(user=user, language="de", completed_at=now, score={"overall": 10})
    lesson = Lesson.objects.create(title="Everyday mistakes", language="en", is_published=True)
    exercise = Exercise.objects.create(
        lesson=lesson,
        prompt="She don't like coffee.",
        expected_answer="She doesn't like coffee.",
    )
    Attempt.objects.create(
        user=user, exercise=exercise, answer="She doesn't like coffee.", is_correct=True
    )
    Attempt.objects.create(
        user=user, exercise=exercise, answer="She don't like coffee.", is_correct=False
    )

    response = auth_client.get("/api/progress/")

    assert response.status_code == 200
    data = response.data
    assert data["calls"]["completed"] == 2
    assert data["calls"]["average_score"] == 70
    assert data["calls"]["best_score"] == 80
    assert data["sentences"]["answered"] == 2
    assert data["sentences"]["accuracy"] == 50
    assert data["streak_days"] == 1
    by_code = {item["code"]: item for item in data["languages"]}
    assert by_code["fr"]["calls"] == 2
    assert by_code["en"]["sentences"] == 2
    assert by_code["en"]["average_score"] is None
    assert sorted(by_code) == ["en", "fr"]


@pytest.mark.django_db
def test_finished_call_review_can_be_reopened(auth_client, user):
    """Verify the review of a finished call can be opened again."""
    call = Conversation.objects.create(
        user=user, completed_at=timezone.now(), feedback={"summary": "Nice."}
    )
    response = auth_client.get(f"/api/tutor/conversations/{call.id}/")
    assert response.status_code == 200
    assert response.data["feedback"]["summary"] == "Nice."


@pytest.mark.django_db
def test_progress_requires_login(api_client):
    """Verify progress rejects anonymous requests."""
    assert api_client.get("/api/progress/").status_code == 401


def test_streak_counts_back_from_today_or_yesterday():
    """Verify the streak counts back from today or yesterday and ends after a missed day."""
    today = date(2026, 11, 22)
    assert streak_days({date(2026, 11, 20), date(2026, 11, 21), today}, today) == 3
    assert streak_days({date(2026, 11, 20), date(2026, 11, 21)}, today) == 2
    assert streak_days({date(2026, 11, 19)}, today) == 0


@pytest.mark.django_db
def test_one_language_counts_only_its_own_calls(auth_client, user):
    """Verify progress for one language counts only the calls in that language."""
    Conversation.objects.create(
        user=user, language="fr", completed_at=timezone.now(), score={"overall": 80}
    )
    Conversation.objects.create(
        user=user, language="en", completed_at=timezone.now(), score={"overall": 60}
    )
    french = auth_client.get("/api/progress/?language=fr").data
    assert (french["calls"]["completed"], french["calls"]["average_score"]) == (1, 80)
    assert [item["code"] for item in french["languages"]] == ["fr"]
    assert auth_client.get("/api/progress/").data["calls"]["completed"] == 2
