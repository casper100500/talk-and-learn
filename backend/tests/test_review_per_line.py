"""Tests for the end-of-call review that checks one learner line at a time."""

from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from tutor.corrections import line_correction
from tutor.models import Conversation, ConversationTurn
from tutor.services import Tutor


class ReviewTests(TestCase):
    """Tests for the line-by-line review used with local models."""

    def setUp(self):
        """Create a French call with three learner lines."""
        user = get_user_model().objects.create_user("reviewer@example.com", "StrongPass123!")
        self.conversation = Conversation.objects.create(user=user, language="fr")
        for line in ("Je suis allé au maison.", "Oui.", "J'écoute la radio Chérie FM."):
            ConversationTurn.objects.create(
                conversation=self.conversation, role="user", content=line
            )

    def test_each_line_is_reviewed_and_corrections_are_double_checked(self):
        """Verify each long enough line is reviewed and every correction is double-checked."""
        answers = [
            '{"mistake": true, "better": "Je suis allé à la maison.", "explanation": "Maison is feminine: à la."}',
            '{"valid": true}',  # second opinion on the first correction
            # "Oui." is too short to review; the third line only gets punctuation changed.
            '{"mistake": true, "better": "J’écoute la radio « Chérie FM » !", "explanation": "Add quotes."}',
            "Nice chat about the radio.",
        ]
        with patch.object(Tutor, "_chat", side_effect=answers) as chat:
            feedback = Tutor().feedback(self.conversation)

        self.assertTrue(feedback["reviewed"])
        self.assertEqual(feedback["summary"], "Nice chat about the radio.")
        self.assertEqual(
            feedback["corrections"],
            [
                {
                    "original": "Je suis allé au maison.",
                    "better": "Je suis allé à la maison.",
                    "explanation": "Maison is feminine: à la.",
                }
            ],
        )
        self.assertEqual(chat.call_count, 4)

    def test_correction_rejected_by_second_opinion_is_dropped(self):
        """Verify a correction rejected by the second opinion is dropped."""
        answers = [
            '{"mistake": true, "better": "Je suis allé à la maisson.", "explanation": "Use à la."}',
            '{"valid": false}',
            '{"mistake": false}',
            "Good effort.",
        ]
        with patch.object(Tutor, "_chat", side_effect=answers):
            feedback = Tutor().feedback(self.conversation)
        self.assertEqual(feedback["corrections"], [])
        self.assertTrue(feedback["reviewed"])

    @override_settings(OLLAMA_MODEL="chat-model", OLLAMA_REVIEW_MODEL="review-model")
    @patch("tutor.services.httpx.post")
    def test_review_uses_the_review_model(self, post):
        """Verify the review uses the review model, not the chat model."""
        post.return_value.json.return_value = {"message": {"content": '{"mistake": false}'}}
        Tutor().feedback(self.conversation)
        self.assertEqual(
            {call.kwargs["json"]["model"] for call in post.call_args_list}, {"review-model"}
        )

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline_review_is_marked_unreviewed(self, post):
        """Verify an offline review is marked as not reviewed and stops after the first line."""
        feedback = Tutor().feedback(self.conversation)
        self.assertFalse(feedback["reviewed"])
        self.assertEqual(post.call_count, 2)  # first line, then the summary; not every line

    def test_line_correction_ignores_punctuation_only_changes(self):
        """Verify punctuation-only changes, rewrites and impossible fixes are not corrections."""
        self.assertIsNone(
            line_correction(
                "Oh, hyper marché !",
                {"mistake": True, "better": "Oh hyper marché.", "explanation": "x"},
            )
        )
        self.assertIsNone(line_correction("Je vais bien.", {"mistake": False}))
        self.assertIsNone(
            line_correction(  # a rewrite, not a correction
                "Un fort, mesdables, je suis fort, mesdables.",
                {"mistake": True, "better": "Je suis fort, merci.", "explanation": "Rephrased."},
            )
        )
        self.assertIsNone(
            line_correction(
                "Je voudrais parler sur d'autres sujets.",
                {
                    "mistake": True,
                    "better": "Je voudrais parler de d'autres sujets.",
                    "explanation": "sur -> de",
                },
            )
        )
        self.assertIsNone(
            line_correction(
                "Je vais bien.",
                {
                    "mistake": True,
                    "better": "Je vais très bien.",
                    "explanation": "No mistake here.",
                },
            )
        )
        self.assertEqual(
            line_correction(
                "Tu as passé ton journée ?",
                {
                    "mistake": True,
                    "better": "Tu as passé ta journée ?",
                    "explanation": "Journée is feminine.",
                },
            )["better"],
            "Tu as passé ta journée ?",
        )
