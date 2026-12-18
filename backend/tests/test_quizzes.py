"""Tests for AI-written quizzes: the question rules and the quiz endpoint."""

import json
import random
from unittest.mock import patch

import pytest

from practice.quizzes import check_build, check_choice
from tutor.services import Tutor


@pytest.fixture
def rng():
    """Use a fixed random seed so that shuffles are repeatable."""
    return random.Random(1)


def test_a_choice_question_needs_one_gap_and_one_right_answer_among_four(rng):
    """Verify a choice question needs one gap and one right answer among four options."""
    good = {
        "sentence": "Je vais ___ maison.",
        "options": ["à la", "au", "en", "dans"],
        "answer": "à la",
        "rule": "r",
    }
    item = check_choice(good, [], rng)
    assert (item["sentence"], item["answer"], sorted(item["options"])) == (
        "Je vais ____ maison.",
        "à la",
        ["au", "dans", "en", "à la"],
    )
    assert check_choice({**good, "options": ["à la", "au", "en"]}, [], rng) is None
    assert check_choice({**good, "answer": "chez"}, [], rng) is None
    assert check_choice({**good, "sentence": "Je vais à la maison."}, [], rng) is None


def test_build_tiles_contain_the_answer_and_only_buildable_alternatives(rng):
    """Verify the tiles contain the answer, and only alternatives they can build are accepted."""
    item = check_build(
        {
            "source": "Я йду додому.",
            "answer": "Je rentre à la maison.",
            "alternatives": ["Je vais à la maison", "Je rentre chez moi"],
            "distractors": ["au", "vais", "la"],
        },
        [],
        rng,
    )
    assert sorted(item["tiles"]) == sorted(["Je", "rentre", "à", "la", "maison", "au", "vais"])
    assert item["accepted"] == ["je rentre à la maison", "je vais à la maison"]


@pytest.mark.django_db
def test_the_quiz_is_written_at_the_learners_level(auth_client, user):
    """Verify the quiz is requested at the learner's level for that language."""
    user.levels = {"fr": "beginner"}
    user.save()
    questions = [
        {
            "sentence": f"Phrase {n} ____ ici.",
            "options": ["a", "b", "c", "d"],
            "answer": "a",
            "rule": "r",
            "mistake": None,
        }
        for n in range(10)
    ]
    with patch.object(Tutor, "_chat", return_value=json.dumps({"questions": questions})) as chat:
        response = auth_client.post(
            "/api/practice/quiz/", {"language": "fr", "kind": "choice"}, format="json"
        )
    assert (response.status_code, response.data["level"], len(response.data["items"])) == (
        200,
        "beginner",
        10,
    )
    assert "beginner (A1-A2)" in chat.call_args.args[0][0]["content"]


@pytest.mark.django_db
def test_a_broken_answer_twice_is_reported_not_shown(auth_client):
    """Verify a model answer that stays unusable is reported as an error, not shown."""
    with patch.object(Tutor, "_chat", return_value=json.dumps({"questions": []})):
        response = auth_client.post(
            "/api/practice/quiz/", {"language": "fr", "kind": "choice"}, format="json"
        )
    assert response.status_code == 503
