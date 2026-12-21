"""Model providers behind one interface. See choice.py for which one answers."""

from .base import ChatResult, LLMClient
from .choice import provider
from .ollama import OllamaClient
from .openai import OpenAIClient
from .openrouter import OpenRouterClient

__all__ = ["ChatResult", "LLMClient", "get_client"]


def get_client() -> LLMClient:
    """The client of the provider in use now."""
    if provider() == "openrouter":
        return OpenRouterClient()
    if provider() == "openai":
        return OpenAIClient()
    return OllamaClient()
