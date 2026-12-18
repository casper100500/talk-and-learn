"""Tests for the short spoken review Mira offers during a call."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from tutor.models import Conversation


class SpokenReviewTests(APITestCase):
    """Tests for when Mira offers a short spoken review during a call."""

    def _request(self, said):
        """Return the system messages Mira gets after the learner has said `said` lines."""
        from tutor.services import Tutor

        user = get_user_model().objects.create_user(f"spoken{said}@example.com", "StrongPass123!")
        conversation = Conversation.objects.create(user=user, language="fr")
        for n in range(said):
            conversation.turns.create(role="assistant", content=f"Question {n} ?")
            conversation.turns.create(role="user", content=f"Réponse {n}.")
        return [
            m["content"]
            for m in Tutor()._reply_request(conversation, "chat")["messages"]
            if m["role"] == "system"
        ]

    def test_offer_after_five_messages_then_review_on_the_next(self):
        """Verify the offer comes with the fifth message and the review with the next one."""
        self.assertFalse(any("short review" in m for m in self._request(4)))
        self.assertTrue(any("would like a short review" in m for m in self._request(5)))
        self.assertTrue(
            any("You just offered the learner a short review" in m for m in self._request(6))
        )
        self.assertFalse(any("short review" in m for m in self._request(7)))

    def test_offer_comes_back_every_six_replies(self):
        """Verify the offer comes back every six replies."""
        self.assertTrue(any("would like a short review" in m for m in self._request(11)))
        self.assertTrue(
            any("You just offered the learner a short review" in m for m in self._request(12))
        )
        self.assertFalse(any("short review" in m for m in self._request(13)))

    def test_mira_life_is_the_same_for_the_whole_call(self):
        """Verify Mira's life details stay the same within a call and differ between calls."""
        from tutor.prompts import mira_life

        self.assertEqual(mira_life(42), mira_life(42))
        self.assertNotEqual(mira_life(42), mira_life(43))
