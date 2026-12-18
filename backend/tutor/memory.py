"""What Mira remembers between calls.

The model itself keeps nothing between requests. Before each reply the backend builds a
short briefing from PostgreSQL: notes about the learner's last calls and the mistakes they
have not mastered yet. Everything stays on this machine.
"""

from practice.models import MASTERED_AFTER, Mistake

from .languages import get_language
from .models import Conversation

RECENT_CALLS = 3
WEAK_POINTS = 3


def recent_notes(user, exclude_id=None, limit=RECENT_CALLS) -> list[Conversation]:
    """Notes from the learner's latest reviewed calls, in any language (facts carry over)."""
    # Notes from a removed language still describe the learner, so they are kept.
    calls = Conversation.objects.filter(user=user, completed_at__isnull=False).exclude(memory="")
    if exclude_id:
        calls = calls.exclude(id=exclude_id)
    return list(calls.order_by("-completed_at")[:limit])


def weak_points(user, language, limit=WEAK_POINTS) -> list[Mistake]:
    return list(
        Mistake.objects.filter(
            user=user, language=language, times_correct__lt=MASTERED_AFTER
        ).order_by("times_correct", "-created_at")[:limit]
    )


# How Mira speaks at each level the learner chose for this language.
LEVEL_STYLE = {
    "beginner": (
        "The learner is a beginner (A1-A2). Use very short, simple sentences, the present tense "
        "and the most common everyday words; avoid idioms. Ask easy questions they can answer in "
        "a few words. Correct only the most basic mistakes."
    ),
    "intermediate": (
        "The learner is intermediate (B1). Use natural everyday language in short sentences, "
        "common tenses and a few common expressions; explain nothing unless asked."
    ),
    "advanced": (
        "The learner is advanced (B2-C1). Speak naturally, as to a fluent adult: richer vocabulary, "
        "idioms, varied tenses and more open, thought-provoking questions. Correct subtle mistakes "
        "too, including unnatural word choice."
    ),
}


def build_briefing(user, language, exclude_id=None) -> str:
    """Instructions added to Mira's system prompt; empty when there is nothing to remember."""
    notes = recent_notes(user, exclude_id)
    mistakes = weak_points(user, language)
    name = (user.first_name or "").strip()
    known_name = name and name != "Learner"
    parts = [LEVEL_STYLE[user.level(language)]]
    if known_name:
        parts.append(
            f"The learner's name (a nickname) is {name}. Real people rarely say a name: use it only "
            "when greeting or saying goodbye, never in ordinary replies."
        )
    if notes:
        lines = "\n".join(
            f"- {call.completed_at:%d %b} ({get_language(call.language).name} call): {call.memory}"
            for call in notes
        )
        parts.append(
            "What you remember from your earlier calls with this learner (newest first):\n"
            f"{lines}\n"
            "Use this like a friend would: you may ask a follow-up question about it when it fits, "
            "but do not list it, and follow the learner's topic first."
        )
    if mistakes:
        lines = "\n".join(f'- "{m.original}" should be "{m.better}"' for m in mistakes)
        parts.append(
            "Mistakes this learner still makes:\n"
            f"{lines}\n"
            "When it fits naturally, ask a question that lets them use these forms again. "
            "Do not mention the list."
        )
    return "\n\n".join(parts)
