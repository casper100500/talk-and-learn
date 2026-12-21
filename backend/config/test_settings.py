from .settings import *  # noqa: F401,F403

# The tutor tests mock Ollama; OpenRouter has its own tests that switch the provider.
LLM_PROVIDER = "ollama"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Tests never read real costs, also when they run in a container that has the key.
OPENAI_ADMIN_KEY = ""

# The grammar checker has its own tests, with fake answers.
LANGUAGETOOL_URL = ""
