"""Tests for the quick corrections from the grammar checker, with LanguageTool faked."""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from tutor.grammar import quick_corrections
from tutor.models import Conversation
from tutor.services import Tutor

LINES = ["She don't like it.", "I like music.", "He gave me an advice."]


@pytest.fixture(autouse=True)
def checker(settings):
    """Turn the grammar checker on."""
    settings.LANGUAGETOOL_URL = "http://languagetool.test"


def checked(*fixes):
    """Fake LanguageTool: (wrong words, "first|second" suggestion) pairs, found in the text it receives."""

    def post(url, data, timeout):
        response = MagicMock()
        response.json.return_value = {
            "matches": [
                {
                    "offset": data["text"].index(wrong),
                    "length": len(wrong),
                    "replacements": [{"value": value} for value in right.split("|") if value],
                    "message": "Long rule.",
                    "shortMessage": "Rule",
                }
                for wrong, right in fixes
            ]
        }
        return response

    return post


@patch("tutor.grammar.httpx.post")
def test_fixes_are_put_into_the_right_lines(post):
    """Verify one request checks all lines and each fix lands in its own line."""
    post.side_effect = checked(("don't", "doesn't"), ("an advice", "advice"))

    found = quick_corrections("en", LINES)

    assert {number: item["better"] for number, item in found.items()} == {
        0: "She doesn't like it.",
        2: "He gave me advice.",
    }
    assert found[0]["mistakes"] == [
        {"wrong": "don't", "right": "doesn't", "why": "Rule", "category": "Other"}
    ]
    assert post.call_count == 1
    assert post.call_args.kwargs["data"]["language"] == "en-US"


@patch("tutor.grammar.httpx.post")
def test_several_fixes_in_one_line(post):
    """Verify fixes of different lengths do not move each other, and overlaps are skipped."""
    post.side_effect = checked(("don't", "doesn't"), ("don't like", "dislikes"), ("it", "them"))

    found = quick_corrections("en", ["She don't like it when we are late."])

    assert found[0]["better"] == "She doesn't like them when we are late."
    assert len(found[0]["mistakes"]) == 2


@patch("tutor.grammar.httpx.post")
def test_positions_are_right_after_an_emoji(post):
    """Verify an emoji, which LanguageTool counts as two characters, moves nothing."""
    post.side_effect = checked(("don't", "doesn't"))

    found = quick_corrections("en", ["Nice 😀 day.", "She don't like it."])

    assert found[1]["better"] == "She doesn't like it."


@pytest.mark.parametrize("fix", [("music.", "music!"), ("music", ""), ("I like", "i like")])
@patch("tutor.grammar.httpx.post")
def test_punctuation_capitals_and_empty_suggestions_are_ignored(post, fix):
    """Verify only a change of words is a correction: the text comes from speech."""
    post.side_effect = checked(fix)

    assert quick_corrections("en", LINES) == {}


@patch("tutor.grammar.httpx.post", side_effect=httpx.ConnectError("off"))
def test_no_corrections_when_the_checker_is_not_there(post, settings):
    """Verify a stopped or unused checker never breaks a review."""
    assert quick_corrections("en", LINES) == {}
    settings.LANGUAGETOOL_URL = ""
    assert quick_corrections("en", LINES) == {}
    assert post.call_count == 1


@pytest.fixture
def call(user):
    """Create a call with two learner lines, one of them with a mistake."""
    call = Conversation.objects.create(user=user, language="en")
    call.turns.create(role="assistant", content="Hello!")
    call.turns.create(role="user", content="I like music.")
    call.turns.create(role="user", content="She don't like it.")
    return call


@pytest.mark.django_db
@patch("tutor.grammar.httpx.post")
def test_quick_corrections_of_a_call(post, auth_client, api_client, call):
    """Verify the learner gets the corrections of their own call only."""
    post.side_effect = checked(("don't", "doesn't"))
    url = f"/api/tutor/conversations/{call.id}/quick-corrections/"

    data = auth_client.get(url).data

    assert [item["better"] for item in data["corrections"]] == ["She doesn't like it."]
    assert api_client.get(url).status_code == 401
    other = type(call.user).objects.create_user("other@example.com", "StrongPass123!")
    api_client.force_authenticate(other)
    assert api_client.get(url).status_code == 404


@pytest.mark.django_db
@patch("tutor.grammar.httpx.post")
def test_the_ai_gets_the_corrections_as_hints(post, call, settings):
    """Verify the review request names the suggestion at its line and says how to use it."""
    settings.LLM_PROVIDER = "openrouter"
    post.side_effect = checked(("don't", "doesn't"))
    empty = json.dumps({"corrections": [], "title": "", "summary": ""})

    with patch.object(Tutor, "_chat", return_value=empty) as chat:
        feedback = Tutor().feedback(call)

    assert (feedback["reviewed"], feedback["corrections"]) == (True, [])  # the AI decides
    system, lines = next(
        c.args[0] for c in chat.call_args_list if "reviewing" in c.args[0][0]["content"]
    )
    assert "suggestions from a grammar checker" in system["content"]
    first, second = lines["content"].split("\n2. ")
    assert "grammar checker" not in first
    assert "(grammar checker: don't -> doesn't)" in second


@pytest.mark.django_db
@patch("tutor.grammar.httpx.post")
def test_the_quick_corrections_stay_when_the_ai_fails(post, call, settings):
    """Verify the learner still gets something, not marked as a full review."""
    settings.LLM_PROVIDER = "openrouter"
    post.side_effect = checked(("don't", "doesn't"))

    with patch.object(Tutor, "_chat", side_effect=httpx.ConnectError("busy")):
        feedback = Tutor().feedback(call)

    assert not feedback["reviewed"]
    assert [item["better"] for item in feedback["corrections"]] == ["She doesn't like it."]


@pytest.mark.parametrize(
    ("line", "fix", "better"),
    [
        ("Je suis 40 ans.", ("suis", "ai"), "J'ai 40 ans."),
        (
            "Si j'aurais le temps, je voyagerais plus.",
            ("aurais", "ai|avais"),
            "Si j'avais le temps, je voyagerais plus.",
        ),
        ("C'est une bon idée.", ("bon idée", "bonne idée|bonnes idées"), "C'est une bonne idée."),
    ],
)
@patch("tutor.grammar.httpx.post")
def test_french_fixes_are_correct_french(post, line, fix, better):
    """Verify "je" is shortened before a vowel and the fitting suggestion is chosen."""
    post.side_effect = checked(fix)

    assert quick_corrections("fr", [line])[0]["better"] == better
