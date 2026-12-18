"""Model providers behind one interface. LLM_PROVIDER in the settings picks the one in use."""

from django.conf import settings

from .base import ChatResult, LLMClient
from .ollama import OllamaClient
from .openrouter import OpenRouterClient

__all__ = ["ChatResult", "LLMClient", "get_client"]


def get_client() -> LLMClient:
    """The provider named by LLM_PROVIDER: "openrouter", or local Ollama for anything else."""
    if settings.LLM_PROVIDER == "openrouter":
        return OpenRouterClient()
    return OllamaClient()
