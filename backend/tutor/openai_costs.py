"""The spending per day as OpenAI reports it, read with a separate admin key.

The key that runs the models cannot read costs. An admin key with only "Usage API Scope: Read"
can, and it cannot run models. Without one, the app has only its own count (see spending.py).
"""

import logging
import threading
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from time import time

import httpx
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

FRESH_SECONDS = 60  # OpenAI's own numbers are some minutes late, so asking more often is no use
RETRY_SECONDS = 60  # after a failure, so that a wrong key does not slow down every request
KEEP_SECONDS = 40 * 86400
HISTORY_DAYS = 60  # also before this month, to know what a usual practice day costs


def month_start() -> datetime:
    """The start of this month in UTC, as in OpenAI's daily costs and monthly limits."""
    return datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def history_start() -> datetime:
    """The first moment (UTC) of the days the app looks back at; always before this month."""
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return today - timedelta(days=HISTORY_DAYS)


def _key(name: str) -> str:
    return f"openai_costs_{name}"


def _fetch() -> dict[date, Decimal]:
    """Ask OpenAI for the cost of each recent day."""
    response = httpx.get(
        f"{settings.OPENAI_URL}/organization/costs",
        params={
            "start_time": int(history_start().timestamp()),
            "limit": HISTORY_DAYS + 1,
            "group_by[]": "api_key_id",
        },
        headers={"Authorization": f"Bearer {settings.OPENAI_ADMIN_KEY}"},
        timeout=8,
    )
    response.raise_for_status()
    only_key = settings.OPENAI_KEY_ID
    days: dict[date, Decimal] = {}
    for bucket in response.json()["data"]:
        day = datetime.fromtimestamp(bucket["start_time"], UTC).date()
        days[day] = sum(
            (
                Decimal(str(result["amount"]["value"]))
                for result in bucket["results"]
                if not only_key or result["api_key_id"] == only_key
            ),
            Decimal(0),
        )
    return days


def refresh() -> bool:
    """Read the costs again unless they are fresh; False when OpenAI did not give them."""
    if not settings.OPENAI_ADMIN_KEY:
        return False
    saved = cache.get(_key("days"))
    if saved and time() - saved["at"] < FRESH_SECONDS:
        return True
    if cache.get(_key("failed")):
        return False
    try:
        days = _fetch()
    except (httpx.HTTPError, ArithmeticError, KeyError, TypeError, ValueError) as exc:
        logger.warning("OpenAI's costs could not be read: %s", exc)
        cache.set(_key("failed"), True, RETRY_SECONDS)
        return False
    cache.set(_key("days"), {"at": time(), "days": days}, KEEP_SECONDS)
    return True


def refresh_in_background() -> None:
    """Start a refresh when one is due, without making a live call wait for it."""
    saved = cache.get(_key("days"))
    if not settings.OPENAI_ADMIN_KEY or (saved and time() - saved["at"] < FRESH_SECONDS):
        return
    if cache.add(_key("refreshing"), True, 15):  # one worker is enough
        threading.Thread(target=refresh, daemon=True).start()


def known_days() -> dict[date, Decimal]:
    """The cost per day from the last successful read; empty when there was none."""
    saved = cache.get(_key("days"))
    return saved["days"] if saved else {}
