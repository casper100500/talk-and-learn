"""Tests for the progress page: calls, answers, streak and languages."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from learning.models import Attempt, Exercise, Lesson
from tutor.models import Conversation
from tutor.progress import streak_days


class ProgressTests(APITestCase):
    """Tests for the data of the progress page."""

    def setUp(self):
        """Create a signed-in learner."""
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_progress_counts_finished_calls_and_sentence_answers(self):
        """Verify progress counts finished calls and sentence answers, also per language."""
        now = timezone.now()
        Conversation.objects.create(
            user=self.user,
            language="fr",
            completed_at=now,
            score={"overall": 80, "label": "Great job"},
        )
        Conversation.objects.create(
            user=self.user, language="fr", completed_at=now, score={"overall": 60, "label": "Good"}
        )
        Conversation.objects.create(
            user=self.user, language="en"
        )  # left without a review: not counted
        # A call in a language that is no longer offered stays stored but is not shown.
        Conversation.objects.create(
            user=self.user, language="de", completed_at=now, score={"overall": 10}
        )
        lesson = Lesson.objects.create(title="Everyday mistakes", language="en", is_published=True)
        exercise = Exercise.objects.create(
            lesson=lesson,
            prompt="She don't like coffee.",
            expected_answer="She doesn't like coffee.",
        )
        Attempt.objects.create(
            user=self.user, exercise=exercise, answer="She doesn't like coffee.", is_correct=True
        )
        Attempt.objects.create(
            user=self.user, exercise=exercise, answer="She don't like coffee.", is_correct=False
        )

        response = self.client.get("/api/progress/")

        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["calls"]["completed"], 2)
        self.assertEqual(data["calls"]["average_score"], 70)
        self.assertEqual(data["calls"]["best_score"], 80)
        self.assertEqual(data["sentences"]["answered"], 2)
        self.assertEqual(data["sentences"]["accuracy"], 50)
        self.assertEqual(data["streak_days"], 1)
        by_code = {item["code"]: item for item in data["languages"]}
        self.assertEqual(by_code["fr"]["calls"], 2)
        self.assertEqual(by_code["en"]["sentences"], 2)
        self.assertIsNone(by_code["en"]["average_score"])
        self.assertEqual(sorted(by_code), ["en", "fr"])

    def test_finished_call_review_can_be_reopened(self):
        """Verify the review of a finished call can be opened again."""
        call = Conversation.objects.create(
            user=self.user, completed_at=timezone.now(), feedback={"summary": "Nice."}
        )
        response = self.client.get(f"/api/tutor/conversations/{call.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["feedback"]["summary"], "Nice.")

    def test_progress_requires_login(self):
        """Verify progress rejects anonymous requests."""
        self.client.credentials()
        self.assertEqual(self.client.get("/api/progress/").status_code, 401)


class StreakTests(SimpleTestCase):
    """Tests for the daily streak."""

    def test_streak_counts_back_from_today_or_yesterday(self):
        """Verify the streak counts back from today or yesterday and ends after a missed day."""
        today = date(2026, 11, 22)
        self.assertEqual(streak_days({date(2026, 11, 20), date(2026, 11, 21), today}, today), 3)
        self.assertEqual(streak_days({date(2026, 11, 20), date(2026, 11, 21)}, today), 2)
        self.assertEqual(streak_days({date(2026, 11, 19)}, today), 0)


class ProgressPerLanguageTests(APITestCase):
    """Tests for progress filtered by language."""

    def test_one_language_counts_only_its_own_calls(self):
        """Verify progress for one language counts only the calls in that language."""
        from django.utils import timezone

        user = get_user_model().objects.create_user("split@example.com", "StrongPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=user).key}")
        Conversation.objects.create(
            user=user, language="fr", completed_at=timezone.now(), score={"overall": 80}
        )
        Conversation.objects.create(
            user=user, language="en", completed_at=timezone.now(), score={"overall": 60}
        )
        french = self.client.get("/api/progress/?language=fr").data
        self.assertEqual((french["calls"]["completed"], french["calls"]["average_score"]), (1, 80))
        self.assertEqual([item["code"] for item in french["languages"]], ["fr"])
        self.assertEqual(self.client.get("/api/progress/").data["calls"]["completed"], 2)
