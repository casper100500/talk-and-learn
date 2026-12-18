"""Daily count of AI requests, shown to the learner in Settings."""

from django.utils import timezone


def count_request(provider: str, rate_limited: bool = False) -> None:
    """Add one request (or one "too many requests" answer) to today's usage counter."""
    from django.db.models import F

    from .models import AiUsage

    try:
        usage, _ = AiUsage.objects.get_or_create(day=timezone.localdate(), provider=provider)
        field = "rate_limited" if rate_limited else "requests"
        AiUsage.objects.filter(id=usage.id).update(**{field: F(field) + 1})
    except Exception:  # counting must never break a call
        pass
