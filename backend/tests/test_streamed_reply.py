"""Tests for Mira's reply sent sentence by sentence, and for the log of turn times."""

import json
from unittest.mock import patch

import httpx
import pytest

from tutor.models import Conversation, ConversationTurn, ModelRun, TurnTiming
from tutor.services import EndDecision, Tutor, split_sentences

# The reply is written in worker threads, which see only committed rows.
pytestmark = pytest.mark.django_db(transaction=True)

PIECES = ["Nice! ", "On dit plutôt « je suis allé ». ", "Et après, ", "tu as fait quoi ?"]
SENTENCES = ["Nice! On dit plutôt « je suis allé ».", "Et après, tu as fait quoi ?"]


class StreamingClient:
    """A fake provider that writes its answer in pieces."""

    provider = "openai"
    reviews_whole_call = True
    fail_after: int | None = None

    def chat_stream(self, messages, *, timeout, model, purpose="chat"):
        for number, piece in enumerate(PIECES):
            if number == self.fail_after:
                raise httpx.ReadError("connection lost")
            yield piece


@pytest.fixture
def client():
    """Use the fake provider, with a learner who is not leaving."""
    client = StreamingClient()
    staying = EndDecision(end=False, provider="openai", latency_ms=5, success=True)
    with (
        patch("tutor.services.get_client", return_value=client),
        patch.object(Tutor, "_decide", return_value=staying),
    ):
        yield client


def send(auth_client, **extra):
    """Send one streamed message and return the events of the answer."""
    response = auth_client.post(
        "/api/tutor/messages/",
        {"message": "Hier j'ai allé au cinéma.", "language": "fr", "stream": True, **extra},
        format="json",
    )
    assert response.status_code == 201
    return [json.loads(line) for line in b"".join(response.streaming_content).splitlines()]


def test_sentences_are_cut_at_their_end():
    """Verify short pieces join the next sentence and the rest waits for more text."""
    assert split_sentences("Oh! That is nice. And th") == (["Oh! That is nice."], "And th")
    assert split_sentences("She said “no.” Then she left. Ok.", last=True) == (
        ["She said “no.”", "Then she left. Ok."],
        "",
    )
    assert split_sentences("It costs 3.50 euros", last=True) == (["It costs 3.50 euros"], "")


def test_each_sentence_comes_before_the_result(client, auth_client):
    """Verify the phone gets Mira's sentences one by one, then the usual result."""
    events = send(auth_client)

    assert [e["text"] for e in events[:-1]] == SENTENCES
    done = events[-1]
    assert done["type"] == "done"
    assert done["reply"] == "".join(PIECES)
    assert (done["completed"], done["turn_count"], done["provider"]) == (False, 1, "openai")
    assert ConversationTurn.objects.last().content == "".join(PIECES)
    assert list(ModelRun.objects.order_by("id").values_list("purpose", "success")) == [
        ("decision", True),
        ("reply", True),
    ]


def test_a_broken_answer_keeps_what_mira_said(client, auth_client):
    """Verify a connection lost in the middle saves the sentences already spoken."""
    client.fail_after = 3

    events = send(auth_client)

    assert [e["text"] for e in events[:-1]] == [SENTENCES[0]]
    assert events[-1]["reply"] == SENTENCES[0]
    assert ModelRun.objects.filter(purpose="reply", success=False).exists()


def test_no_answer_gives_the_marked_fallback(client, auth_client):
    """Verify a model that gives nothing is replaced by the fallback line, spoken too."""
    client.fail_after = 0

    events = send(auth_client)

    assert events[-1]["provider"] == "fallback"
    assert " ".join(e["text"] for e in events[:-1]) == events[-1]["reply"]


def test_a_goodbye_is_answered_with_the_farewell_only(client, auth_client):
    """Verify nothing of the normal reply is spoken when the learner is leaving."""
    leaving = EndDecision(end=True, provider="openai", latency_ms=5, success=True)
    with (
        patch.object(Tutor, "_decide", return_value=leaving),
        patch.object(Tutor, "_chat", return_value="Au revoir ! À bientôt."),
    ):
        events = send(auth_client)

    assert [e["text"] for e in events[:-1]] == ["Au revoir ! À bientôt."]
    assert events[-1]["completed"] is True
    assert Conversation.objects.get().completed_at is None  # the review comes with finish


def test_a_provider_without_pieces_still_gives_sentences(auth_client, settings):
    """Verify a whole answer is cut into sentences, so the voice can start with the first."""
    settings.LLM_PROVIDER = "openrouter"
    staying = EndDecision(end=False, provider="openrouter", latency_ms=5, success=True)
    with (
        patch.object(Tutor, "_decide", return_value=staying),
        patch.object(Tutor, "_chat", return_value="".join(PIECES)),
    ):
        events = send(auth_client)

    assert [e["text"] for e in events[:-1]] == SENTENCES


def test_turn_times_are_saved_for_the_own_call_only(auth_client, api_client, user):
    """Verify the phone's report of a turn is saved with its call."""
    call = Conversation.objects.create(user=user, language="fr")
    times = {
        "total_ms": 4200,
        "upload_ms": 300,
        "whisper_ms": 1500,
        "first_sentence_ms": 1400,
        "reply_ms": 3100,
        "voice_ms": 900,
        "streamed": True,
    }
    url = f"/api/tutor/conversations/{call.id}/timings/"

    assert auth_client.post(url, times, format="json").status_code == 201
    assert TurnTiming.objects.get().total_ms == 4200
    assert auth_client.post(url, {"total_ms": -1}, format="json").status_code == 400
    assert api_client.post(url, times, format="json").status_code == 401
