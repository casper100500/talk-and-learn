"""Tests for the exercises built from a learner's mistakes."""

import random

import pytest

from practice.exercises import (
    build_exercise,
    changed_span,
    choose_exercise,
    gap_exercise,
    lesson_sentence,
    order_exercise,
)


@pytest.fixture
def rng():
    """Use a fixed random seed so that shuffles are repeatable."""
    return random.Random(7)


def test_gap_offers_the_fix_the_learner_word_and_a_lookalike(rng):
    """Verify a gap exercise offers the fix, the learner's own word and a look-alike."""
    exercise = gap_exercise("fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?", rng)
    assert exercise["sentence"] == "Tu as passé ____ journée ?"
    assert exercise["answer"] == "ta"
    assert len(exercise["options"]) == 3
    assert "ton" in exercise["options"]  # what the learner actually said
    assert next(o for o in exercise["options"] if o not in ("ta", "ton")) in ("tes",)


def test_gap_keeps_punctuation_and_capitals(rng):
    """Verify a gap keeps punctuation and capitals, and two separate changes give no gap."""
    exercise = gap_exercise(
        "en",
        "Yesterday I have played football and I go home.",
        "Yesterday I played football and I went home.",
        rng,
    )
    # Two separate changes cannot become one gap.
    assert exercise is None
    exercise = gap_exercise("en", "She don't like coffee.", "She doesn't like coffee.", rng)
    assert exercise["sentence"] == "She ____ like coffee."
    assert exercise["answer"] == "doesn't"


def test_multi_word_change_becomes_one_gap(rng):
    """Verify a change of several words becomes a single gap."""
    exercise = gap_exercise("fr", "Je suis allé au maison.", "Je suis allé à la maison.", rng)
    assert exercise["sentence"] == "Je suis allé ____ maison."
    assert exercise["answer"] == "à la"
    assert "au" in exercise["options"]


def test_punctuation_only_difference_has_no_span():
    """Verify a difference in punctuation alone is not a change."""
    assert changed_span("Oh, hyper marché !", "Oh hyper marché.") is None


def test_order_tiles_are_shuffled_words_of_the_correct_sentence(rng):
    """Verify word tiles are the shuffled words of the correct sentence."""
    exercise = order_exercise("Ich bin nach Hause gegangen.", rng)
    assert sorted(exercise["tiles"]) == sorted("Ich bin nach Hause gegangen.".split())
    assert exercise["tiles"] != "Ich bin nach Hause gegangen.".split()
    assert order_exercise("Danke.", rng) is None


def test_choose_needs_a_real_difference(rng):
    """Verify a 'which is correct' exercise needs two really different sentences."""
    assert choose_exercise("Auf Wiedersehen.", "Auf Wiedersehen!", rng) is None
    exercise = choose_exercise("I am agree.", "I agree.", rng)
    assert set(exercise["options"]) == {"I am agree.", "I agree."}


def test_kinds_rotate_and_fall_back(rng):
    """Verify exercise kinds rotate and fall back to the kind that fits the sentence."""
    kinds = [
        build_exercise("en", "She don't like coffee.", "She doesn't like coffee.", rng, i)["kind"]
        for i in range(3)
    ]
    assert kinds == ["gap", "order", "choose"]
    # Too long for tiles and two changes for a gap: only "which is correct" is left.
    long_original = "Yesterday I go to the big new cinema near my house with my two best friend."
    long_better = "Yesterday I went to the big new cinema near my house with my two best friends."
    assert build_exercise("en", long_original, long_better, rng, 1)["kind"] == "choose"


def test_lesson_prompt_gives_the_wrong_sentence():
    """Verify the wrong sentence is taken out of a lesson prompt, when there is one."""
    assert (
        lesson_sentence("Correct this sentence: I go to the cinema yesterday.")
        == "I go to the cinema yesterday."
    )
    assert lesson_sentence("Elle a parti hier.") == "Elle a parti hier."
    assert (
        lesson_sentence("Complete the sentence: We ___ dinner at home last night. (cook)") is None
    )
