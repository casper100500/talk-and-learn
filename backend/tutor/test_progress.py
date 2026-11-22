from datetime import date

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from learning.models import Attempt, Exercise, Lesson

from .models import Conversation
from .progress import streak_days


class ProgressTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_progress_counts_finished_calls_and_sentence_answers(self):
        now = timezone.now()
        Conversation.objects.create(user=self.user, language="fr", completed_at=now, score={"overall": 80, "label": "Great job"})
        Conversation.objects.create(user=self.user, language="fr", completed_at=now, score={"overall": 60, "label": "Good"})
        Conversation.objects.create(user=self.user, language="de")  # left without a review: not counted
        lesson = Lesson.objects.create(title="Korrigiere den Satz", language="de", is_published=True)
        exercise = Exercise.objects.create(lesson=lesson, prompt="Ich fahre mit der Bus.", expected_answer="Ich fahre mit dem Bus.")
        Attempt.objects.create(user=self.user, exercise=exercise, answer="Ich fahre mit dem Bus.", is_correct=True)
        Attempt.objects.create(user=self.user, exercise=exercise, answer="Ich fahre mit den Bus.", is_correct=False)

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
        self.assertEqual(by_code["de"]["sentences"], 2)
        self.assertIsNone(by_code["en"]["average_score"])

    def test_finished_call_review_can_be_reopened(self):
        call = Conversation.objects.create(user=self.user, completed_at=timezone.now(), feedback={"summary": "Nice."})
        response = self.client.get(f"/api/tutor/conversations/{call.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["feedback"]["summary"], "Nice.")

    def test_progress_requires_login(self):
        self.client.credentials()
        self.assertEqual(self.client.get("/api/progress/").status_code, 401)


class StreakTests(SimpleTestCase):
    def test_streak_counts_back_from_today_or_yesterday(self):
        today = date(2026, 11, 22)
        self.assertEqual(streak_days({date(2026, 11, 20), date(2026, 11, 21), today}, today), 3)
        self.assertEqual(streak_days({date(2026, 11, 20), date(2026, 11, 21)}, today), 2)
        self.assertEqual(streak_days({date(2026, 11, 19)}, today), 0)
