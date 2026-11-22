from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.authtoken.models import Token
from django.test import TestCase
from rest_framework.test import APITestCase

from .models import Conversation, ConversationTurn, ModelRun
from .languages import LANGUAGES
from .scoring import score_conversation
from .services import CONTINUE_INSTRUCTION, FAREWELL_MESSAGE, OPENING_MESSAGE, EndDecision, OllamaTutor, says_goodbye
from .views import TutorFinishView, TutorSpeechView, TutorVoiceView


class TutorTests(APITestCase):
    def setUp(self):
        self.user = user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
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
        self.assertEqual(ModelRun.objects.count(), 1)

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="I visited my friend yesterday.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_voice_turn_returns_transcript_and_progress(self, _post, _transcribe):
        audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
        response = self.client.post("/api/tutor/voice/", {"audio": audio}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["transcript"], "I visited my friend yesterday.")
        self.assertEqual(response.data["turn_count"], 1)
        self.assertEqual(response.data["max_turns"], 5)
        self.assertFalse(response.data["completed"])
        self.assertEqual(ConversationTurn.objects.filter(role="user").count(), 1)


    @patch.object(TutorFinishView.tutor, "feedback", return_value={"summary": "Nice chat.", "corrections": []})
    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="I want to talk about music.")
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
        side_effect=["I like football."] * 5 + ["That's all for today, bye!"],
    )
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_mira_asks_to_continue_and_goodbye_ends_with_review(self, post, _transcribe):
        responses = self.talk(6)
        conversation_id = responses[0]["conversation_id"]

        self.assertFalse(any(item["check_in"] for item in responses[:4]))
        check_in = responses[4]
        self.assertTrue(check_in["check_in"])
        self.assertFalse(check_in["completed"])
        self.assertEqual(check_in["reply"], LANGUAGES["en"].check_in)  # Ollama offline: fixed line
        self.assertEqual(post.call_args_list[4].kwargs["json"]["messages"][-1]["role"], "system")

        last = responses[5]
        self.assertEqual(last["decision"], "end")
        self.assertTrue(last["completed"])
        self.assertEqual(last["reply"], FAREWELL_MESSAGE)  # Mira says goodbye before the review
        self.assertEqual(last["score"]["replies"], 6)
        self.assertIsNone(last["score"]["accuracy"])  # Ollama offline, so no AI review
        # opening + 6 learner turns + 6 Mira lines (5 replies and the goodbye)
        self.assertEqual(ConversationTurn.objects.filter(conversation_id=conversation_id).count(), 13)
        decision_run = ModelRun.objects.get(conversation_id=conversation_id, purpose="decision")
        self.assertEqual(decision_run.provider, "fallback")

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="Oui, je veux parler de mon voyage.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_wish_to_continue_adds_another_round(self, post, _transcribe):
        responses = self.talk(5)
        conversation_id = responses[0]["conversation_id"]
        with patch.object(
            TutorVoiceView.tutor, "wants_to_end", return_value=EndDecision(end=False, provider="ollama", latency_ms=5, success=True)
        ):
            answer = self.talk(1, conversation_id)[0]

        self.assertEqual(answer["decision"], "continue")
        self.assertFalse(answer["completed"])
        self.assertEqual(answer["max_turns"], 11)  # 5 more replies after the answer
        self.assertEqual(post.call_args.kwargs["json"]["messages"][-1]["content"], CONTINUE_INSTRUCTION)
        later = self.talk(5, conversation_id)
        self.assertFalse(any(item["check_in"] for item in later[:4]))
        self.assertTrue(later[4]["check_in"])
        self.assertEqual(later[4]["turn_count"], 11)

    @patch("tutor.services.httpx.post")
    def test_ollama_decides_whether_the_learner_wants_to_stop(self, post):
        conversation = Conversation.objects.create(user=self.user, language="fr")
        tutor = OllamaTutor()
        post.return_value.json.return_value = {"message": {"content": '{"end": true}'}}
        self.assertTrue(tutor.wants_to_end(conversation, "Non, je suis fatigué, on arrête là.").end)
        post.return_value.json.return_value = {"message": {"content": '{"end": false}'}}
        decision = tutor.wants_to_end(conversation, "Au revoir ? Non, je veux continuer !")
        self.assertFalse(decision.end)
        self.assertEqual(decision.provider, "ollama")
        # An unusable answer falls back to the goodbye phrases.
        post.return_value.json.return_value = {"message": {"content": '{"end": "maybe"}'}}
        decision = tutor.wants_to_end(conversation, "Non merci, c’est tout.")
        self.assertTrue(decision.end)
        self.assertEqual(decision.provider, "fallback")

    def test_goodbye_phrases_match_whole_words(self):
        phrases = LANGUAGES["de"].goodbye_phrases
        self.assertTrue(says_goodbye("Nein danke, das war's für heute.", phrases))
        self.assertFalse(says_goodbye("Ich möchte über Gewichtheben sprechen.", phrases))
        self.assertFalse(says_goodbye("Let's talk about my hobby.", LANGUAGES["en"].goodbye_phrases))

    @patch.object(TutorVoiceView.transcriber, "transcribe", return_value="J'aime le football.")
    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_french_call_greets_and_transcribes_in_french(self, _post, transcribe):
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post("/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart")

        self.assertEqual(response.status_code, 201)
        conversation = Conversation.objects.get(id=response.data["conversation_id"])
        self.assertEqual(conversation.language, "fr")
        self.assertEqual(conversation.turns.order_by("created_at", "id").first().content, LANGUAGES["fr"].opening)
        self.assertEqual(transcribe.call_args.args[1], "fr")

    def test_unknown_language_is_rejected(self):
        audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
        response = self.client.post("/api/tutor/voice/", {"audio": audio, "language": "xx"}, format="multipart")
        self.assertEqual(response.status_code, 400)


    @patch.object(TutorSpeechView.synthesizer, "synthesize", return_value=b"RIFFfake-wav")
    def test_speech_returns_audio_in_requested_language(self, synthesize):
        response = self.client.get("/api/tutor/speech/", {"text": "Bonjour !", "language": "fr"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "audio/wav")
        self.assertEqual(response.content, b"RIFFfake-wav")
        synthesize.assert_called_once_with("Bonjour !", "fr")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("speech offline"))
    def test_speech_reports_unavailable_service(self, _post):
        response = self.client.get("/api/tutor/speech/", {"text": "Hallo", "language": "de"})
        self.assertEqual(response.status_code, 503)

    def test_speech_requires_login(self):
        self.client.credentials()
        response = self.client.get("/api/tutor/speech/", {"text": "Hallo", "language": "de"})
        self.assertEqual(response.status_code, 401)

class ScoringTests(TestCase):
    def test_score_uses_corrections_length_and_variety(self):
        lines = ["I goed to the park yesterday with my friends", "We played football and ate ice cream"]
        score = score_conversation(lines, {"corrections": [{"original": "goed"}], "reviewed": True})

        self.assertEqual(score["replies"], 2)
        self.assertEqual(score["words"], 16)
        self.assertEqual(score["accuracy"], 70)  # one of two replies corrected
        self.assertEqual(score["fluency"], 67)  # 8 words per reply vs target 12
        self.assertEqual(score["overall"], round(70 * 0.5 + score["fluency"] * 0.25 + score["vocabulary"] * 0.25))

    def test_accuracy_is_unknown_without_ai_review(self):
        score = score_conversation(["Bonjour, je m'appelle Anna."], {"corrections": [], "reviewed": False})
        self.assertIsNone(score["accuracy"])
        self.assertEqual(score["words"], 4)
        self.assertEqual(score["overall"], round((score["fluency"] + score["vocabulary"]) / 2))
