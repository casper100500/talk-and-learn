"""Tests for the result of a call."""

import pytest

from tutor.scoring import result_label, score_conversation


def test_result_counts_answers_with_a_mistake():
    """Verify two mistakes in one answer make one wrong answer out of two."""
    lines = [
        "I goed to the park yesterday with my friend",
        "We played football and ate ice cream",
    ]
    corrections = [{"original": lines[0], "mistakes": [{"wrong": "goed"}, {"wrong": "friend"}]}]
    score = score_conversation(lines, {"corrections": corrections, "reviewed": True})

    assert (score["replies"], score["wrong_replies"], score["corrections"]) == (2, 1, 2)
    assert (score["overall"], score["label"]) == (50, "Good")
    assert score["words"] == 16


@pytest.mark.parametrize(
    ("replies", "wrong", "label"),
    [(4, 0, "Excellent"), (10, 1, "Excellent"), (4, 1, "Good"), (4, 2, "Good"), (4, 3, "Poor")],
)
def test_label_follows_the_share_of_wrong_answers(replies, wrong, label):
    """Verify the word depends only on the share of answers with a mistake."""
    assert result_label(replies, wrong) == label


def test_result_is_unknown_without_ai_review():
    """Verify a call without an AI review is not called excellent."""
    score = score_conversation(
        ["Bonjour, je m'appelle Anna."], {"corrections": [], "reviewed": False}
    )
    assert score["overall"] is None
    assert score["label"] == ""
    assert score["words"] == 4
