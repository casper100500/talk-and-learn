import os
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "unsafe-local-development-key")
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() in {"1", "true", "yes"}
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "accounts",
    "learning",
    "tutor",
    "practice",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if os.getenv("DB_ENGINE", "sqlite").lower() == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "talk_and_learn"),
            "USER": os.getenv("POSTGRES_USER", "talk_and_learn"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", "talk_and_learn"),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Talk and Learn API",
    "DESCRIPTION": "Spoken language practice with Mira, an AI tutor: calls, reviews, "
    "practice quizzes and progress.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Group the endpoints by the part after /api: auth, tutor, practice, lessons, progress.
    "SCHEMA_PATH_PREFIX": "/api",
    # Swagger UI files are served from the sidecar package, so the page works offline.
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    # Two different fields are called "kind"; each gets a clear name in the schema.
    "ENUM_NAME_OVERRIDES": {
        "PracticeKindEnum": "practice.models.PracticeAttempt.Kind",
        "QuizKindEnum": ["choice", "build"],
        "ProviderEnum": ["openrouter", "openai", "ollama"],
    },
}

CORS_ALLOW_ALL_ORIGINS = DEBUG

# A file cache, so the backend's worker processes share what they know about the models
# (which one is busy, which one answered last).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": "/tmp/talk-and-learn-cache",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Kyiv"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3-vl:4b-instruct-q4_K_M")
# The end-of-call review is not real-time, so it may use a larger, slower model than the chat.
OLLAMA_REVIEW_MODEL = os.getenv("OLLAMA_REVIEW_MODEL") or OLLAMA_MODEL
# Chat models the learner may pick in a call must fit on the GPU (6 GB card by default).
CHAT_MODEL_MAX_GB = float(os.getenv("CHAT_MODEL_MAX_GB", "5.5"))
SPEECH_URL = os.getenv("SPEECH_URL", "http://localhost:9000").rstrip("/")
# LanguageTool, a grammar checker for quick corrections after a call; empty = not used.
LANGUAGETOOL_URL = os.getenv("LANGUAGETOOL_URL", "").rstrip("/")

# Where Mira's text comes from: "openrouter" (free hosted models, default), "openai" (paid
# models, with your own OpenAI key) or "ollama" (local models).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()

OPENAI_URL = os.getenv("OPENAI_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
# One small model for the live chat and the review: gpt-6.1-terra reviews cost 10 times more.
OPENAI_MODEL = os.getenv("OPENAI_MODEL") or "gpt-6-luna"
OPENAI_REVIEW_MODEL = os.getenv("OPENAI_REVIEW_MODEL") or "gpt-6-luna"
# How long the model may think. "low" is faster and cheaper; "default" = the model decides.
OPENAI_REASONING_EFFORT = (os.getenv("OPENAI_REASONING_EFFORT") or "low").strip()
if OPENAI_REASONING_EFFORT == "default":
    OPENAI_REASONING_EFFORT = ""
# Optional: an admin key with only "Usage API Scope: Read", to show the spending OpenAI reports.
OPENAI_ADMIN_KEY = os.getenv("OPENAI_ADMIN_KEY", "").strip()
# Optional: the tracking ID (key_...) of OPENAI_API_KEY, to leave out the account's other keys.
OPENAI_KEY_ID = os.getenv("OPENAI_KEY_ID", "").strip()
# US dollars a month (UTC). OpenAI requests stop at this amount; empty or 0 = no limit.
OPENAI_SPEND_LIMIT_USD = Decimal(
    (os.getenv("OPENAI_SPEND_LIMIT_USD") or "0").strip().replace(",", ".")
)
# US dollars per million tokens, from https://developers.openai.com/api/docs/pricing
# (Standard, read on 2026-12-21; prompts above 272,000 tokens cost more, ours are far smaller).
# Update these when OpenAI changes its prices, and add a line for any other model you use.
OPENAI_PRICES = {
    "gpt-6-luna": {"input": "0.10", "cached": "0.01", "cache_write": "0.125", "output": "0.50"},
    "gpt-6.1-terra": {"input": "1.00", "cached": "0.05", "cache_write": "1.25", "output": "5.00"},
}
OPENROUTER_URL = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
# "auto" (default): the backend finds a free model that answers, see tutor/llm/openrouter.py.
# Or one model id such as "vendor/model:free" (https://openrouter.ai/models?max_price=0).
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL") or "auto"
OPENROUTER_REVIEW_MODEL = os.getenv("OPENROUTER_REVIEW_MODEL") or "auto"
# The preferred models, tried first and in this order. In automatic mode the end-of-call
# review uses only these; the live chat may also use any other free model.
OPENROUTER_FALLBACK_MODELS = [
    m.strip()
    for m in (
        os.getenv("OPENROUTER_FALLBACK_MODELS")
        or "z-ai/glm-5.3:free,google/gemma-4-31b-it:free,recursive/flint-v1.1:free"
    ).split(",")
    if m.strip()
]
# Extra comma-separated OpenRouter ids the learner may pick in a call.
OPENROUTER_CHAT_MODELS = [
    m.strip() for m in os.getenv("OPENROUTER_CHAT_MODELS", "").split(",") if m.strip()
]
