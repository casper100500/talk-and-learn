from unittest.mock import MagicMock, patch

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .languages import LANGUAGES
from .models import Conversation, ConversationTurn, ModelRun
from .scoring import score_conversation
from .services import FAREWELL_MESSAGE, OPENING_MESSAGE, OllamaTutor, line_correction, says_goodbye
from .views import TutorFinishView, TutorSpeechView, TutorTranscribeView, TutorVoiceView


class TutorTests(APITestCase):
    def setUp(self):
        self.user = user = get_user_model().objects.create_user(
            "learner@example.com", "StrongPass123!"
        )
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_tutor_fallback_keeps_the_flow_usable(self, _post):
        response = self.client.post(
            "/api/tutor/messages/",
            {"message": "I go to cinema yesterday."},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["provider"], "fallback")
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(ConversationTurn.objects.count(), 3)
        first_turn = ConversationTurn.objects.order_by("created_at", "id").first()
        self.assertEqual(first_turn.role, "assistant")
        self.assertEqual(first_turn.content, OPENING_MESSAGE)
        # the end-of-call check and the reply
        self.assertEqual(
            list(ModelRun.objects.order_by("id").values_list("purpose", flat=True)),
            ["decision", "reply"],
        )

    @patch.object(
        TutorVoiceView.transcriber, "transcribe", return_value="I visited my friend yesterday."
    )
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_voice_turn_returns_transcript_and_progress(self, _post, _transcribe):
        audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
        response = self.client.post("/api/tutor/voice/", {"audio": audio}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["transcript"], "I visited my friend yesterday.")
        self.assertEqual(response.data["turn_count"], 1)
        self.assertFalse(response.data["completed"])
        self.assertEqual(ConversationTurn.objects.filter(role="user").count(), 1)

    @patch.object(
        TutorFinishView.tutor, "feedback", return_value={"summary": "Nice chat.", "corrections": []}
    )
    @patch.object(
        TutorVoiceView.transcriber, "transcribe", return_value="I want to talk about music."
    )
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_finish_ends_call_early_with_review(self, _post, _transcribe, _feedback):
        audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
        conversation_id = self.client.post(
            "/api/tutor/voice/", {"audio": audio}, format="multipart"
        ).data["conversation_id"]

        response = self.client.post(f"/api/tutor/conversations/{conversation_id}/finish/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["feedback"]["summary"], "Nice chat.")
        self.assertEqual(
            [turn["role"] for turn in response.data["turns"]],
            ["assistant", "user", "assistant"],
        )
        self.assertEqual(response.data["turns"][0]["content"], OPENING_MESSAGE)
        self.assertIsNotNone(Conversation.objects.get(id=conversation_id).completed_at)

    def talk(self, count, conversation_id=None):
        responses = []
        for _ in range(count):
            data = {"audio": SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")}
            if conversation_id:
                data["conversation_id"] = conversation_id
            response = self.client.post("/api/tutor/voice/", data, format="multipart")
            self.assertEqual(response.status_code, 201)
            conversation_id = response.data["conversation_id"]
            responses.append(response.data)
        return responses

    @patch.object(
        TutorVoiceView.transcriber,
        "transcribe",
        side_effect=["I like football."] * 7
        + ["It was nice talking to you, I have to go now. Bye!"],
    )
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_call_has_no_fixed_length_and_goodbye_ends_it(self, _post, _transcribe):
        responses = self.talk(8)
        conversation_id = responses[0]["conversation_id"]

        self.assertFalse(
            any(item["completed"] for item in responses[:7])
        )  # no limit after 5 replies
        last = responses[7]
        self.assertTrue(last["completed"])
        self.assertEqual(
            last["reply"], FAREWELL_MESSAGE
        )  # Mira answers the goodbye before the review
        self.assertEqual(last["score"]["replies"], 8)
        self.assertIsNone(last["score"]["accuracy"])  # Ollama offline, so no AI review
        # opening + 8 learner turns + 7 replies + the goodbye
        self.assertEqual(
            ConversationTurn.objects.filter(conversation_id=conversation_id).count(), 17
        )
        runs = ModelRun.objects.filter(conversation_id=conversation_id)
        self.assertEqual(runs.filter(purpose="decision").count(), 8)  # every message is checked
        self.assertEqual(runs.filter(purpose="farewell").count(), 1)
        self.assertEqual(runs.get(purpose="farewell").provider, "fallback")

    @patch.object(
        TutorVoiceView.transcriber,
        "transcribe",
        return_value="Salut, ça va bien. Je voudrais parler de musique.",
    )
    @patch("tutor.services.httpx.post")
    def test_ollama_reply_is_used_while_learner_keeps_talking(self, post, _transcribe):
        def ollama(url, json, timeout):  # the end check and the reply run at the same time
            response = MagicMock()
            content = (
                '{"end": false}'
                if json.get("format") == "json"
                else "Super ! Quelle musique écoutes-tu ?"
            )
            response.json.return_value = {"message": {"content": content}}
            return response

        post.side_effect = ollama
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart"
        )

        self.assertFalse(response.data["completed"])
        self.assertEqual(response.data["reply"], "Super ! Quelle musique écoutes-tu ?")
        decision_request = next(
            c.kwargs["json"] for c in post.call_args_list if c.kwargs["json"].get("format")
        )
        self.assertEqual(decision_request["format"], "json")
        self.assertIn("Salut, ça va bien", decision_request["messages"][-1]["content"])

    @patch.object(TutorTranscribeView.transcriber, "transcribe", return_value="Bonjour Mira")
    def test_transcribe_step_returns_the_text_and_its_time(self, transcribe):
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/transcribe/", {"audio": audio, "language": "fr"}, format="multipart"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["transcript"], "Bonjour Mira")
        self.assertIsInstance(response.data["server_ms"], int)
        self.assertEqual(transcribe.call_args.args[1], "fr")

    @patch.object(
        OllamaTutor, "feedback", return_value={"summary": "s", "corrections": [], "reviewed": True}
    )
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_goodbye_answers_first_and_the_review_follows_on_finish(self, _post, feedback):
        response = self.client.post(
            "/api/tutor/messages/",
            {"message": "Merci, au revoir !", "language": "fr", "defer_review": True},
            format="json",
        )
        self.assertTrue(response.data["completed"])
        self.assertIsNone(response.data["feedback"])
        feedback.assert_not_called()
        finish = self.client.post(
            f"/api/tutor/conversations/{response.data['conversation_id']}/finish/"
        )
        self.assertEqual(finish.data["feedback"]["summary"], "s")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_message_reports_server_time(self, _post):
        response = self.client.post(
            "/api/tutor/messages/", {"message": "Hello Mira", "language": "en"}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertIsInstance(response.data["server_ms"], int)

    @patch("tutor.services.httpx.post")
    def test_ollama_decides_whether_the_learner_wants_to_stop(self, post):
        conversation = Conversation.objects.create(user=self.user, language="fr")
        tutor = OllamaTutor()
        post.return_value.json.return_value = {"message": {"content": '{"end": true}'}}
        self.assertTrue(
            tutor.wants_to_end(conversation, "Bon, je suis fatigué, on s'arrête là.").end
        )
        post.return_value.json.return_value = {"message": {"content": '{"end": false}'}}
        decision = tutor.wants_to_end(conversation, "Hier je devais partir tôt au travail.")
        self.assertFalse(decision.end)
        self.assertEqual(decision.provider, "ollama")
        # An unusable answer falls back to the goodbye phrases.
        post.return_value.json.return_value = {"message": {"content": '{"end": "maybe"}'}}
        decision = tutor.wants_to_end(conversation, "Merci beaucoup, au revoir !")
        self.assertTrue(decision.end)
        self.assertEqual(decision.provider, "fallback")

    def test_goodbye_phrases_match_whole_words(self):
        phrases = LANGUAGES["fr"].goodbye_phrases
        self.assertTrue(says_goodbye("Bon, c’est tout pour aujourd’hui, au revoir.", phrases))
        self.assertFalse(says_goodbye("Je voudrais parler de la radio.", phrases))
        self.assertFalse(says_goodbye("Hier je devais partir tôt.", phrases))
        self.assertFalse(
            says_goodbye("Let's talk about my hobby.", LANGUAGES["en"].goodbye_phrases)
        )
        self.assertFalse(
            says_goodbye(
                "I don't have enough time to see the results.", LANGUAGES["en"].goodbye_phrases
            )
        )


class ReviewTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("reviewer@example.com", "StrongPass123!")
        self.conversation = Conversation.objects.create(user=user, language="fr")
        for line in ("Je suis allé au maison.", "Oui.", "J'écoute la radio Chérie FM."):
            ConversationTurn.objects.create(
                conversation=self.conversation, role="user", content=line
            )

    def test_each_line_is_reviewed_and_corrections_are_double_checked(self):
        answers = [
            '{"mistake": true, "better": "Je suis allé à la maison.", "explanation": "Maison is feminine: à la."}',
            '{"valid": true}',  # second opinion on the first correction
            # "Oui." is too short to review; the third line only gets punctuation changed.
            '{"mistake": true, "better": "J’écoute la radio « Chérie FM » !", "explanation": "Add quotes."}',
            "Nice chat about the radio.",
        ]
        with patch.object(OllamaTutor, "_chat", side_effect=answers) as chat:
            feedback = OllamaTutor().feedback(self.conversation)

        self.assertTrue(feedback["reviewed"])
        self.assertEqual(feedback["summary"], "Nice chat about the radio.")
        self.assertEqual(
            feedback["corrections"],
            [
                {
                    "original": "Je suis allé au maison.",
                    "better": "Je suis allé à la maison.",
                    "explanation": "Maison is feminine: à la.",
                }
            ],
        )
        self.assertEqual(chat.call_count, 4)

    def test_correction_rejected_by_second_opinion_is_dropped(self):
        answers = [
            '{"mistake": true, "better": "Je suis allé à la maisson.", "explanation": "Use à la."}',
            '{"valid": false}',
            '{"mistake": false}',
            "Good effort.",
        ]
        with patch.object(OllamaTutor, "_chat", side_effect=answers):
            feedback = OllamaTutor().feedback(self.conversation)
        self.assertEqual(feedback["corrections"], [])
        self.assertTrue(feedback["reviewed"])

    @override_settings(OLLAMA_MODEL="chat-model", OLLAMA_REVIEW_MODEL="review-model")
    @patch("tutor.services.httpx.post")
    def test_review_uses_the_review_model(self, post):
        post.return_value.json.return_value = {"message": {"content": '{"mistake": false}'}}
        OllamaTutor().feedback(self.conversation)
        self.assertEqual(
            {call.kwargs["json"]["model"] for call in post.call_args_list}, {"review-model"}
        )

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline_review_is_marked_unreviewed(self, post):
        feedback = OllamaTutor().feedback(self.conversation)
        self.assertFalse(feedback["reviewed"])
        self.assertEqual(post.call_count, 2)  # first line, then the summary; not every line

    def test_line_correction_ignores_punctuation_only_changes(self):
        self.assertIsNone(
            line_correction(
                "Oh, hyper marché !",
                {"mistake": True, "better": "Oh hyper marché.", "explanation": "x"},
            )
        )
        self.assertIsNone(line_correction("Je vais bien.", {"mistake": False}))
        self.assertIsNone(
            line_correction(  # a rewrite, not a correction
                "Un fort, mesdables, je suis fort, mesdables.",
                {"mistake": True, "better": "Je suis fort, merci.", "explanation": "Rephrased."},
            )
        )
        self.assertIsNone(
            line_correction(
                "Je voudrais parler sur d'autres sujets.",
                {
                    "mistake": True,
                    "better": "Je voudrais parler de d'autres sujets.",
                    "explanation": "sur -> de",
                },
            )
        )
        self.assertIsNone(
            line_correction(
                "Je vais bien.",
                {
                    "mistake": True,
                    "better": "Je vais très bien.",
                    "explanation": "No mistake here.",
                },
            )
        )
        self.assertEqual(
            line_correction(
                "Tu as passé ton journée ?",
                {
                    "mistake": True,
                    "better": "Tu as passé ta journée ?",
                    "explanation": "Journée is feminine.",
                },
            )["better"],
            "Tu as passé ta journée ?",
        )


class TutorLanguageAndSpeechTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("speaker@example.com", "StrongPass123!")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="J'aime le football.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_french_call_greets_and_transcribes_in_french(self, _post, transcribe):
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart"
        )

        self.assertEqual(response.status_code, 201)
        conversation = Conversation.objects.get(id=response.data["conversation_id"])
        self.assertEqual(conversation.language, "fr")
        self.assertEqual(
            conversation.turns.order_by("created_at", "id").first().content, LANGUAGES["fr"].opening
        )
        self.assertEqual(transcribe.call_args.args[1], "fr")

    def test_unknown_language_is_rejected(self):
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post(
            "/api/tutor/voice/", {"audio": audio, "language": "xx"}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)

    @patch.object(TutorSpeechView.synthesizer, "synthesize", return_value=b"RIFFfake-wav")
    def test_speech_returns_audio_in_requested_language(self, synthesize):
        response = self.client.get("/api/tutor/speech/", {"text": "Bonjour !", "language": "fr"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "audio/wav")
        self.assertEqual(response.content, b"RIFFfake-wav")
        synthesize.assert_called_once_with("Bonjour !", "fr", "normal")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("speech offline"))
    def test_speech_reports_unavailable_service(self, _post):
        response = self.client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
        self.assertEqual(response.status_code, 503)

    def test_speech_requires_login(self):
        self.client.credentials()
        response = self.client.get("/api/tutor/speech/", {"text": "Salut", "language": "fr"})
        self.assertEqual(response.status_code, 401)

    def test_removed_language_is_rejected(self):
        response = self.client.get("/api/tutor/speech/", {"text": "Hallo", "language": "de"})
        self.assertEqual(response.status_code, 400)


class ScoringTests(TestCase):
    def test_score_uses_corrections_length_and_variety(self):
        lines = [
            "I goed to the park yesterday with my friends",
            "We played football and ate ice cream",
        ]
        score = score_conversation(lines, {"corrections": [{"original": "goed"}], "reviewed": True})

        self.assertEqual(score["replies"], 2)
        self.assertEqual(score["words"], 16)
        self.assertEqual(score["accuracy"], 70)  # one of two replies corrected
        self.assertEqual(score["fluency"], 67)  # 8 words per reply vs target 12
        self.assertEqual(
            score["overall"], round(70 * 0.5 + score["fluency"] * 0.25 + score["vocabulary"] * 0.25)
        )

    def test_accuracy_is_unknown_without_ai_review(self):
        score = score_conversation(
            ["Bonjour, je m'appelle Anna."], {"corrections": [], "reviewed": False}
        )
        self.assertIsNone(score["accuracy"])
        self.assertEqual(score["words"], 4)
        self.assertEqual(score["overall"], round((score["fluency"] + score["vocabulary"]) / 2))
