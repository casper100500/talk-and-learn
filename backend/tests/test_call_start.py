"""Tests for starting a call, the list of recent calls, and silent recordings."""

from datetime import timedelta
from unittest.mock import patch

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from tutor.languages import get_language
from tutor.models import Conversation, ModelRun
from tutor.services import Tutor
from tutor.speech import WhisperTranscriber

pytestmark = pytest.mark.django_db


@patch.object(Tutor, "_chat", return_value="Salut ! On parle de cuisine ou de voyages ?")
def test_mira_opens_with_a_written_greeting_and_topics(chat, auth_client):
    """Verify Mira opens with a model-written greeting that is saved as the first turn."""
    response = auth_client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
    assert response.status_code == 201
    assert response.data["opening"] == "Salut ! On parle de cuisine ou de voyages ?"
    call = Conversation.objects.get(id=response.data["conversation_id"])
    assert call.turns.get().content == response.data["opening"]
    assert call.model_runs.get().purpose == ModelRun.Purpose.OPENING
    assert "then suggest today's topic" in chat.call_args.args[0][0]["content"]


@patch("tutor.services.httpx.post", side_effect=httpx.ConnectError("offline"))
def test_offline_falls_back_to_the_fixed_greeting(_post, auth_client):
    """Verify the fixed greeting is used when the model is offline."""
    response = auth_client.post("/api/tutor/calls/start/", {"language": "fr"}, format="json")
    assert response.data["opening"] == get_language("fr").opening
    assert response.data["provider"] == "fallback"
    assert Conversation.objects.get(id=response.data["conversation_id"]).completed_at is None


def test_recent_finished_calls_of_the_language_newest_first(auth_client, user):
    """Verify only finished calls of the language are listed, newest first."""
    older = Conversation.objects.create(
        user=user,
        language="fr",
        completed_at=timezone.now() - timedelta(days=1),
        memory="Talked about Luigi.",
    )
    older.turns.create(role="user", content="Je préfère Luigi.")
    newer = Conversation.objects.create(
        user=user,
        language="fr",
        completed_at=timezone.now(),
        feedback={
            "reviewed": True,
            "title": "Les jeux vidéo",
            "corrections": [{"original": "a", "better": "b", "mistakes": [{}, {}]}],
        },
    )
    newer.turns.create(role="user", content="Je vais au maison.")
    Conversation.objects.create(user=user, language="fr")  # unfinished: not listed
    Conversation.objects.create(
        user=user, language="en", completed_at=timezone.now()
    )  # other language

    calls = auth_client.get("/api/tutor/conversations/?language=fr").data["calls"]
    assert [c["id"] for c in calls] == [newer.id, older.id]
    assert (calls[0]["title"], calls[0]["mistakes"], calls[0]["replies"]) == (
        "Les jeux vidéo",
        2,
        1,
    )
    assert calls[1]["title"] == "Je préfère Luigi."


def test_silence_is_reported_as_no_speech_not_as_a_failure(auth_client):
    """Verify silence is reported as 'no speech', not as a server failure."""
    silence = httpx.HTTPStatusError(
        "422", request=httpx.Request("POST", "http://speech"), response=httpx.Response(422)
    )
    with patch.object(WhisperTranscriber, "transcribe", side_effect=silence):
        response = auth_client.post(
            "/api/tutor/transcribe/",
            {
                "audio": SimpleUploadedFile("a.m4a", b"0" * 64, content_type="audio/mp4"),
                "language": "fr",
            },
        )
    assert (response.status_code, response.data["detail"]) == (422, "No speech heard.")
