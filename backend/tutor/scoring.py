"""The result of a call: one word, and how many of the learner's answers had a mistake."""

import re

WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)

EXCELLENT, GOOD, POOR = "Excellent", "Good", "Poor"
# The largest share of answers with a mistake that still earns the word.
MAX_WRONG_EXCELLENT = 0.1
MAX_WRONG_GOOD = 0.5


def result_label(replies: int, wrong_replies: int) -> str:
    """The word for a call, from the share of answers that had a mistake."""
    share = wrong_replies / replies
    if share <= MAX_WRONG_EXCELLENT:
        return EXCELLENT
    return GOOD if share <= MAX_WRONG_GOOD else POOR


def score_conversation(learner_lines: list[str], feedback: dict) -> dict:
    """The result of a call, computed in plain code from the review.

    - wrong_replies: answers with at least one mistake; corrections counts every mistake.
    - overall: percentage of answers without a mistake.
    - label: the same share as one word.

    Without an AI review nothing is known about mistakes: overall is None and label is empty.
    """
    replies = len(learner_lines)
    words = [word.lower() for line in learner_lines for word in WORD.findall(line)]
    items = feedback.get("corrections") or []
    wrong_replies = min(replies, len({item.get("original") for item in items}))
    known = bool(feedback.get("reviewed")) and replies > 0

    return {
        "overall": round((1 - wrong_replies / replies) * 100) if known else None,
        "label": result_label(replies, wrong_replies) if known else "",
        "replies": replies,
        "wrong_replies": wrong_replies,
        "corrections": sum(len(item.get("mistakes") or [item]) for item in items),
        "words": len(words),
        "unique_words": len(set(words)),
    }
