"""Transparent conversation score computed from what the learner actually said."""

import re

WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)
TARGET_WORDS_PER_REPLY = 12
TARGET_UNIQUE_WORDS = 40


def _label(score: int) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Great job"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Keep practising"
    return "Getting started"


def score_conversation(learner_lines: list[str], feedback: dict) -> dict:
    """Score 0-100 for accuracy, fluency and vocabulary, plus a weighted overall score.

    - accuracy: share of replies without a correction. Needs the AI review, so it is
      None when the review could not run (Ollama offline).
    - fluency: average reply length against a target of 12 words.
    - vocabulary: distinct words used against a target of 40.
    - overall: 50% accuracy + 25% fluency + 25% vocabulary (or the mean of the last two).
    """
    replies = len(learner_lines)
    words = [word.lower() for line in learner_lines for word in WORD.findall(line)]
    unique_words = len(set(words))
    # Count every mistake (several can sit in one sentence), as the review screen does.
    corrections = sum(
        len(item.get("mistakes") or [item]) for item in feedback.get("corrections") or []
    )
    reviewed = bool(feedback.get("reviewed"))

    fluency = (
        round(min(1.0, (len(words) / replies) / TARGET_WORDS_PER_REPLY) * 100) if replies else 0
    )
    vocabulary = round(min(1.0, unique_words / TARGET_UNIQUE_WORDS) * 100)
    accuracy = None
    if reviewed and replies:
        accuracy = round((1 - 0.6 * min(corrections, replies) / replies) * 100)

    if accuracy is None:
        overall = round((fluency + vocabulary) / 2)
    else:
        overall = round(accuracy * 0.5 + fluency * 0.25 + vocabulary * 0.25)

    return {
        "overall": overall,
        "label": _label(overall),
        "accuracy": accuracy,
        "fluency": fluency,
        "vocabulary": vocabulary,
        "replies": replies,
        "words": len(words),
        "unique_words": unique_words,
        "corrections": corrections,
    }
