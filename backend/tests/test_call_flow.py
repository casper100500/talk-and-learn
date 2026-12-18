"""Tests for the flow of a call: messages, voice turns, goodbye and finish."""

from unittest.mock import MagicMock, patch

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tutor.corrections import says_goodbye
from tutor.languages import LANGUAGES
from tutor.models import Conversation, ConversationTurn, ModelRun
from tutor.services import FAREWELL_MESSAGE, OPENING_MESSAGE, Tutor
from tutor.views import TutorFinishView, TutorTranscribeView, TutorVoiceView

pytestmark = pytest.mark.django_db


def talk(client, count, conversation_id=None):
    """Send `count` voice turns in one call and return the data of each response."""
    responses = []
    for _ in range(count):
        data = {"audio": SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")}
        if conversation_id:
            data["conversation_id"] = conversation_id
        response = client.post("/api/tutor/voice/", data, format="multipart")
        assert response.status_code == 201
        conversation_id = response.data["conversation_id"]
        responses.append(response.data)
    return responses


@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_tutor_fallback_keeps_the_flow_usable(_post, auth_client):
    """Verify a message is saved and gets a marked fallback reply when the model is offline."""
    response = auth_client.post(
        "/api/tutor/messages/",
        {"message": "I go to cinema yesterday."},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["provider"] == "fallback"
    assert Conversation.objects.count() == 1
    assert ConversationTurn.objects.count() == 3
    first_turn = ConversationTurn.objects.order_by("created_at", "id").first()
    assert first_turn.role == "assistant"
    assert first_turn.content == OPENING_MESSAGE
    # the end-of-call check and the reply
    assert list(ModelRun.objects.order_by("id").values_list("purpose", flat=True)) == [
        "decision",
        "reply",
    ]


@patch.object(
    TutorVoiceView.transcriber, "transcribe", return_value="I visited my friend yesterday."
)
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_voice_turn_returns_transcript_and_progress(_post, _transcribe, auth_client):
    """Verify a voice turn returns the transcript and the progress of the call."""
    audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
    response = auth_client.post("/api/tutor/voice/", {"audio": audio}, format="multipart")

    assert response.status_code == 201
    assert response.data["transcript"] == "I visited my friend yesterday."
    assert response.data["turn_count"] == 1
    assert not response.data["completed"]
    assert ConversationTurn.objects.filter(role="user").count() == 1


@patch.object(
    TutorFinishView.tutor, "feedback", return_value={"summary": "Nice chat.", "corrections": []}
)
@patch.object(TutorVoiceView.transcriber, "transcribe", return_value="I want to talk about music.")
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_finish_ends_call_early_with_review(_post, _transcribe, _feedback, auth_client):
    """Verify finishing a call early returns its review and marks it completed."""
    audio = SimpleUploadedFile("answer.m4a", b"fake audio", content_type="audio/mp4")
    conversation_id = auth_client.post(
        "/api/tutor/voice/", {"audio": audio}, format="multipart"
    ).data["conversation_id"]

    response = auth_client.post(f"/api/tutor/conversations/{conversation_id}/finish/")

    assert response.status_code == 200
    assert response.data["feedback"]["summary"] == "Nice chat."
    assert [turn["role"] for turn in response.data["turns"]] == ["assistant", "user", "assistant"]
    assert response.data["turns"][0]["content"] == OPENING_MESSAGE
    assert Conversation.objects.get(id=conversation_id).completed_at is not None


@patch.object(
    TutorVoiceView.transcriber,
    "transcribe",
    side_effect=["I like football."] * 7 + ["It was nice talking to you, I have to go now. Bye!"],
)
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_call_has_no_fixed_length_and_goodbye_ends_it(_post, _transcribe, auth_client):
    """Verify a call has no fixed length and ends when the learner says goodbye."""
    responses = talk(auth_client, 8)
    conversation_id = responses[0]["conversation_id"]

    assert not any(item["completed"] for item in responses[:7])  # no limit after 5 replies
    last = responses[7]
    assert last["completed"]
    assert last["reply"] == FAREWELL_MESSAGE  # Mira answers the goodbye before the review
    assert last["score"]["replies"] == 8
    assert last["score"]["accuracy"] is None  # Ollama offline, so no AI review
    # opening + 8 learner turns + 7 replies + the goodbye
    assert ConversationTurn.objects.filter(conversation_id=conversation_id).count() == 17
    runs = ModelRun.objects.filter(conversation_id=conversation_id)
    assert runs.filter(purpose="decision").count() == 8  # every message is checked
    assert runs.filter(purpose="farewell").count() == 1
    assert runs.get(purpose="farewell").provider == "fallback"


@patch.object(
    TutorVoiceView.transcriber,
    "transcribe",
    return_value="Salut, ça va bien. Je voudrais parler de musique.",
)
@patch("tutor.services.httpx.post")
def test_ollama_reply_is_used_while_learner_keeps_talking(post, _transcribe, auth_client):
    """Verify the model's reply is used and the end check sees the learner's message."""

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
    response = auth_client.post(
        "/api/tutor/voice/", {"audio": audio, "language": "fr"}, format="multipart"
    )

    assert not response.data["completed"]
    assert response.data["reply"] == "Super ! Quelle musique écoutes-tu ?"
    decision_request = next(
        c.kwargs["json"] for c in post.call_args_list if c.kwargs["json"].get("format")
    )
    assert decision_request["format"] == "json"
    assert "Salut, ça va bien" in decision_request["messages"][-1]["content"]


@patch.object(TutorTranscribeView.transcriber, "transcribe", return_value="Bonjour Mira")
def test_transcribe_step_returns_the_text_and_its_time(transcribe, auth_client):
    """Verify the transcribe step returns the text and its server time."""
    audio = SimpleUploadedFile("a.m4a", b"fake", content_type="audio/mp4")
    response = auth_client.post(
        "/api/tutor/transcribe/", {"audio": audio, "language": "fr"}, format="multipart"
    )
    assert response.status_code == 200
    assert response.data["transcript"] == "Bonjour Mira"
    assert isinstance(response.data["server_ms"], int)
    assert transcribe.call_args.args[1] == "fr"


@patch.object(Tutor, "feedback", return_value={"summary": "s", "corrections": [], "reviewed": True})
@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_goodbye_answers_first_and_the_review_follows_on_finish(_post, feedback, auth_client):
    """Verify a goodbye is answered at once and the review is written later, on finish."""
    response = auth_client.post(
        "/api/tutor/messages/",
        {"message": "Merci, au revoir !", "language": "fr", "defer_review": True},
        format="json",
    )
    assert response.data["completed"]
    assert response.data["feedback"] is None
    feedback.assert_not_called()
    finish = auth_client.post(
        f"/api/tutor/conversations/{response.data['conversation_id']}/finish/"
    )
    assert finish.data["feedback"]["summary"] == "s"


@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_message_reports_server_time(_post, auth_client):
    """Verify a message response reports the server time."""
    response = auth_client.post(
        "/api/tutor/messages/", {"message": "Hello Mira", "language": "en"}, format="json"
    )
    assert response.status_code == 201
    assert isinstance(response.data["server_ms"], int)


@patch("tutor.services.httpx.post")
def test_ollama_decides_whether_the_learner_wants_to_stop(post, user):
    """Verify the model decides whether the learner wants to stop, with phrases as fallback."""
    conversation = Conversation.objects.create(user=user, language="fr")
    tutor = Tutor()
    post.return_value.json.return_value = {"message": {"content": '{"end": true}'}}
    assert tutor.wants_to_end(conversation, "Bon, je suis fatigué, on s'arrête là.").end
    post.return_value.json.return_value = {"message": {"content": '{"end": false}'}}
    decision = tutor.wants_to_end(conversation, "Hier je devais partir tôt au travail.")
    assert not decision.end
    assert decision.provider == "ollama"
    # An unusable answer falls back to the goodbye phrases.
    post.return_value.json.return_value = {"message": {"content": '{"end": "maybe"}'}}
    decision = tutor.wants_to_end(conversation, "Merci beaucoup, au revoir !")
    assert decision.end
    assert decision.provider == "fallback"


def test_goodbye_phrases_match_whole_words():
    """Verify goodbye phrases match whole words only."""
    phrases = LANGUAGES["fr"].goodbye_phrases
    assert says_goodbye("Bon, c’est tout pour aujourd’hui, au revoir.", phrases)
    assert not says_goodbye("Je voudrais parler de la radio.", phrases)
    assert not says_goodbye("Hier je devais partir tôt.", phrases)
    assert not says_goodbye("Let's talk about my hobby.", LANGUAGES["en"].goodbye_phrases)
    assert not says_goodbye(
        "I don't have enough time to see the results.", LANGUAGES["en"].goodbye_phrases
    )
