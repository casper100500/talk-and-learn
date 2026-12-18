"""Tests for the score of a call."""

from tutor.scoring import score_conversation


def test_score_uses_corrections_length_and_variety():
    """Verify the score combines corrections, reply length and word variety."""
    lines = [
        "I goed to the park yesterday with my friends",
        "We played football and ate ice cream",
    ]
    score = score_conversation(lines, {"corrections": [{"original": "goed"}], "reviewed": True})

    assert score["replies"] == 2
    assert score["words"] == 16
    assert score["accuracy"] == 70  # one of two replies corrected
    assert score["fluency"] == 67  # 8 words per reply vs target 12
    assert score["overall"] == round(
        70 * 0.5 + score["fluency"] * 0.25 + score["vocabulary"] * 0.25
    )


def test_accuracy_is_unknown_without_ai_review():
    """Verify accuracy stays unknown when the AI review did not run."""
    score = score_conversation(
        ["Bonjour, je m'appelle Anna."], {"corrections": [], "reviewed": False}
    )
    assert score["accuracy"] is None
    assert score["words"] == 4
    assert score["overall"] == round((score["fluency"] + score["vocabulary"]) / 2)
