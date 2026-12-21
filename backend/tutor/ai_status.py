"""What the Settings screen shows about Mira's AI, and the "check now" button behind it."""

from time import perf_counter

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .chat_models import default_chat_model, ollama_ready, uses_openrouter
from .llm import get_client
from .llm import openrouter as router
from .llm.choice import provider, providers_for
from .models import AiUsage, ModelRun
from .spending import spending_status

# OpenRouter's published free-model limits: 50 requests a day on a free-tier key (less than
# 10 credits bought), 1000 a day once 10 credits were bought; 20 a minute in both cases.
FREE_TIER_DAILY = 50
PAID_TIER_DAILY = 1000

CHECK_KEY = "ai_last_check"
CHECK_TIMEOUT = 25  # seconds for the whole check, however many models are tried
CHECK_MESSAGE = [{"role": "user", "content": "Say hello in one short sentence."}]


def openrouter_free_tier() -> bool | None:
    """Whether the key is on the free tier, asked once an hour; None when unknown."""
    cached = cache.get("openrouter_free_tier", "unknown")
    if cached != "unknown":
        return cached
    try:
        response = httpx.get(
            f"{settings.OPENROUTER_URL}/key",
            headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
            timeout=10,
        )
        response.raise_for_status()
        value = bool(response.json()["data"]["is_free_tier"])
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        value = None
    cache.set("openrouter_free_tier", value, 3600)
    return value


def daily_limit() -> int | None:
    """The key's daily limit of free requests; None when it is unknown or there is none."""
    if not uses_openrouter():
        return None
    free = openrouter_free_tier()
    return None if free is None else FREE_TIER_DAILY if free else PAID_TIER_DAILY


def provider_options(user) -> list[dict]:
    """The providers this learner may choose, and whether each can answer now."""
    return [
        {"provider": name, "ready": name != "ollama" or ollama_ready()}
        for name in providers_for(user)
    ]


def check_key() -> str:
    return f"{CHECK_KEY}:{provider()}"


def ai_status(user) -> dict:
    """Provider, the model in use, the last answer, and today's requests."""
    name = provider()
    automatic = uses_openrouter() and router.is_auto(default_chat_model())
    last = (
        ModelRun.objects.filter(provider=name, success=True)
        .exclude(model__in=(router.AUTO, router.AUTO_REVIEW))
        .order_by("-id")
        .first()
    )
    check = cache.get(check_key())
    if automatic:
        model = cache.get(router.CURRENT_KEY) or (last.model if last else "")
    else:
        model = default_chat_model()
    usage = AiUsage.objects.filter(day=timezone.localdate(), provider=name).first()
    free_models = cache.get(router.FREE_MODELS_KEY) if automatic else None
    return {
        "provider": name,
        "options": provider_options(user),
        "automatic": automatic,
        "model": model,
        "last_answer_ms": last.latency_ms if last else None,
        "last_answer_at": last.created_at if last else None,
        "free_models": len(free_models) if free_models is not None else None,
        "free_models_checked_at": cache.get(router.FREE_MODELS_AT_KEY) if automatic else None,
        "requests_today": (usage.requests if usage else 0) if name != "ollama" else None,
        "refused_today": usage.rate_limited if usage else 0,
        "daily_limit": daily_limit(),
        "check": check,
        "spending": spending_status(),
    }


def check_ai(user) -> dict:
    """Ask the model one short question now and remember how it went.

    With OpenRouter this first reads the list of free models again and gives the models
    marked as busy a new chance, so the check finds the best model that answers now.
    """
    model = default_chat_model()
    if uses_openrouter():
        if router.is_auto(model):
            router.free_models(refresh=True)
        router.forget_busy_models(model)
    started = perf_counter()
    try:
        result = get_client().chat(
            CHECK_MESSAGE, timeout=CHECK_TIMEOUT, model=model, purpose="other"
        )
        check = {"ok": True, "model": result.model, "error": ""}
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        check = {"ok": False, "model": "", "error": str(exc)[:200]}
    check["latency_ms"] = int((perf_counter() - started) * 1000)
    check["checked_at"] = timezone.now().isoformat()
    cache.set(check_key(), check, None)
    return ai_status(user)
