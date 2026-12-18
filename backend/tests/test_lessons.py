"""Tests for lessons: listing, answer checking and the demo seed command."""

from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from learning.models import Exercise, Lesson


class LessonTests(APITestCase):
    """Tests for lessons, answer checking and the demo seed command."""

    def setUp(self):
        """Create a signed-in learner and one lesson with one exercise."""
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.lesson = Lesson.objects.create(title="Past simple", is_published=True)
        self.exercise = Exercise.objects.create(
            lesson=self.lesson,
            prompt="Correct: I go yesterday.",
            expected_answer="I went yesterday.",
            explanation="Use went.",
        )

    def test_answer_is_checked_and_saved(self):
        """Verify an answer is checked without its punctuation and saved as an attempt."""
        response = self.client.post(
            f"/api/lessons/{self.lesson.id}/answer/",
            {"exercise_id": self.exercise.id, "answer": "I went yesterday!"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_correct"])
        self.assertEqual(self.exercise.attempts.count(), 1)

    def test_lessons_can_be_filtered_by_language(self):
        """Verify the lesson list can be filtered by language."""
        Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
        response = self.client.get("/api/lessons/?language=fr")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([lesson["title"] for lesson in response.data], ["Corrige la phrase"])
        self.assertEqual(response.data[0]["language"], "fr")

    def test_typographic_apostrophe_counts_as_correct(self):
        """Verify a curly apostrophe is accepted in place of a straight one."""
        lesson = Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
        exercise = Exercise.objects.create(
            lesson=lesson, prompt="Je suis 20 ans.", expected_answer="J'ai 20 ans."
        )
        response = self.client.post(
            f"/api/lessons/{lesson.id}/answer/",
            {"exercise_id": exercise.id, "answer": "J’ai 20 ans"},
            format="json",
        )
        self.assertTrue(response.data["is_correct"])

    def test_seed_creates_a_correction_lesson_per_language(self):
        """Verify the seed command creates one lesson per language and is safe to run twice."""
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        for code in ("en", "fr"):
            lessons = Lesson.objects.filter(
                language=code, description__startswith="Each sentence has one mistake"
            )
            self.assertEqual(lessons.count(), 1)
            self.assertEqual(lessons.get().exercises.count(), 6)

    def test_seed_hides_lessons_of_a_removed_language(self):
        """Verify the seed command hides lessons of a language that is no longer offered."""
        old = Lesson.objects.create(title="Korrigiere den Satz", language="de", is_published=True)
        call_command("seed_demo", stdout=StringIO())
        old.refresh_from_db()
        self.assertFalse(old.is_published)
        self.assertEqual(self.client.get("/api/lessons/?language=de").data, [])
