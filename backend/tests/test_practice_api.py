"""Tests for the practice API: saved mistakes, sessions and answers."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from learning.models import Exercise, Lesson
from practice.models import Mistake, PracticeAttempt
from practice.services import record_call_mistakes, save_mistake
from tutor.models import Conversation
from tutor.views import complete_conversation


class PracticeApiTests(APITestCase):
    """Tests for saved mistakes and the practice API."""

    def setUp(self):
        """Create a signed-in learner and one French lesson sentence."""
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        lesson = Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
        self.lesson_exercise = Exercise.objects.create(
            lesson=lesson,
            prompt="Je suis 20 ans.",
            expected_answer="J'ai 20 ans.",
            explanation="Age uses avoir.",
        )

    def test_reviewed_call_corrections_become_mistakes_once(self):
        """Verify the corrections of a reviewed call are saved as mistakes only once."""
        call = Conversation.objects.create(
            user=self.user,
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
        self.assertEqual(record_call_mistakes(call), 1)
        self.assertEqual(record_call_mistakes(call), 0)  # same mistake is stored once
        self.assertEqual(Mistake.objects.get().conversation, call)

    @patch("tutor.views.Tutor.feedback")
    def test_finishing_a_call_saves_its_mistakes(self, feedback):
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
        call = Conversation.objects.create(user=self.user, language="fr")
        from tutor.views import TutorFinishView

        complete_conversation(call, TutorFinishView.tutor)
        self.assertEqual(Mistake.objects.filter(user=self.user, language="fr").count(), 1)

    def test_session_puts_call_mistakes_first_then_lesson_sentences(self):
        """Verify a session lists the learner's call mistakes first, then lesson sentences."""
        save_mistake(
            self.user,
            "fr",
            "Tu as passé ton journée ?",
            "Tu as passé ta journée ?",
            "Journée is feminine.",
        )
        save_mistake(
            self.user, "en", "She don't like coffee.", "She doesn't like coffee."
        )  # other language

        response = self.client.get("/api/practice/session/?language=fr")

        self.assertEqual(response.status_code, 200)
        exercises = response.data["exercises"]
        self.assertEqual(response.data["mistakes_saved"], 1)
        self.assertEqual([item["source"] for item in exercises], ["call", "lesson"])
        self.assertEqual(exercises[0]["better"], "Tu as passé ta journée ?")
        self.assertIn(exercises[0]["kind"], ("gap", "order", "choose"))
        self.assertEqual(exercises[1]["exercise_id"], self.lesson_exercise.id)

    def test_unknown_language_is_rejected(self):
        """Verify a session in an unknown language is rejected."""
        self.assertEqual(self.client.get("/api/practice/session/?language=xx").status_code, 400)

    def test_answers_are_recorded_and_count_toward_mastery(self):
        """Verify answers are recorded, count toward mastery and show in the progress."""
        mistake = save_mistake(
            self.user, "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?"
        )
        for is_correct in (True, False, True):
            response = self.client.post(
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
            self.assertEqual(response.status_code, 201)
        mistake.refresh_from_db()
        self.assertEqual((mistake.times_practised, mistake.times_correct), (3, 2))
        self.assertTrue(mistake.mastered)

        progress = self.client.get("/api/progress/").data
        self.assertEqual(progress["sentences"]["answered"], 3)
        self.assertEqual(progress["mistakes"], {"saved": 1, "mastered": 1})
        french = next(item for item in progress["languages"] if item["code"] == "fr")
        self.assertEqual((french["sentences"], french["accuracy"], french["mistakes"]), (3, 67, 1))

    def test_wrong_correction_can_be_removed_by_its_owner_only(self):
        """Verify a learner can delete only their own saved mistake."""
        mine = save_mistake(self.user, "fr", "Je suis allé.", "Je suis allée.")
        other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
        theirs = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
        self.assertEqual(
            self.client.delete(f"/api/practice/mistakes/{theirs.id}/").status_code, 404
        )
        self.assertEqual(self.client.delete(f"/api/practice/mistakes/{mine.id}/").status_code, 204)
        self.assertEqual(list(Mistake.objects.values_list("id", flat=True)), [theirs.id])

    def test_cannot_practise_someone_elses_mistake(self):
        """Verify an answer to another learner's mistake does not change that mistake."""
        other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
        mistake = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
        self.client.post(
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
        self.assertEqual(mistake.times_practised, 0)
        self.assertIsNone(PracticeAttempt.objects.get().mistake)
