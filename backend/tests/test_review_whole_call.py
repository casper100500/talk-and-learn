"""Tests for the end-of-call review that checks the whole call in one request."""

import json
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from tutor.corrections import call_corrections
from tutor.models import Conversation
from tutor.services import Tutor


@override_settings(
    LLM_PROVIDER="openrouter",
    OPENROUTER_API_KEY="test-key",
    OPENROUTER_REVIEW_MODEL="vendor/review",
)
class WholeCallReviewTests(TestCase):
    """Tests for the whole-call review used with hosted models."""

    def setUp(self):
        """Create a French call with two learner lines and Mira's answers."""
        user = get_user_model().objects.create_user(email="rev@example.com", password="x")
        self.call = Conversation.objects.create(user=user, language="fr")
        self.call.turns.create(role="assistant", content="Tu jouais à quoi ?")
        self.call.turns.create(role="user", content="Je le fais quand j'ai été petit.")
        self.call.turns.create(
            role="assistant", content="On dit plutôt : je le faisais. Et maintenant ?"
        )
        self.call.turns.create(role="user", content="Je voudrais parler sur Mario.")

    def answer(self, messages, **kwargs):
        """Play the model: answer the review, the double-check and the summary requests."""
        system = messages[0]["content"]
        if "double-checking" in system:
            return json.dumps({"invalid": [2]})
        if "reviewing what a learner said" in system:
            return json.dumps(
                {
                    "corrections": [
                        {
                            "line": 1,
                            "better": "Je le faisais quand j'étais petit.",
                            "mistakes": [
                                {
                                    "wrong": "je le fais",
                                    "right": "je le faisais",
                                    "why": "Past habit.",
                                    "category": "Verb tense",
                                },
                                {
                                    "wrong": "j'ai été",
                                    "right": "j'étais",
                                    "why": "Past state.",
                                    "category": "Tenses?",
                                },
                            ],
                        },
                        {
                            "line": 2,
                            "better": "Je voudrais parler de Mario.",
                            "mistakes": [
                                {
                                    "wrong": "sur",
                                    "right": "de",
                                    "why": "parler de.",
                                    "category": "Prepositions",
                                },
                            ],
                        },
                    ]
                }
            )
        if "like a chat title" in system:
            return json.dumps(
                {"summary": "Belle discussion sur les jeux.", "title": "Les jeux vidéo"}
            )
        return "Well done."

    def test_all_mistakes_of_a_line_are_kept_and_rejected_ones_dropped(self):
        """Verify all mistakes of a line are kept and a rejected correction is dropped."""
        with patch.object(Tutor, "_chat", side_effect=self.answer) as chat:
            feedback = Tutor().feedback(self.call)
        self.assertTrue(feedback["reviewed"])
        self.assertEqual(
            [c["better"] for c in feedback["corrections"]], ["Je le faisais quand j'étais petit."]
        )
        self.assertIn("je le fais → je le faisais", feedback["corrections"][0]["explanation"])
        self.assertIn("j'ai été → j'étais", feedback["corrections"][0]["explanation"])
        # Categories group the review screen; an unknown one becomes "Other".
        self.assertEqual(
            [m["category"] for m in feedback["corrections"][0]["mistakes"]], ["Verb tense", "Other"]
        )
        self.assertEqual(feedback["title"], "Les jeux vidéo")
        self.assertEqual(feedback["summary"], "Belle discussion sur les jeux.")
        review_call = next(c for c in chat.call_args_list if "reviewing" in c.args[0][0]["content"])
        self.assertEqual(review_call.kwargs["reasoning"], "medium")
        self.assertIn("tutor had said: Tu jouais à quoi ?", review_call.args[0][1]["content"])
        # Mira's in-call correction comes right after the line it corrects.
        self.assertIn(
            "(tutor answered: On dit plutôt : je le faisais. Et maintenant ?)",
            review_call.args[0][1]["content"],
        )

    def test_a_check_without_a_clear_rejection_keeps_the_review(self):
        """Verify a double-check answer in the wrong shape rejects nothing."""

        def answer(messages, **kwargs):
            if "double-checking" in messages[0]["content"]:
                return json.dumps({"valid": [1]})  # wrong shape: nothing is rejected
            return self.answer(messages, **kwargs)

        with patch.object(Tutor, "_chat", side_effect=answer):
            feedback = Tutor().feedback(self.call)
        self.assertEqual(len(feedback["corrections"]), 2)

    def test_a_failed_review_is_not_shown_as_no_mistakes(self):
        """Verify a failed review is retried once and never shown as 'no mistakes'."""

        def busy(messages, **kwargs):
            if "reviewing" in messages[0]["content"]:
                raise httpx.ConnectError("busy")
            return "Well done."

        with patch.object(Tutor, "_chat", side_effect=busy) as chat:
            feedback = Tutor().feedback(self.call)
        self.assertFalse(feedback["reviewed"])
        self.assertEqual(
            sum("reviewing" in c.args[0][0]["content"] for c in chat.call_args_list), 2
        )  # retried once

    def test_corrections_must_point_at_a_real_line_and_change_it(self):
        """Verify corrections must point at a real line and really change it."""
        lines = ["Je vais au maison.", "Oui."]
        data = {
            "corrections": [
                {"line": 7, "better": "x", "mistakes": []},
                {"line": 2, "better": "oui", "mistakes": []},
                {
                    "line": 1,
                    "better": "Je vais à la maison.",
                    "mistakes": [{"wrong": "au", "right": "à la", "why": "maison is feminine."}],
                },
            ]
        }
        self.assertEqual(
            call_corrections(lines, data),
            [
                {
                    "original": "Je vais au maison.",
                    "better": "Je vais à la maison.",
                    "explanation": "au → à la: maison is feminine.",
                    "mistakes": [
                        {
                            "wrong": "au",
                            "right": "à la",
                            "why": "maison is feminine.",
                            "category": "Other",
                        }
                    ],
                }
            ],
        )
