"""Which model provider answers: each learner's own choice, or LLM_PROVIDER from the settings."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from django.conf import settings

PROVIDERS = ("openrouter", "openai", "ollama")

# Set while a learner's request is handled. Worker threads get it with contextvars.copy_context.
_chosen: ContextVar[str | None] = ContextVar("llm_provider", default=None)


def provider() -> str:
    """The provider in use now: "openrouter", "openai" or "ollama"."""
    name = _chosen.get() or settings.LLM_PROVIDER
    return name if name in PROVIDERS else "ollama"


@contextmanager
def using(name: str | None) -> Iterator[None]:
    """Let this provider answer inside the with block; None means the server's default."""
    token = _chosen.set(name)
    try:
        yield
    finally:
        _chosen.reset(token)


def has_key(name: str) -> bool:
    """Whether the server can use this provider at all; Ollama needs no key."""
    keys = {"openrouter": settings.OPENROUTER_API_KEY, "openai": settings.OPENAI_API_KEY}
    return bool(keys.get(name, True))


def providers_for(user) -> list[str]:
    """What the learner may choose: ticked by the owner in Django Admin, and set up here."""
    return [name for name in PROVIDERS if user.may_use(name) and has_key(name)]


def provider_for(user) -> str:
    """The learner's choice, else the server's default, else the first allowed one."""
    allowed = providers_for(user)
    for name in (user.ai_provider, settings.LLM_PROVIDER):
        if name in allowed:
            return name
    return allowed[0] if allowed else "ollama"  # nothing is ticked: at least nothing is paid


class LearnersProviderMixin:
    """For API views that ask the AI: the signed-in learner's provider answers the request."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)  # type: ignore[misc]
        _chosen.set(provider_for(request.user))  # the learner is known only from here

    def dispatch(self, request, *args, **kwargs):
        with using(None):  # forgets the choice when the request ends
            return super().dispatch(request, *args, **kwargs)  # type: ignore[misc]
