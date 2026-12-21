"""Which local Ollama models the learner may pick as Mira's chat model.

Only installed models small enough to run fully on the GPU are offered, so a call stays
responsive. The limit is CHAT_MODEL_MAX_GB (default 5.5, for a 6 GB card).
"""

from time import monotonic

import httpx
from django.conf import settings

from .llm.choice import provider
from .llm.openrouter import AUTO, AUTO_REVIEW

CACHE_SECONDS = 30


def uses_openrouter() -> bool:
    return provider() == "openrouter"


def default_chat_model() -> str:
    return {
        "openrouter": settings.OPENROUTER_MODEL,
        "openai": settings.OPENAI_MODEL,
        "ollama": settings.OLLAMA_MODEL,
    }[provider()]


def fits_provider(model: str) -> bool:
    """Whether a model saved with an earlier call belongs to the provider in use now."""
    if provider() == "openrouter":
        return "/" in model  # OpenRouter ids are "vendor/model"
    if provider() == "openai":
        return model == settings.OPENAI_MODEL
    return "/" not in model and model != settings.OPENAI_MODEL


def review_model() -> str:
    if provider() == "openai":
        return settings.OPENAI_REVIEW_MODEL
    if not uses_openrouter():
        return settings.OLLAMA_REVIEW_MODEL
    # Automatic mode: the review picks only among the preferred models.
    return (
        AUTO_REVIEW
        if settings.OPENROUTER_REVIEW_MODEL == AUTO
        else settings.OPENROUTER_REVIEW_MODEL
    )


def _openrouter_models() -> list[dict]:
    names = [settings.OPENROUTER_MODEL] + [
        m for m in settings.OPENROUTER_CHAT_MODELS if m != settings.OPENROUTER_MODEL
    ]
    return [
        {
            "name": name,
            "size_gb": None,
            "parameters": "",
            "family": name.split("/")[0],
            "default": i == 0,
        }
        for i, name in enumerate(names)
    ]


_cache: dict = {"at": 0.0, "models": None}


def _installed() -> list[dict]:
    response = httpx.get(f"{settings.OLLAMA_URL}/api/tags", timeout=5)
    response.raise_for_status()
    return response.json().get("models", [])


def _capabilities(name: str) -> set[str]:
    try:
        response = httpx.post(f"{settings.OLLAMA_URL}/api/show", json={"model": name}, timeout=5)
        response.raise_for_status()
        return set(response.json().get("capabilities") or [])
    except (httpx.HTTPError, ValueError):
        return set()


def ollama_ready() -> bool:
    """Whether Ollama runs on the server's computer and has the model Mira chats with."""
    try:
        response = httpx.get(f"{settings.OLLAMA_URL}/api/tags", timeout=2)
        response.raise_for_status()
        names = {item["name"] for item in response.json().get("models", [])}
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return False
    return settings.OLLAMA_MODEL in names


def suits_live_chat(name: str) -> bool:
    """Can write replies, and does not reason at length first. Thinking models (such as the
    current qwen3:4b) took about 60 s per reply here even with think=False."""
    capabilities = _capabilities(name)
    return "completion" in capabilities and "thinking" not in capabilities


def chat_models() -> list[dict]:
    """Installed chat-capable models that fit, smallest first; the default is always included.
    With OpenRouter: the configured model ids instead."""
    if uses_openrouter():
        return _openrouter_models()
    if provider() == "openai":
        return [
            {
                "name": settings.OPENAI_MODEL,
                "size_gb": None,
                "parameters": "",
                "family": "openai",
                "default": True,
            }
        ]
    if _cache["models"] is not None and monotonic() - _cache["at"] < CACHE_SECONDS:
        return _cache["models"]
    limit = settings.CHAT_MODEL_MAX_GB * 1024**3
    try:
        installed = _installed()
    except (httpx.HTTPError, ValueError):
        installed = []
    models = []
    for item in installed:
        details = item.get("details") or {}
        family = str(details.get("family", ""))
        if item.get("size", 0) > limit or not suits_live_chat(item["name"]):
            continue
        models.append(
            {
                "name": item["name"],
                "size_gb": round(item.get("size", 0) / 1024**3, 1),
                "parameters": details.get("parameter_size", ""),
                "family": family,
                "default": item["name"] == settings.OLLAMA_MODEL,
            }
        )
    if not any(model["default"] for model in models):
        models.append(
            {
                "name": settings.OLLAMA_MODEL,
                "size_gb": None,
                "parameters": "",
                "family": "",
                "default": True,
            }
        )
    models.sort(key=lambda model: (model["size_gb"] or 0, model["name"]))
    _cache.update(at=monotonic(), models=models)
    return models


def is_chat_model(name: str) -> bool:
    return any(model["name"] == name for model in chat_models())
