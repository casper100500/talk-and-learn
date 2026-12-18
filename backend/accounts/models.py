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


class User(AbstractUser):
    username = None  # type: ignore[assignment]  # users sign in by email
    email = models.EmailField(unique=True)
    # Level per practice language ({"fr": "beginner"}); a missing language means intermediate.
    levels = models.JSONField(default=dict, blank=True)
    # Language that quizzes translate from (sentence building), e.g. "uk" or "en".
    native_language = models.CharField(max_length=5, default="uk")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects: ClassVar[UserManager] = UserManager()

    def level(self, language: str) -> str:
        return self.levels.get(language) if self.levels.get(language) in LEVELS else DEFAULT_LEVEL

    def __str__(self) -> str:
        return self.email
