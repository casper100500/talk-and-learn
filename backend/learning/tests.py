from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Exercise, Lesson


class LessonTests(APITestCase):
    def setUp(self):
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
        response = self.client.post(
            f"/api/lessons/{self.lesson.id}/answer/",
            {"exercise_id": self.exercise.id, "answer": "I went yesterday!"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_correct"])
        self.assertEqual(self.exercise.attempts.count(), 1)

