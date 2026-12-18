from datetime import timedelta
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from practice.services import save_mistake

from .memory import build_briefing
from .models import Conversation, ConversationTurn
from .services import OllamaTutor
from .views import TutorFinishView, complete_conversation


class MemoryTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("learner@example.com", "StrongPass123!")
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def finished_call(self, language, memory, days_ago):
        return Conversation.objects.create(
            user=self.user,
            language=language,
            memory=memory,
            completed_at=timezone.now() - timedelta(days=days_ago),
        )

    def test_briefing_has_recent_notes_and_weak_points(self):
        self.finished_call("fr", "Talked about Chérie FM; listens in the morning.", 3)
        self.finished_call("en", "Owns a Hyundai and a VW Transporter; sold a Renault.", 1)
        self.finished_call("fr", "", 0)  # no note: not included
        save_mistake(self.user, "fr", "Tu as passé ton journée ?", "Tu as passé ta journée ?")
        save_mistake(
            self.user, "en", "She don't like coffee.", "She doesn't like coffee."
        )  # other language

        briefing = build_briefing(self.user, "fr")

        self.assertLess(
            briefing.index("Hyundai"), briefing.index("Chérie FM")
        )  # newest first, any language
        self.assertIn('"Tu as passé ton journée ?" should be "Tu as passé ta journée ?"', briefing)
        self.assertNotIn("coffee", briefing)

    def test_no_briefing_for_a_new_learner(self):
        # Only how to speak at the learner's level: nothing to remember yet.
        self.assertTrue(build_briefing(self.user, "en").startswith("The learner is intermediate"))
        self.assertNotIn("remember", build_briefing(self.user, "en"))

    @patch("tutor.services.httpx.post")
    def test_mira_gets_the_briefing_but_not_her_own_current_call(self, post):
        self.finished_call("fr", "Loves fishing for pike.", 2)
        current = Conversation.objects.create(
            user=self.user, language="fr", memory="should not appear"
        )
        ConversationTurn.objects.create(conversation=current, role="user", content="Salut !")
        post.return_value.json.return_value = {
            "message": {"content": "Salut ! Tu es allé à la pêche ?"}
        }

        OllamaTutor().reply(current)

        system = post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertIn("Loves fishing for pike.", system)
        self.assertNotIn("should not appear", system)

    @patch.object(TutorFinishView.tutor, "remember", return_value="Talked about radio shows.")
    @patch.object(
        TutorFinishView.tutor,
        "feedback",
        return_value={"summary": "ok", "corrections": [], "reviewed": True},
    )
    def test_finished_call_keeps_a_memory_note(self, _feedback, _remember):
        call = Conversation.objects.create(user=self.user, language="fr")
        complete_conversation(call, TutorFinishView.tutor)
        call.refresh_from_db()
        self.assertEqual(call.memory, "Talked about radio shows.")

    @patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_memory_note_is_empty_when_ollama_is_offline(self, _post):
        call = Conversation.objects.create(user=self.user, language="fr")
        ConversationTurn.objects.create(conversation=call, role="user", content="J'aime la pêche.")
        self.assertEqual(OllamaTutor().remember(call), "")

    def test_learner_can_see_and_forget_the_memory(self):
        self.finished_call("fr", "Talked about Chérie FM.", 1)
        save_mistake(self.user, "fr", "Je suis 20 ans.", "J'ai 20 ans.")

        data = self.client.get("/api/tutor/memory/?language=fr").data
        self.assertEqual([note["memory"] for note in data["notes"]], ["Talked about Chérie FM."])
        self.assertEqual(data["weak_points"][0]["better"], "J'ai 20 ans.")

        self.assertEqual(self.client.delete("/api/tutor/memory/").data, {"forgotten": 1})
        self.assertEqual(self.client.get("/api/tutor/memory/?language=fr").data["notes"], [])
