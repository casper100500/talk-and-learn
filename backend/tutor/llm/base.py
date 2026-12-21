"""The one interface every model provider implements."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass
from typing import Protocol

import httpx

# httpx's timeout only limits the wait for the next bytes, and a provider can keep a slow
# request alive with empty lines. The pool lets the caller stop waiting after a fixed time.
_pool = ThreadPoolExecutor(max_workers=32, thread_name_prefix="llm")


def post_with_deadline(
    url: str,
    *,
    timeout: float,
    on_late: Callable[[httpx.Response], None] | None = None,
    **kwargs,
) -> httpx.Response:
    """POST with a hard limit for the whole request; raises httpx.ReadTimeout after it.

    on_late gets an answer that still arrives after the limit: it is not used, but it is paid.
    """
    future = _pool.submit(httpx.post, url, timeout=timeout, **kwargs)
    try:
        return future.result(timeout=timeout)
    except FutureTimeout:
        if on_late:
            future.add_done_callback(
                lambda late: None if late.exception() else on_late(late.result())
            )
        raise httpx.ReadTimeout(f"No answer in {timeout:.0f} seconds") from None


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
    # True: a second request looks for false corrections in the review. It helps with models that
    # invent mistakes, and does harm with models that do not: it also rejects good corrections.
    double_checks_review: bool

    def chat(
        self,
        messages: list[dict],
        *,
        timeout: int,
        model: str,
        json_format: bool = False,
        options: dict | None = None,
        reasoning: str = "minimal",
        purpose: str = "chat",
    ) -> ChatResult:
        """Send the messages and return the answer.

        json_format asks for a JSON object. options are sampling settings such as temperature.
        reasoning is how long a thinking model may think first; providers may ignore it.
        purpose (chat, review or other) only sorts the cost of paid requests.
        Raises httpx.HTTPError or ValueError when no usable answer came back.
        """
        ...
