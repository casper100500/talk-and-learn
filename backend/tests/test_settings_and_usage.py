"""Tests for learner settings and the daily counter of AI requests."""

import pytest

from tutor.memory import build_briefing
from tutor.models import AiUsage
from tutor.usage import count_request

pytestmark = pytest.mark.django_db


def test_levels_per_language_and_native_language(auth_client, user):
    """Verify a level is stored per language and an unknown level is rejected."""
    response = auth_client.patch(
        "/api/auth/me/", {"levels": {"fr": "beginner"}, "native_language": "uk"}, format="json"
    )
    assert response.data["levels"] == {"fr": "beginner"}
    auth_client.patch("/api/auth/me/", {"levels": {"en": "advanced"}}, format="json")
    user.refresh_from_db()
    assert (user.level("fr"), user.level("en")) == ("beginner", "advanced")
    response = auth_client.patch("/api/auth/me/", {"levels": {"fr": "expert"}}, format="json")
    assert response.status_code == 400


def test_mira_speaks_at_the_chosen_level(user):
    """Verify Mira's briefing names the learner's level, intermediate by default."""
    user.levels = {"en": "advanced"}
    user.save()
    assert "advanced (B2-C1)" in build_briefing(user, "en")
    assert "intermediate (B1)" in build_briefing(user, "fr")


@pytest.mark.usefixtures("user")
def test_requests_are_counted_per_day():
    """Verify requests and rate-limited answers are counted per day and provider."""
    AiUsage.objects.all().delete()
    count_request("openrouter")
    count_request("openrouter")
    count_request("openrouter", rate_limited=True)
    usage = AiUsage.objects.get(provider="openrouter")
    assert (usage.requests, usage.rate_limited) == (2, 1)
