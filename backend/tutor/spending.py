"""What the OpenAI requests cost this month, and the limit that stops them.

Each answer is recorded with its cost, from the tokens OpenAI reports and the prices in
settings.OPENAI_PRICES. With an admin key, OpenAI's own amounts are used too: they include
earlier requests and those made outside this app (see openai_costs.py).
"""

import logging
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Min, Q, Sum
from django.db.models.functions import TruncDate

from . import openai_costs
from .llm.choice import provider
from .models import ModelRun, PaidRequest
from .openai_costs import known_days, month_start, refresh, refresh_in_background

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


def _counted_days() -> dict[date, Decimal]:
    """The app's own count for each recent day (UTC)."""
    rows = (
        PaidRequest.objects.filter(created_at__gte=openai_costs.history_start())
        .annotate(day=TruncDate("created_at", tzinfo=UTC))
        .values("day")
        .annotate(total=Sum("cost"))
        .order_by("day")
    )
    return {row["day"]: row["total"] or Decimal(0) for row in rows}


def cost_days() -> dict[date, Decimal]:
    """The cost of each recent day: OpenAI's amount or the app's count, the higher one.

    OpenAI also knows requests made outside this app, but its amounts are some minutes late;
    the app's count has the newest requests.
    """
    counted, reported = _counted_days(), known_days()
    zero = Decimal(0)
    return {day: max(counted.get(day, zero), reported.get(day, zero)) for day in counted | reported}


def month_days(days: dict[date, Decimal] | None = None) -> dict[date, Decimal]:
    """Only the days of this month, for the monthly limit."""
    first = month_start().date()
    return {
        day: cost for day, cost in (cost_days() if days is None else days).items() if day >= first
    }


def check_allowed(model: str) -> None:
    """Raise PaidRequestRefused when a request to this model must not be sent."""
    limit = settings.OPENAI_SPEND_LIMIT_USD
    if not limit:
        return
    if model not in settings.OPENAI_PRICES:
        raise PaidRequestRefused(
            f"The price of the model {model} is not known, so the spending limit cannot work. "
            "Add the price to OPENAI_PRICES in the backend settings."
        )
    refresh_in_background()
    if sum(month_days().values()) >= limit:
        raise PaidRequestRefused(
            "Your OpenAI spending limit for this month is reached, so I cannot use the AI now. "
            "You can choose a free AI in the settings, or raise the limit on the computer."
        )


def refusal(model: str) -> str | None:
    """Why requests to this model are not sent now; None when they are."""
    if provider() != "openai":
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


def practice_forecast(days: dict[date, Decimal], left: Decimal | None) -> dict | None:
    """How many more days like the learner's usual practice days fit in what is left.

    A practice day is a day (UTC) with a call that OpenAI answered; days with only a check or a
    quiz do not count. Today is left out while it may still go on, unless it is the only one.
    None before the first practice day.
    """
    rows = (
        ModelRun.objects.filter(
            provider="openai", success=True, created_at__gte=openai_costs.history_start()
        )
        .annotate(day=TruncDate("created_at", tzinfo=UTC))
        .values("day")
        .annotate(calls=Count("conversation", distinct=True))
        .order_by("day")
    )
    calls = {row["day"]: row["calls"] for row in rows if days.get(row["day"])}
    today = datetime.now(UTC).date()
    calls = {day: count for day, count in calls.items() if day != today} or calls
    if not calls:
        return None
    per_day = sum((days[day] for day in calls), Decimal(0)) / len(calls)
    resets_on = (month_start() + timedelta(days=32)).replace(day=1).date()
    return {
        "days_counted": len(calls),
        "calls_per_day": sum(calls.values()) / len(calls),
        "per_day": per_day,
        "per_month": per_day * 30,
        "days_left": int(left / per_day) if left is not None else None,
        "days_to_reset": (resets_on - today).days,
        "resets_on": resets_on,
    }


def spending_status() -> dict | None:
    """The spending card in Settings, for this month; None when the provider is not OpenAI."""
    if provider() != "openai":
        return None
    reported = refresh()
    recent = cost_days()
    days = month_days(recent)
    spent = sum(days.values(), Decimal(0))
    month = PaidRequest.objects.filter(created_at__gte=month_start())
    sums = month.aggregate(
        chat=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.CHAT)),
        review=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.REVIEW)),
        other=Sum("cost", filter=Q(purpose=PaidRequest.Purpose.OTHER)),
        since=Min("created_at"),
    )
    since = sums.pop("since")
    parts = {name: value or Decimal(0) for name, value in sums.items()}
    limit = settings.OPENAI_SPEND_LIMIT_USD or None
    left = max(limit - spent, Decimal(0)) if limit else None
    calls = 0
    if since:
        calls = ModelRun.objects.filter(
            provider="openai", success=True, created_at__gte=since
        ).aggregate(calls=Count("conversation", distinct=True))["calls"]
    per_call = (parts["chat"] + parts["review"]) / calls if calls else None
    if not settings.OPENAI_ADMIN_KEY:
        origin = "app"
    else:
        origin = "openai" if reported else "openai_failed"
    return {
        "state": _state(spent, limit),
        "origin": origin,
        "limit": limit,
        "left": left,
        "spent": spent,
        "today": days.get(datetime.now(UTC).date(), Decimal(0)),
        **parts,
        # Reported by OpenAI, but not sent (or not yet counted) by this app.
        "elsewhere": max(spent - sum(parts.values()), Decimal(0)),
        "per_call": per_call,
        "practice": practice_forecast(recent, left),
    }
