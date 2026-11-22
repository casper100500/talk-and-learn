"""The learner's overall results: finished video calls and sentence-correction answers."""

from datetime import timedelta

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Attempt

from .languages import LANGUAGES
from .models import Conversation

RECENT_LIMIT = 10


def _percent(part: int, whole: int) -> int | None:
    return round(part / whole * 100) if whole else None


def _average(values: list[int]) -> int | None:
    return round(sum(values) / len(values)) if values else None


def streak_days(active_dates: set, today) -> int:
    """Consecutive days with practice, ending today (or yesterday, so the streak survives until tonight)."""
    day = today if today in active_dates else today - timedelta(days=1)
    streak = 0
    while day in active_dates:
        streak += 1
        day -= timedelta(days=1)
    return streak


def build_progress(user) -> dict:
    calls = list(
        Conversation.objects.filter(user=user, completed_at__isnull=False)
        .order_by("-completed_at")
        .values("id", "language", "completed_at", "score")
    )
    attempts = list(
        Attempt.objects.filter(user=user)
        .order_by("-created_at", "-id")
        .values(
            "id",
            "answer",
            "is_correct",
            "created_at",
            "exercise__prompt",
            "exercise__expected_answer",
            "exercise__lesson__language",
        )
    )
    scores = [call["score"]["overall"] for call in calls if call["score"].get("overall") is not None]
    correct = sum(1 for attempt in attempts if attempt["is_correct"])

    active_dates = {timezone.localdate(call["completed_at"]) for call in calls}
    active_dates |= {timezone.localdate(attempt["created_at"]) for attempt in attempts}

    languages = []
    for code, language in LANGUAGES.items():
        language_scores = [
            call["score"]["overall"]
            for call in calls
            if call["language"] == code and call["score"].get("overall") is not None
        ]
        language_attempts = [attempt for attempt in attempts if attempt["exercise__lesson__language"] == code]
        language_correct = sum(1 for attempt in language_attempts if attempt["is_correct"])
        languages.append(
            {
                "code": code,
                "name": language.name,
                "calls": sum(1 for call in calls if call["language"] == code),
                "average_score": _average(language_scores),
                "sentences": len(language_attempts),
                "accuracy": _percent(language_correct, len(language_attempts)),
            }
        )

    return {
        "streak_days": streak_days(active_dates, timezone.localdate()),
        "active_days": len(active_dates),
        "calls": {
            "completed": len(calls),
            "average_score": _average(scores),
            "best_score": max(scores) if scores else None,
            "recent": [
                {
                    "id": call["id"],
                    "language": call["language"],
                    "completed_at": call["completed_at"],
                    "score": call["score"] or None,
                }
                for call in calls[:RECENT_LIMIT]
            ],
        },
        "sentences": {
            "answered": len(attempts),
            "correct": correct,
            "accuracy": _percent(correct, len(attempts)),
            "recent": [
                {
                    "id": attempt["id"],
                    "language": attempt["exercise__lesson__language"],
                    "prompt": attempt["exercise__prompt"],
                    "answer": attempt["answer"],
                    "expected_answer": attempt["exercise__expected_answer"],
                    "is_correct": attempt["is_correct"],
                    "created_at": attempt["created_at"],
                }
                for attempt in attempts[:RECENT_LIMIT]
            ],
        },
        "languages": languages,
    }


class ProgressView(APIView):
    def get(self, request):
        return Response(build_progress(request.user))
