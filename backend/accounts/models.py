from typing import ClassVar

from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import UserManager

LEVELS = ("beginner", "intermediate", "advanced")
DEFAULT_LEVEL = "intermediate"
# Languages a quiz can translate from.
NATIVE_LANGUAGES = {
    "uk": "Ukrainian",
    "en": "English",
    "fr": "French",
    "ru": "Russian",
    "pl": "Polish",
    "de": "German",
    "es": "Spanish",
}


# Who can write Mira's answers; "" means the server's default (LLM_PROVIDER).
AI_PROVIDERS = ("openrouter", "openai", "ollama")


class User(AbstractUser):
    username = None  # type: ignore[assignment]  # users sign in by email
    email = models.EmailField(unique=True)
    # Level per practice language ({"fr": "beginner"}); a missing language means intermediate.
    levels = models.JSONField(default=dict, blank=True)
    # Language that quizzes translate from (sentence building), e.g. "uk" or "en".
    native_language = models.CharField(max_length=5, default="uk")

    ai_provider = models.CharField(
        max_length=20, blank=True, default="", choices=[(name, name) for name in AI_PROVIDERS]
    )
    # Which of them the learner may choose; the owner ticks them in Django Admin.
    may_use_openrouter = models.BooleanField("OpenRouter (free)", default=True)
    may_use_openai = models.BooleanField("OpenAI (paid)", default=False)
    may_use_ollama = models.BooleanField("Ollama (this computer)", default=True)
    # Mira corrects important mistakes during the call; otherwise only the review shows them.
    correct_during_call = models.BooleanField(default=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects: ClassVar[UserManager] = UserManager()

    def level(self, language: str) -> str:
        return self.levels.get(language) if self.levels.get(language) in LEVELS else DEFAULT_LEVEL

    def may_use(self, provider: str) -> bool:
        return bool(getattr(self, f"may_use_{provider}", False))

    def __str__(self) -> str:
        return self.email
