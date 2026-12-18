"""Tests for lessons: listing, answer checking and the demo seed command."""

from io import StringIO

import pytest
from django.core.management import call_command

from learning.models import Exercise, Lesson

pytestmark = pytest.mark.django_db


@pytest.fixture
def lesson():
    """Create one published lesson."""
    return Lesson.objects.create(title="Past simple", is_published=True)


@pytest.fixture
def exercise(lesson):
    """Create one exercise in the lesson."""
    return Exercise.objects.create(
        lesson=lesson,
        prompt="Correct: I go yesterday.",
        expected_answer="I went yesterday.",
        explanation="Use went.",
    )


def test_answer_is_checked_and_saved(auth_client, lesson, exercise):
    """Verify an answer is checked without its punctuation and saved as an attempt."""
    response = auth_client.post(
        f"/api/lessons/{lesson.id}/answer/",
        {"exercise_id": exercise.id, "answer": "I went yesterday!"},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["is_correct"]
    assert exercise.attempts.count() == 1


@pytest.mark.usefixtures("exercise")
def test_lessons_can_be_filtered_by_language(auth_client):
    """Verify the lesson list can be filtered by language."""
    Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
    response = auth_client.get("/api/lessons/?language=fr")
    assert response.status_code == 200
    assert [lesson["title"] for lesson in response.data] == ["Corrige la phrase"]
    assert response.data[0]["language"] == "fr"


@pytest.mark.usefixtures("exercise")
def test_typographic_apostrophe_counts_as_correct(auth_client):
    """Verify a curly apostrophe is accepted in place of a straight one."""
    lesson = Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
    exercise = Exercise.objects.create(
        lesson=lesson, prompt="Je suis 20 ans.", expected_answer="J'ai 20 ans."
    )
    response = auth_client.post(
        f"/api/lessons/{lesson.id}/answer/",
        {"exercise_id": exercise.id, "answer": "J’ai 20 ans"},
        format="json",
    )
    assert response.data["is_correct"]


@pytest.mark.usefixtures("user", "exercise")
def test_seed_creates_a_correction_lesson_per_language():
    """Verify the seed command creates one lesson per language and is safe to run twice."""
    call_command("seed_demo", stdout=StringIO())
    call_command("seed_demo", stdout=StringIO())
    for code in ("en", "fr"):
        lessons = Lesson.objects.filter(
            language=code, description__startswith="Each sentence has one mistake"
        )
        assert lessons.count() == 1
        assert lessons.get().exercises.count() == 6


@pytest.mark.usefixtures("exercise")
def test_seed_hides_lessons_of_a_removed_language(auth_client):
    """Verify the seed command hides lessons of a language that is no longer offered."""
    old = Lesson.objects.create(title="Korrigiere den Satz", language="de", is_published=True)
    call_command("seed_demo", stdout=StringIO())
    old.refresh_from_db()
    assert not old.is_published
    assert auth_client.get("/api/lessons/?language=de").data == []
