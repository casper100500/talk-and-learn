"""The learner's overall results: finished video calls and sentence-correction answers."""

from datetime import timedelta
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Attempt
from practice.models import MASTERED_AFTER, Mistake, PracticeAttempt

from .languages import LANGUAGES
from .models import Conversation
from .serializers import ProgressSerializer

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


def build_progress(user, language: str | None = None) -> dict:
    """Results in the languages currently offered; data of a removed language stays stored but hidden.
    With a language, everything (calls, practice, streak) counts that language only."""
    offered = [language] if language in LANGUAGES else list(LANGUAGES)
    calls = list(
        Conversation.objects.filter(user=user, completed_at__isnull=False, language__in=offered)
        .order_by("-completed_at")
        .values("id", "language", "completed_at", "score")
    )
    # Typed lesson answers and tap-to-answer practice count together as "practice".
    attempts: list[dict[str, Any]] = [
        {
            "id": f"lesson-{item['id']}",
            "language": item["exercise__lesson__language"],
            "prompt": item["exercise__prompt"],
            "answer": item["answer"],
            "expected_answer": item["exercise__expected_answer"],
            "is_correct": item["is_correct"],
            "created_at": item["created_at"],
        }
        for item in Attempt.objects.filter(
            user=user, exercise__lesson__language__in=offered
        ).values(
            "id",
            "answer",
            "is_correct",
            "created_at",
            "exercise__prompt",
            "exercise__expected_answer",
            "exercise__lesson__language",
        )
    ]
    attempts += [
        {
            "id": f"practice-{item['id']}",
            "language": item["language"],
            "prompt": item["prompt"],
            "answer": item["answer"],
            "expected_answer": item["expected"],
            "is_correct": item["is_correct"],
            "created_at": item["created_at"],
        }
        for item in PracticeAttempt.objects.filter(user=user, language__in=offered).values(
            "id",
            "language",
            "prompt",
            "answer",
            "expected",
            "is_correct",
            "created_at",
        )
    ]
    attempts.sort(key=lambda item: item["created_at"], reverse=True)
    mistakes = list(
        Mistake.objects.filter(user=user, language__in=offered).values("language", "times_correct")
    )
    scores = [
        call["score"]["overall"] for call in calls if call["score"].get("overall") is not None
    ]
    correct = sum(1 for attempt in attempts if attempt["is_correct"])

    active_dates = {timezone.localdate(call["completed_at"]) for call in calls}
    active_dates |= {timezone.localdate(attempt["created_at"]) for attempt in attempts}

    languages = []
    for code, info in LANGUAGES.items():
        if code not in offered:
            continue
        language_scores = [
            call["score"]["overall"]
            for call in calls
            if call["language"] == code and call["score"].get("overall") is not None
        ]
        language_attempts = [attempt for attempt in attempts if attempt["language"] == code]
        language_correct = sum(1 for attempt in language_attempts if attempt["is_correct"])
        language_mistakes = [item for item in mistakes if item["language"] == code]
        languages.append(
            {
                "code": code,
                "name": info.name,
                "calls": sum(1 for call in calls if call["language"] == code),
                "average_score": _average(language_scores),
                "sentences": len(language_attempts),
                "accuracy": _percent(language_correct, len(language_attempts)),
                "mistakes": len(language_mistakes),
                "mastered": sum(
                    1 for item in language_mistakes if item["times_correct"] >= MASTERED_AFTER
                ),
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
            "recent": attempts[:RECENT_LIMIT],
        },
        "mistakes": {
            "saved": len(mistakes),
            "mastered": sum(1 for item in mistakes if item["times_correct"] >= MASTERED_AFTER),
        },
        "languages": languages,
    }


class ProgressView(APIView):
    @extend_schema(
        summary="The learner's results: calls, practice, streak",
        parameters=[
            OpenApiParameter("language", str, description="Count one language only (optional).")
        ],
        responses={200: ProgressSerializer},
    )
    def get(self, request):
        return Response(build_progress(request.user, request.query_params.get("language")))
