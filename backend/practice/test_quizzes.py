import json
import random
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tutor.models import AiUsage
from tutor.services import Tutor
from tutor.usage import count_request

from .quizzes import check_build, check_choice


class QuizCheckTests(APITestCase):
    rng = random.Random(1)

    def test_a_choice_question_needs_one_gap_and_one_right_answer_among_four(self):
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
    def setUp(self):
        self.user = get_user_model().objects.create_user("quiz@example.com", "StrongPass123!")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=self.user).key}"
        )

    def test_the_quiz_is_written_at_the_learners_level(self):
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
        with patch.object(Tutor, "_chat", return_value=json.dumps({"questions": []})):
            response = self.client.post(
                "/api/practice/quiz/", {"language": "fr", "kind": "choice"}, format="json"
            )
        self.assertEqual(response.status_code, 503)


class SettingsAndUsageTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("levels@example.com", "StrongPass123!")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=self.user).key}"
        )

    def test_levels_per_language_and_native_language(self):
        response = self.client.patch(
            "/api/auth/me/", {"levels": {"fr": "beginner"}, "native_language": "uk"}, format="json"
        )
        self.assertEqual(response.data["levels"], {"fr": "beginner"})
        self.client.patch("/api/auth/me/", {"levels": {"en": "advanced"}}, format="json")
        self.user.refresh_from_db()
        self.assertEqual((self.user.level("fr"), self.user.level("en")), ("beginner", "advanced"))
        self.assertEqual(
            self.client.patch(
                "/api/auth/me/", {"levels": {"fr": "expert"}}, format="json"
            ).status_code,
            400,
        )

    def test_mira_speaks_at_the_chosen_level(self):
        from tutor.memory import build_briefing

        self.user.levels = {"en": "advanced"}
        self.user.save()
        self.assertIn("advanced (B2-C1)", build_briefing(self.user, "en"))
        self.assertIn("intermediate (B1)", build_briefing(self.user, "fr"))

    def test_requests_are_counted_per_day(self):
        AiUsage.objects.all().delete()
        count_request("openrouter")
        count_request("openrouter")
        count_request("openrouter", rate_limited=True)
        usage = AiUsage.objects.get(provider="openrouter")
        self.assertEqual((usage.requests, usage.rate_limited), (2, 1))
