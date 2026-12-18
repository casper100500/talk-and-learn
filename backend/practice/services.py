import random
from typing import Any

from django.db import IntegrityError, transaction

from learning.models import Exercise

from .exercises import build_exercise, lesson_sentence, mistake_key
from .models import Mistake

SESSION_SIZE = 8


def save_mistake(
    user, language, original, better, explanation="", conversation=None
) -> Mistake | None:
    """Store a verified correction once per learner; returns None when it is already saved."""
    original, better = str(original).strip(), str(better).strip()
    if not original or not better:
        return None
    key = mistake_key(original, better)
    if Mistake.objects.filter(user=user, key=key).exists():
        return None
    try:
        with transaction.atomic():
            return Mistake.objects.create(
                user=user,
                conversation=conversation,
                language=language,
                original=original,
                better=better,
                explanation=str(explanation or "").strip(),
                key=key,
            )
    except IntegrityError:
        return None


def record_call_mistakes(conversation) -> int:
    """Keep the corrections of a reviewed call as mistakes to practise."""
    saved = 0
    for item in conversation.feedback.get("corrections") or []:
        if isinstance(item, dict) and save_mistake(
            conversation.user,
            conversation.language,
            item.get("original", ""),
            item.get("better", ""),
            item.get("explanation", ""),
            conversation,
        ):
            saved += 1
    return saved


def build_session(
    user, language: str, size: int = SESSION_SIZE, rng: random.Random | None = None
) -> list[dict]:
    """Up to `size` exercises: the learner's least-practised call mistakes first, lesson sentences to fill up."""
    rng = rng or random.Random()
    sources: list[dict[str, Any]] = [
        {
            "source": "call",
            "mistake_id": m.id,
            "exercise_id": None,
            "original": m.original,
            "better": m.better,
            "explanation": m.explanation,
        }
        for m in Mistake.objects.filter(user=user, language=language).order_by(
            "times_correct", "-created_at"
        )[:size]
    ]
    if len(sources) < size:
        lesson_items = list(
            Exercise.objects.filter(lesson__language=language, lesson__is_published=True).values(
                "id", "prompt", "expected_answer", "explanation"
            )
        )
        rng.shuffle(lesson_items)
        for item in lesson_items:
            if len(sources) >= size:
                break
            original = lesson_sentence(item["prompt"])
            if original:
                sources.append(
                    {
                        "source": "lesson",
                        "mistake_id": None,
                        "exercise_id": item["id"],
                        "original": original,
                        "better": item["expected_answer"],
                        "explanation": item["explanation"],
                    }
                )

    session = []
    for index, source in enumerate(sources):
        exercise = build_exercise(
            language, source["original"], source["better"], rng, preferred=index
        )
        if not exercise:
            continue
        ref = source["mistake_id"] or source["exercise_id"]
        session.append(
            {**exercise, **source, "key": f"{source['source']}-{ref}-{exercise['kind']}"}
        )
    return session
