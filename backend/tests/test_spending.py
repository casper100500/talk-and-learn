"""Tests for the cost of OpenAI requests: the count, the limit, and the card in Settings."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Event
from unittest.mock import MagicMock, patch

import httpx
import pytest

from practice.quizzes import make_quiz
from tutor import openai_costs
from tutor.llm import base, get_client
from tutor.models import AiUsage, Conversation, ConversationTurn, ModelRun, PaidRequest
from tutor.services import Tutor
from tutor.spending import PaidRequestRefused, request_cost, spending_status

pytestmark = pytest.mark.django_db

MESSAGES = [{"role": "user", "content": "Hello"}]
USAGE = {"prompt_tokens": 1000, "completion_tokens": 200}


@pytest.fixture(autouse=True)
def openai_settings(settings):
    """Switch to OpenAI with round prices and a limit of ten cents."""
    settings.LLM_PROVIDER = "openai"
    settings.OPENAI_API_KEY = "test-key"
    settings.OPENAI_URL = "https://openai.test/v1"
    settings.OPENAI_MODEL = "chat-model"
    settings.OPENAI_REVIEW_MODEL = "review-model"
    settings.OPENAI_SPEND_LIMIT_USD = Decimal("0.10")
    settings.OPENAI_KEY_ID = ""
    settings.OPENAI_PRICES = {
        "chat-model": {"input": "1", "cached": "0.1", "cache_write": "2", "output": "5"},
        "review-model": {"input": "10", "cached": "1", "cache_write": "20", "output": "50"},
    }


def completion(content="Hi!", usage=USAGE):
    """Build a fake OpenAI answer; its full model name differs from the requested one."""
    response = MagicMock(status_code=200)
    response.json.return_value = {
        "model": "chat-model-2026",
        "choices": [{"message": {"content": content}}],
        "usage": usage,
    }
    return response


def spend(cost, purpose="chat"):
    """Record an earlier request with this cost."""
    return PaidRequest.objects.create(
        model="chat-model", purpose=purpose, input_tokens=1, output_tokens=1, cost=Decimal(cost)
    )


def test_each_kind_of_token_has_its_own_price():
    """Verify cached and cache-write tokens are not also charged at the full price."""
    usage = {
        "prompt_tokens": 1000,
        "completion_tokens": 200,
        "prompt_tokens_details": {"cached_tokens": 300, "cache_write_tokens": 100},
    }
    # (600 x 1 + 300 x 0.1 + 100 x 2 + 200 x 5) / 1,000,000
    assert request_cost("chat-model", usage) == Decimal("0.00183")
    assert request_cost("unknown-model", usage) is None


@patch("tutor.llm.base.httpx.post")
def test_an_answer_is_recorded_with_its_cost(post):
    """Verify tokens, purpose and cost are saved under the requested model name."""
    post.return_value = completion()

    get_client().chat(MESSAGES, timeout=20, model="chat-model", purpose="review")

    saved = PaidRequest.objects.get()
    assert (saved.model, saved.purpose) == ("chat-model", "review")
    assert (saved.input_tokens, saved.output_tokens) == (1000, 200)
    assert saved.cost == Decimal("0.002")


@patch("tutor.llm.base.httpx.post")
def test_an_unusable_answer_is_paid_too(post):
    """Verify an empty answer is an error for the call but still counted."""
    post.return_value = completion(content=" ")

    with pytest.raises(ValueError):
        get_client().chat(MESSAGES, timeout=20, model="chat-model")

    assert PaidRequest.objects.count() == 1


@patch("tutor.llm.base.httpx.post")
def test_an_answer_after_the_time_limit_is_passed_on_for_counting(post):
    """Verify an answer that comes too late still reaches on_late."""
    response = completion()

    def slow(url, **kwargs):
        release.wait(5)
        return response

    release, arrived = Event(), Event()
    late: list[httpx.Response] = []

    def on_late(answer: httpx.Response) -> None:
        late.append(answer)
        arrived.set()

    post.side_effect = slow

    with pytest.raises(httpx.ReadTimeout):
        base.post_with_deadline("https://openai.test", timeout=0.05, on_late=on_late)
    release.set()

    assert arrived.wait(5)
    assert late == [response]


@patch("tutor.llm.base.httpx.post")
def test_nothing_is_sent_when_the_limit_is_reached(post):
    """Verify the limit stops requests before they are sent or counted."""
    AiUsage.objects.all().delete()  # worker threads of other tests may have left rows
    spend("0.10")

    with pytest.raises(PaidRequestRefused):
        get_client().chat(MESSAGES, timeout=20, model="chat-model")

    post.assert_not_called()
    assert not AiUsage.objects.exists()


@patch("tutor.llm.base.httpx.post")
def test_requests_go_on_without_a_limit(post, settings):
    """Verify limit 0 means no limit, also for a model without a known price."""
    settings.OPENAI_SPEND_LIMIT_USD = Decimal(0)
    spend("5")
    post.return_value = completion()

    get_client().chat(MESSAGES, timeout=20, model="chat-model")
    get_client().chat(MESSAGES, timeout=20, model="new-model")

    assert post.call_count == 2
    assert PaidRequest.objects.get(model="new-model").cost is None


@patch("tutor.llm.base.httpx.post")
def test_a_model_without_a_price_cannot_pass_the_limit(post, auth_client, openai_user, settings):
    """Verify a request that could not be counted is refused, and Settings says why."""
    settings.OPENAI_MODEL = "new-model"

    with pytest.raises(PaidRequestRefused, match="new-model"):
        get_client().chat(MESSAGES, timeout=20, model="new-model")

    post.assert_not_called()
    assert auth_client.get("/api/tutor/ai/").data["spending"]["state"] == "no_price"


# The review runs in worker threads, which see only committed rows.
@pytest.mark.django_db(transaction=True)
@patch("tutor.llm.base.httpx.post")
def test_the_learner_is_told_why_mira_stopped(post, auth_client, openai_user, user):
    """Verify the call start, a reply, the review and a quiz all name the limit."""
    spend("0.10")

    start = auth_client.post("/api/tutor/calls/start/", {"language": "en"}, format="json")
    call = Conversation.objects.get(id=start.data["conversation_id"])
    ConversationTurn.objects.create(conversation=call, role="user", content="I like music.")

    assert "spending limit for this month is reached" in start.data["opening"]
    assert "spending limit for this month is reached" in Tutor().reply(call).content
    feedback = Tutor().feedback(call)
    assert not feedback["reviewed"]
    assert "spending limit for this month is reached" in feedback["summary"]
    with pytest.raises(PaidRequestRefused):
        make_quiz(user, "en", "choice")
    post.assert_not_called()


def test_card_shows_the_amounts(auth_client, openai_user, user):
    """Verify the totals, the average per call and how many more calls fit in the limit."""
    spend("0.010", "chat")
    spend("0.020", "review")
    spend("0.004", "other")
    for _ in range(2):
        call = Conversation.objects.create(user=user, language="en")
        for _ in range(3):  # several requests of one call count as one call
            ModelRun.objects.create(
                conversation=call, provider="openai", model="chat-model", success=True
            )

    data = auth_client.get("/api/tutor/ai/").data["spending"]

    assert data["state"] == "ok"
    assert (data["spent"], data["limit"], data["left"]) == (0.034, 0.1, 0.066)
    assert (data["chat"], data["review"], data["other"]) == (0.01, 0.02, 0.004)
    assert data["today"] == 0.034
    assert data["per_call"] == 0.015
    assert (data["elsewhere"], data["origin"]) == (0, "app")


@pytest.mark.parametrize(
    ("spent", "state"), [("0.079", "ok"), ("0.08", "near"), ("0.10", "reached"), ("0.2", "reached")]
)
def test_card_warns_before_the_limit(auth_client, openai_user, spent, state):
    """Verify the warning starts at 80 percent and the amount left is never negative."""
    spend(spent)

    data = auth_client.get("/api/tutor/ai/").data["spending"]

    assert data["state"] == state
    assert data["left"] >= 0


def test_card_before_the_first_request(auth_client, openai_user):
    """Verify an empty count gives zeros and no averages."""
    data = auth_client.get("/api/tutor/ai/").data["spending"]

    assert (data["spent"], data["left"], data["state"]) == (0, 0.1, "ok")
    assert (data["per_call"], data["practice"]) == (None, None)


def test_no_card_with_another_provider(auth_client, openai_user, settings):
    """Verify free and local providers have no spending card."""
    settings.LLM_PROVIDER = "ollama"

    assert auth_client.get("/api/tutor/ai/").data["spending"] is None


def openai_costs_answer(*days):
    """Build OpenAI's cost report from (day, {key id: amount}) pairs."""
    response = MagicMock(status_code=200)
    response.json.return_value = {
        "data": [
            {
                "start_time": int(day.timestamp()),
                "results": [
                    {"amount": {"currency": "usd", "value": amount}, "api_key_id": key}
                    for key, amount in amounts.items()
                ],
            }
            for day, amounts in days
        ]
    }
    return response


@pytest.fixture
def admin_key(settings):
    """Add the admin key that may read costs."""
    settings.OPENAI_ADMIN_KEY = "test-admin-key"


@pytest.mark.usefixtures("admin_key")
@patch("tutor.openai_costs.httpx.get")
def test_openai_amounts_and_new_requests_are_not_counted_twice(get):
    """Verify a day costs OpenAI's amount or the app's own count, whichever is higher."""
    today = datetime.now(UTC)
    get.return_value = openai_costs_answer((today, {"key_a": 0.02}))
    spend("0.005")
    assert spending_status()["spent"] == Decimal("0.02")
    assert spending_status()["elsewhere"] == Decimal("0.015")

    spend("0.045", "review")  # new requests, which OpenAI does not report yet
    data = spending_status()

    assert (data["spent"], data["today"]) == (Decimal("0.05"), Decimal("0.05"))
    assert (data["elsewhere"], data["origin"]) == (0, "openai")
    assert get.call_count == 1  # the report is kept for a minute
    assert get.call_args.kwargs["headers"] == {"Authorization": "Bearer test-admin-key"}


@pytest.mark.usefixtures("admin_key")
@patch("tutor.openai_costs.httpx.get")
def test_other_keys_can_be_left_out(get, settings):
    """Verify only the app's own key counts when its ID is set."""
    get.return_value = openai_costs_answer((datetime.now(UTC), {"key_a": 0.02, "key_b": 0.03}))
    settings.OPENAI_KEY_ID = "key_a"

    assert spending_status()["spent"] == Decimal("0.02")


@pytest.mark.usefixtures("admin_key")
@patch("tutor.llm.base.httpx.post")
@patch("tutor.openai_costs.httpx.get")
def test_the_limit_includes_what_openai_reports(get, post):
    """Verify spending outside the app also stops requests."""
    get.return_value = openai_costs_answer((datetime.now(UTC), {"key_a": 0.10}))
    assert openai_costs.refresh()

    with pytest.raises(PaidRequestRefused):
        get_client().chat(MESSAGES, timeout=20, model="chat-model")

    post.assert_not_called()


@pytest.mark.usefixtures("admin_key")
@patch("tutor.openai_costs.httpx.get", side_effect=httpx.ConnectError("offline"))
def test_the_own_count_is_used_when_openai_does_not_answer(get):
    """Verify a failed read is shown, keeps the own count, and is not repeated at once."""
    spend("0.01")

    data = spending_status()
    spending_status()

    assert (data["spent"], data["origin"]) == (Decimal("0.01"), "openai_failed")
    assert get.call_count == 1


def test_a_new_month_starts_at_zero():
    """Verify last month's requests do not count, like OpenAI's monthly limit."""
    old = spend("0.09")
    PaidRequest.objects.filter(id=old.id).update(
        created_at=openai_costs.month_start() - timedelta(minutes=1)
    )

    data = spending_status()

    assert (data["spent"], data["chat"], data["state"]) == (0, 0, "ok")


def practise(user, days_ago, cost, calls=1):
    """Record a day with real calls that cost this much in total."""
    when = datetime.now(UTC) - timedelta(days=days_ago)
    PaidRequest.objects.filter(id=spend(cost).id).update(created_at=when)
    for _ in range(calls):
        call = Conversation.objects.create(user=user, language="en")
        run = ModelRun.objects.create(
            conversation=call, provider="openai", model="chat-model", success=True
        )
        ModelRun.objects.filter(id=run.id).update(created_at=when)


def test_forecast_uses_the_average_of_finished_practice_days(user, settings):
    """Verify today's unfinished practice and days without a call do not change the average."""
    settings.OPENAI_SPEND_LIMIT_USD = Decimal(1)
    practise(user, 40, "0.01", calls=1)  # last month still tells what a day costs
    practise(user, 41, "0.03", calls=3)
    PaidRequest.objects.filter(id=spend("0.5", "other").id).update(
        created_at=datetime.now(UTC) - timedelta(days=42)
    )
    practise(user, 0, "0.001")

    data = spending_status()["practice"]

    assert (data["days_counted"], data["calls_per_day"]) == (2, 2)
    assert (data["per_day"], data["per_month"]) == (Decimal("0.02"), Decimal("0.6"))
    assert data["days_left"] == 49  # (1 - 0.001) / 0.02
    assert data["resets_on"].day == 1
    assert 1 <= data["days_to_reset"] <= 31


def test_forecast_on_the_first_practice_day(auth_client, openai_user, user):
    """Verify today counts when it is the only practice day."""
    practise(user, 0, "0.04", calls=2)

    data = auth_client.get("/api/tutor/ai/").data["spending"]["practice"]

    assert (data["days_counted"], data["calls_per_day"], data["days_left"]) == (1, 2, 1)


def test_forecast_without_a_limit(user, settings):
    """Verify the cost of a day is known, but no number of days left."""
    settings.OPENAI_SPEND_LIMIT_USD = Decimal(0)
    practise(user, 0, "0.04")

    data = spending_status()["practice"]

    assert (data["per_day"], data["days_left"]) == (Decimal("0.04"), None)
