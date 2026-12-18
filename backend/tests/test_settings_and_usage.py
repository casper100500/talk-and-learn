"""Tests for learner settings and the daily counter of AI requests."""

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tutor.models import AiUsage
from tutor.usage import count_request


class SettingsAndUsageTests(APITestCase):
    """Tests for learner settings and the daily AI usage counter."""

    def setUp(self):
        """Create a signed-in learner."""
        self.user = get_user_model().objects.create_user("levels@example.com", "StrongPass123!")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=self.user).key}"
        )

    def test_levels_per_language_and_native_language(self):
        """Verify a level is stored per language and an unknown level is rejected."""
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
        """Verify Mira's briefing names the learner's level, intermediate by default."""
        from tutor.memory import build_briefing

        self.user.levels = {"en": "advanced"}
        self.user.save()
        self.assertIn("advanced (B2-C1)", build_briefing(self.user, "en"))
        self.assertIn("intermediate (B1)", build_briefing(self.user, "fr"))

    def test_requests_are_counted_per_day(self):
        """Verify requests and rate-limited answers are counted per day and provider."""
        AiUsage.objects.all().delete()
        count_request("openrouter")
        count_request("openrouter")
        count_request("openrouter", rate_limited=True)
        usage = AiUsage.objects.get(provider="openrouter")
        self.assertEqual((usage.requests, usage.rate_limited), (2, 1))
