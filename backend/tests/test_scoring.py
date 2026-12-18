"""Tests for the score of a call."""

from django.test import TestCase

from tutor.scoring import score_conversation


class ScoringTests(TestCase):
    """Tests for the score of a call."""

    def test_score_uses_corrections_length_and_variety(self):
        """Verify the score combines corrections, reply length and word variety."""
        lines = [
            "I goed to the park yesterday with my friends",
            "We played football and ate ice cream",
        ]
        score = score_conversation(lines, {"corrections": [{"original": "goed"}], "reviewed": True})

        self.assertEqual(score["replies"], 2)
        self.assertEqual(score["words"], 16)
        self.assertEqual(score["accuracy"], 70)  # one of two replies corrected
        self.assertEqual(score["fluency"], 67)  # 8 words per reply vs target 12
        self.assertEqual(
            score["overall"], round(70 * 0.5 + score["fluency"] * 0.25 + score["vocabulary"] * 0.25)
        )

    def test_accuracy_is_unknown_without_ai_review(self):
        """Verify accuracy stays unknown when the AI review did not run."""
        score = score_conversation(
            ["Bonjour, je m'appelle Anna."], {"corrections": [], "reviewed": False}
        )
        self.assertIsNone(score["accuracy"])
        self.assertEqual(score["words"], 4)
        self.assertEqual(score["overall"], round((score["fluency"] + score["vocabulary"]) / 2))
