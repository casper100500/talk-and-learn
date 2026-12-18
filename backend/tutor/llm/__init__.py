"""Model providers behind one interface. LLM_PROVIDER in the settings picks the one in use."""

from django.conf import settings

from .base import ChatResult, LLMClient
from .ollama import OllamaClient
from .openai import OpenAIClient
from .openrouter import OpenRouterClient

__all__ = ["ChatResult", "LLMClient", "get_client"]


def get_client() -> LLMClient:
    """The provider named by LLM_PROVIDER: "openrouter", "openai", or local Ollama otherwise."""
    if settings.LLM_PROVIDER == "openrouter":
        return OpenRouterClient()
    if settings.LLM_PROVIDER == "openai":
        return OpenAIClient()
    return OllamaClient()
