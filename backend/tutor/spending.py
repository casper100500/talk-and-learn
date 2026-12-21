"""What the OpenAI requests cost: each one is recorded, and none is sent above the limit.

This is the app's own count, from the tokens OpenAI reports with every answer and the prices
in settings.OPENAI_PRICES. Other uses of the same key are not included.
"""

import logging
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Min, Q, Sum
from django.utils import timezone

from .models import ModelRun, PaidRequest

logger = logging.getLogger(__name__)

MILLION = Decimal(1_000_000)
WARN_AT = Decimal("0.8")  # the share of the limit from which Settings shows a warning


class PaidRequestRefused(ValueError):
    """The request was not sent, to protect the spending limit. The text is for the learner."""


def request_cost(model: str, usage: dict) -> Decimal | None:
    """The price in US dollars of one answer; None when the model has no known price."""
    price = settings.OPENAI_PRICES.get(model)
    if price is None:
        return None
    details = usage.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens") or 0
    written = details.get("cache_write_tokens") or 0
    # Cached and cache-write tokens are part of prompt_tokens, but have their own prices.
    # Thinking tokens are already part of completion_tokens.
    fresh = max(usage["prompt_tokens"] - cached - written, 0)
    return (
        fresh * Decimal(price["input"])
        + cached * Decimal(price["cached"])
        + written * Decimal(price["cache_write"])
        + usage["completion_tokens"] * Decimal(price["output"])
    ) / MILLION


def record_request(model: str, purpose: str, data: dict) -> None:
    """Save the tokens and the cost of one answer. A failure is logged and never breaks a call."""
    try:
        usage = data["usage"]
        PaidRequest.objects.create(
            model=model,
            purpose=purpose,
            input_tokens=usage["prompt_tokens"],
            output_tokens=usage["completion_tokens"],
            cost=request_cost(model, usage),
        )
    except Exception:
        logger.exception("The cost of an OpenAI request could not be recorded")


def total_spent() -> Decimal:
    return PaidRequest.objects.aggregate(total=Sum("cost"))["total"] or Decimal(0)


def check_allowed(model: str) -> None:
    """Raise PaidRequestRefused when a request to this model must not be sent."""
    limit = settings.OPENAI_SPEND_LIMIT_USD or None
    if not limit:
        return
    if model not in settings.OPENAI_PRICES:
        raise PaidRequestRefused(
            f"The price of the model {model} is not known, so the spending limit cannot work. "
            "Add the price to OPENAI_PRICES in the backend settings."
        )
    if total_spent() >= limit:
        raise PaidRequestRefused(
            "Your OpenAI spending limit is reached, so I cannot use the AI now. "
            "You can raise the limit on the computer."
        )


def refusal(model: str) -> str | None:
    """Why requests to this model are not sent now; None when they are."""
    if settings.LLM_PROVIDER != "openai":
        return None
    try:
        check_allowed(model)
    except PaidRequestRefused as exc:
        return str(exc)
    return None


def _state(spent: Decimal, limit: Decimal | None) -> str:
    models = (settings.OPENAI_MODEL, settings.OPENAI_REVIEW_MODEL)
    if any(model not in settings.OPENAI_PRICES for model in models):
        return "no_price"
    if limit and spent >= limit:
        return "reached"
    if limit and spent >= limit * WARN_AT:
        return "near"
    return "ok"


def spending_status() -> dict | None:
    """The spending card in Settings; None when the provider is not OpenAI."""
    if settings.LLM_PROVIDER != "openai":
        return None
    sums = PaidRequest.objects.aggregate(
        spent=Sum("cost"),
        today=Sum("cost", filter=Q(created_at__date=timezone.localdate())),
        chat=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.CHAT)),
        review=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.REVIEW)),
        other=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.OTHER)),
        since=Min("created_at"),
    )
    since = sums.pop("since")
    money = {name: value or Decimal(0) for name, value in sums.items()}
    limit = settings.OPENAI_SPEND_LIMIT_USD or None
    left = max(limit - money["spent"], Decimal(0)) if limit else None
    calls = 0
    if since:
        calls = ModelRun.objects.filter(
            provider="openai", success=True, created_at__gte=since
        ).aggregate(calls=Count("conversation", distinct=True))["calls"]
    per_call = (money["chat"] + money["review"]) / calls if calls else None
    return {
        "state": _state(money["spent"], limit),
        "limit": limit,
        "left": left,
        **money,
        "per_call": per_call,
        "calls_left": int(left / per_call) if left is not None and per_call else None,
        "since": since,
    }
