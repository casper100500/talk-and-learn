"""The one interface every model provider implements."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ChatResult:
    content: str
    provider: str
    # The model that really answered: a provider may fall back to another one.
    model: str


class LLMClient(Protocol):
    provider: str
    # True: the provider's models are strong enough to review a whole call in one request.
    # False: each learner line is reviewed separately (small local models).
    reviews_whole_call: bool

    def chat(
        self,
        messages: list[dict],
        *,
        timeout: int,
        model: str,
        json_format: bool = False,
        options: dict | None = None,
        reasoning: str = "minimal",
    ) -> ChatResult:
        """Send the messages and return the answer.

        json_format asks for a JSON object. options are sampling settings such as temperature.
        reasoning is how long a thinking model may think first; providers may ignore it.
        Raises httpx.HTTPError or ValueError when no usable answer came back.
        """
        ...
