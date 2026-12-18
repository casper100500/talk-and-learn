from .settings import *  # noqa: F401,F403

# The tutor tests mock Ollama; OpenRouter has its own tests that switch the provider.
LLM_PROVIDER = "ollama"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
