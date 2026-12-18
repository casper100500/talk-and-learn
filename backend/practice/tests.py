import random
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from learning.models import Exercise, Lesson
from tutor.models import Conversation
from tutor.views import complete_conversation

from .exercises import (
    build_exercise,
    changed_span,
    choose_exercise,
    gap_exercise,
    lesson_sentence,
    order_exercise,
)
from .models import Mistake, PracticeAttempt
from .services import record_call_mistakes, save_mistake


class ExerciseTests(SimpleTestCase):
    def setUp(self):
        self.rng = random.Random(7)

    def test_gap_offers_the_fix_the_learner_word_and_a_lookalike(self):
        exercise = gap_exercise(
            "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?", self.rng
        )
        self.assertEqual(exercise["sentence"], "Tu as passé ____ journée ?")
        self.assertEqual(exercise["answer"], "ta")
        self.assertEqual(len(exercise["options"]), 3)
        self.assertIn("ton", exercise["options"])  # what the learner actually said
        self.assertIn(next(o for o in exercise["options"] if o not in ("ta", "ton")), ("tes",))

    def test_gap_keeps_punctuation_and_capitals(self):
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
        exercise = gap_exercise(
            "fr", "Je suis allé au maison.", "Je suis allé à la maison.", self.rng
        )
        self.assertEqual(exercise["sentence"], "Je suis allé ____ maison.")
        self.assertEqual(exercise["answer"], "à la")
        self.assertIn("au", exercise["options"])

    def test_punctuation_only_difference_has_no_span(self):
        self.assertIsNone(changed_span("Oh, hyper marché !", "Oh hyper marché."))

    def test_order_tiles_are_shuffled_words_of_the_correct_sentence(self):
        exercise = order_exercise("Ich bin nach Hause gegangen.", self.rng)
        self.assertEqual(sorted(exercise["tiles"]), sorted("Ich bin nach Hause gegangen.".split()))
        self.assertNotEqual(exercise["tiles"], "Ich bin nach Hause gegangen.".split())
        self.assertIsNone(order_exercise("Danke.", self.rng))

    def test_choose_needs_a_real_difference(self):
        self.assertIsNone(choose_exercise("Auf Wiedersehen.", "Auf Wiedersehen!", self.rng))
        exercise = choose_exercise("I am agree.", "I agree.", self.rng)
        self.assertEqual(set(exercise["options"]), {"I am agree.", "I agree."})

    def test_kinds_rotate_and_fall_back(self):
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
        self.assertEqual(
            lesson_sentence("Correct this sentence: I go to the cinema yesterday."),
            "I go to the cinema yesterday.",
        )
        self.assertEqual(lesson_sentence("Elle a parti hier."), "Elle a parti hier.")
        self.assertIsNone(
            lesson_sentence("Complete the sentence: We ___ dinner at home last night. (cook)")
        )


class PracticeApiTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        lesson = Lesson.objects.create(title="Corrige la phrase", language="fr", is_published=True)
        self.lesson_exercise = Exercise.objects.create(
            lesson=lesson,
            prompt="Je suis 20 ans.",
            expected_answer="J'ai 20 ans.",
            explanation="Age uses avoir.",
        )

    def test_reviewed_call_corrections_become_mistakes_once(self):
        call = Conversation.objects.create(
            user=self.user,
            language="fr",
            feedback={
                "reviewed": True,
                "corrections": [
                    {
                        "original": "Tu as passé ton journée ?",
                        "better": "Tu as passé ta journée ?",
                        "explanation": "Journée is feminine.",
                    },
                ],
            },
        )
        self.assertEqual(record_call_mistakes(call), 1)
        self.assertEqual(record_call_mistakes(call), 0)  # same mistake is stored once
        self.assertEqual(Mistake.objects.get().conversation, call)

    @patch("tutor.views.OllamaTutor.feedback")
    def test_finishing_a_call_saves_its_mistakes(self, feedback):
        feedback.return_value = {
            "summary": "ok",
            "reviewed": True,
            "corrections": [
                {
                    "original": "Je suis allé au maison.",
                    "better": "Je suis allé à la maison.",
                    "explanation": "à la",
                },
            ],
        }
        call = Conversation.objects.create(user=self.user, language="fr")
        from tutor.views import TutorFinishView

        complete_conversation(call, TutorFinishView.tutor)
        self.assertEqual(Mistake.objects.filter(user=self.user, language="fr").count(), 1)

    def test_session_puts_call_mistakes_first_then_lesson_sentences(self):
        save_mistake(
            self.user,
            "fr",
            "Tu as passé ton journée ?",
            "Tu as passé ta journée ?",
            "Journée is feminine.",
        )
        save_mistake(
            self.user, "en", "She don't like coffee.", "She doesn't like coffee."
        )  # other language

        response = self.client.get("/api/practice/session/?language=fr")

        self.assertEqual(response.status_code, 200)
        exercises = response.data["exercises"]
        self.assertEqual(response.data["mistakes_saved"], 1)
        self.assertEqual([item["source"] for item in exercises], ["call", "lesson"])
        self.assertEqual(exercises[0]["better"], "Tu as passé ta journée ?")
        self.assertIn(exercises[0]["kind"], ("gap", "order", "choose"))
        self.assertEqual(exercises[1]["exercise_id"], self.lesson_exercise.id)

    def test_unknown_language_is_rejected(self):
        self.assertEqual(self.client.get("/api/practice/session/?language=xx").status_code, 400)

    def test_answers_are_recorded_and_count_toward_mastery(self):
        mistake = save_mistake(
            self.user, "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?"
        )
        for is_correct in (True, False, True):
            response = self.client.post(
                "/api/practice/attempts/",
                {
                    "language": "fr",
                    "kind": "gap",
                    "source": "call",
                    "mistake_id": mistake.id,
                    "prompt": "Tu as passé ____ journée ?",
                    "answer": "ta" if is_correct else "ton",
                    "expected": "ta",
                    "is_correct": is_correct,
                },
                format="json",
            )
            self.assertEqual(response.status_code, 201)
        mistake.refresh_from_db()
        self.assertEqual((mistake.times_practised, mistake.times_correct), (3, 2))
        self.assertTrue(mistake.mastered)

        progress = self.client.get("/api/progress/").data
        self.assertEqual(progress["sentences"]["answered"], 3)
        self.assertEqual(progress["mistakes"], {"saved": 1, "mastered": 1})
        french = next(item for item in progress["languages"] if item["code"] == "fr")
        self.assertEqual((french["sentences"], french["accuracy"], french["mistakes"]), (3, 67, 1))

    def test_wrong_correction_can_be_removed_by_its_owner_only(self):
        mine = save_mistake(self.user, "fr", "Je suis allé.", "Je suis allée.")
        other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
        theirs = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
        self.assertEqual(
            self.client.delete(f"/api/practice/mistakes/{theirs.id}/").status_code, 404
        )
        self.assertEqual(self.client.delete(f"/api/practice/mistakes/{mine.id}/").status_code, 204)
        self.assertEqual(list(Mistake.objects.values_list("id", flat=True)), [theirs.id])

    def test_cannot_practise_someone_elses_mistake(self):
        other = get_user_model().objects.create_user("other@example.com", "StrongPass123!")
        mistake = save_mistake(other, "fr", "Je suis 20 ans.", "J'ai 20 ans.")
        self.client.post(
            "/api/practice/attempts/",
            {
                "language": "fr",
                "kind": "choose",
                "source": "call",
                "mistake_id": mistake.id,
                "prompt": "Which sentence is correct?",
                "answer": "J'ai 20 ans.",
                "expected": "J'ai 20 ans.",
                "is_correct": True,
            },
            format="json",
        )
        mistake.refresh_from_db()
        self.assertEqual(mistake.times_practised, 0)
        self.assertIsNone(PracticeAttempt.objects.get().mistake)
