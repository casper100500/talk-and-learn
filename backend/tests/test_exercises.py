"""Tests for the exercises built from a learner's mistakes."""

import random

from django.test import SimpleTestCase

from practice.exercises import (
    build_exercise,
    changed_span,
    choose_exercise,
    gap_exercise,
    lesson_sentence,
    order_exercise,
)


class ExerciseTests(SimpleTestCase):
    """Tests for building exercises from a wrong sentence and its correction."""

    def setUp(self):
        """Use a fixed random seed so that shuffles are repeatable."""
        self.rng = random.Random(7)

    def test_gap_offers_the_fix_the_learner_word_and_a_lookalike(self):
        """Verify a gap exercise offers the fix, the learner's own word and a look-alike."""
        exercise = gap_exercise(
            "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?", self.rng
        )
        self.assertEqual(exercise["sentence"], "Tu as passé ____ journée ?")
        self.assertEqual(exercise["answer"], "ta")
        self.assertEqual(len(exercise["options"]), 3)
        self.assertIn("ton", exercise["options"])  # what the learner actually said
        self.assertIn(next(o for o in exercise["options"] if o not in ("ta", "ton")), ("tes",))

    def test_gap_keeps_punctuation_and_capitals(self):
        """Verify a gap keeps punctuation and capitals, and two separate changes give no gap."""
        exercise = gap_exercise(
            "en",
            "Yesterday I have played football and I go home.",
            "Yesterday I played football and I went home.",
            self.rng,
        )
        # Two separate changes cannot become one gap.
        self.assertIsNone(exercise)
        exercise = gap_exercise(
            "en", "She don't like coffee.", "She doesn't like coffee.", self.rng
        )
        self.assertEqual(exercise["sentence"], "She ____ like coffee.")
        self.assertEqual(exercise["answer"], "doesn't")

    def test_multi_word_change_becomes_one_gap(self):
        """Verify a change of several words becomes a single gap."""
        exercise = gap_exercise(
            "fr", "Je suis allé au maison.", "Je suis allé à la maison.", self.rng
        )
        self.assertEqual(exercise["sentence"], "Je suis allé ____ maison.")
        self.assertEqual(exercise["answer"], "à la")
        self.assertIn("au", exercise["options"])

    def test_punctuation_only_difference_has_no_span(self):
        """Verify a difference in punctuation alone is not a change."""
        self.assertIsNone(changed_span("Oh, hyper marché !", "Oh hyper marché."))

    def test_order_tiles_are_shuffled_words_of_the_correct_sentence(self):
        """Verify word tiles are the shuffled words of the correct sentence."""
        exercise = order_exercise("Ich bin nach Hause gegangen.", self.rng)
        self.assertEqual(sorted(exercise["tiles"]), sorted("Ich bin nach Hause gegangen.".split()))
        self.assertNotEqual(exercise["tiles"], "Ich bin nach Hause gegangen.".split())
        self.assertIsNone(order_exercise("Danke.", self.rng))

    def test_choose_needs_a_real_difference(self):
        """Verify a 'which is correct' exercise needs two really different sentences."""
        self.assertIsNone(choose_exercise("Auf Wiedersehen.", "Auf Wiedersehen!", self.rng))
        exercise = choose_exercise("I am agree.", "I agree.", self.rng)
        self.assertEqual(set(exercise["options"]), {"I am agree.", "I agree."})

    def test_kinds_rotate_and_fall_back(self):
        """Verify exercise kinds rotate and fall back to the kind that fits the sentence."""
        kinds = [
            build_exercise("en", "She don't like coffee.", "She doesn't like coffee.", self.rng, i)[
                "kind"
            ]
            for i in range(3)
        ]
        self.assertEqual(kinds, ["gap", "order", "choose"])
        # Too long for tiles and two changes for a gap: only "which is correct" is left.
        long_original = (
            "Yesterday I go to the big new cinema near my house with my two best friend."
        )
        long_better = (
            "Yesterday I went to the big new cinema near my house with my two best friends."
        )
        self.assertEqual(
            build_exercise("en", long_original, long_better, self.rng, 1)["kind"], "choose"
        )

    def test_lesson_prompt_gives_the_wrong_sentence(self):
        """Verify the wrong sentence is taken out of a lesson prompt, when there is one."""
        self.assertEqual(
            lesson_sentence("Correct this sentence: I go to the cinema yesterday."),
            "I go to the cinema yesterday.",
        )
        self.assertEqual(lesson_sentence("Elle a parti hier."), "Elle a parti hier.")
        self.assertIsNone(
            lesson_sentence("Complete the sentence: We ___ dinner at home last night. (cook)")
        )
