"""Tests for AI-written quizzes: the question rules and the quiz endpoint."""

import json
import random
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from practice.quizzes import check_build, check_choice
from tutor.services import Tutor


class QuizCheckTests(APITestCase):
    """Tests for the rules that accept or reject an AI-written quiz question."""

    rng = random.Random(1)

    def test_a_choice_question_needs_one_gap_and_one_right_answer_among_four(self):
        """Verify a choice question needs one gap and one right answer among four options."""
        good = {
            "sentence": "Je vais ___ maison.",
            "options": ["à la", "au", "en", "dans"],
            "answer": "à la",
            "rule": "r",
        }
        item = check_choice(good, [], self.rng)
        self.assertEqual(
            (item["sentence"], item["answer"], sorted(item["options"])),
            ("Je vais ____ maison.", "à la", ["au", "dans", "en", "à la"]),
        )
        self.assertIsNone(check_choice({**good, "options": ["à la", "au", "en"]}, [], self.rng))
        self.assertIsNone(check_choice({**good, "answer": "chez"}, [], self.rng))
        self.assertIsNone(check_choice({**good, "sentence": "Je vais à la maison."}, [], self.rng))

    def test_build_tiles_contain_the_answer_and_only_buildable_alternatives(self):
        """Verify the tiles contain the answer, and only alternatives they can build are accepted."""
        item = check_build(
            {
                "source": "Я йду додому.",
                "answer": "Je rentre à la maison.",
                "alternatives": ["Je vais à la maison", "Je rentre chez moi"],
                "distractors": ["au", "vais", "la"],
            },
            [],
            self.rng,
        )
        self.assertEqual(
            sorted(item["tiles"]), sorted(["Je", "rentre", "à", "la", "maison", "au", "vais"])
        )
        self.assertEqual(item["accepted"], ["je rentre à la maison", "je vais à la maison"])


class QuizViewTests(APITestCase):
    """Tests for the quiz endpoint."""

    def setUp(self):
        """Create a signed-in learner."""
        self.user = get_user_model().objects.create_user("quiz@example.com", "StrongPass123!")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=self.user).key}"
        )

    def test_the_quiz_is_written_at_the_learners_level(self):
        """Verify the quiz is requested at the learner's level for that language."""
        self.user.levels = {"fr": "beginner"}
        self.user.save()
        questions = [
            {
                "sentence": f"Phrase {n} ____ ici.",
                "options": ["a", "b", "c", "d"],
                "answer": "a",
                "rule": "r",
                "mistake": None,
            }
            for n in range(10)
        ]
        with patch.object(
            Tutor, "_chat", return_value=json.dumps({"questions": questions})
        ) as chat:
            response = self.client.post(
                "/api/practice/quiz/", {"language": "fr", "kind": "choice"}, format="json"
            )
        self.assertEqual(
            (response.status_code, response.data["level"], len(response.data["items"])),
            (200, "beginner", 10),
        )
        self.assertIn("beginner (A1-A2)", chat.call_args.args[0][0]["content"])

    def test_a_broken_answer_twice_is_reported_not_shown(self):
        """Verify a model answer that stays unusable is reported as an error, not shown."""
        with patch.object(Tutor, "_chat", return_value=json.dumps({"questions": []})):
            response = self.client.post(
                "/api/practice/quiz/", {"language": "fr", "kind": "choice"}, format="json"
            )
        self.assertEqual(response.status_code, 503)
