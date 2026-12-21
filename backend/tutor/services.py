"""Mira's side of a call: replies, the decision to end the call, memory notes and the review."""

import json
import queue
import re
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from time import perf_counter

import httpx
from django.db import connections
from django.utils import timezone

from .chat_models import default_chat_model, fits_provider, review_model
from .corrections import call_corrections, line_correction, normalize_text, says_goodbye
from .grammar import quick_corrections
from .languages import LANGUAGES, get_language
from .llm import get_client
from .memory import build_briefing
from .models import Conversation, ConversationTurn
from .prompts import (
    END_PROMPT,
    MEMORY_PROMPT,
    call_review_prompt,
    check_prompt,
    closing_instruction,
    corrections_check_prompt,
    line_review_prompt,
    opening_prompt,
    overview_prompt,
    review_offer_instruction,
    spoken_review_instruction,
    summary_prompt,
    system_prompt,
)
from .spending import PaidRequestRefused, refusal


@dataclass(frozen=True)
class TutorReply:
    content: str
    provider: str
    model: str
    latency_ms: int
    success: bool
    error: str = ""


@dataclass(frozen=True)
class EndDecision:
    end: bool
    provider: str
    latency_ms: int
    success: bool
    error: str = ""


OPENING_MESSAGE = LANGUAGES["en"].opening

FAREWELL_MESSAGE = LANGUAGES["en"].farewell

MAX_CORRECTIONS = 5

REVIEW_OFFER_AFTER = 5

REVIEW_OFFER_EVERY = 6  # after the first offer, Mira offers again every few replies

REVIEW_REASONING = "medium"  # the review is not real-time: let the model think

MIN_REVIEW_WORDS = 3

REVIEW_TIMEOUT = 120  # per request; a larger review model may run partly on the CPU

# Short answers keep the small model from looping; JSON checks stay deterministic.
STRICT = {"temperature": 0, "num_predict": 160, "repeat_penalty": 1.15}


def chat_model_for(conversation: Conversation) -> str:
    """The model Mira uses in this call: the learner's pick, or the configured default."""
    picked = conversation.chat_model
    # A call started with another provider keeps that provider's model name.
    if picked and fits_provider(picked):
        return picked
    return default_chat_model()


# The end of a sentence: its last mark, closing quotes, then a space.
SENTENCE_END = re.compile(r"(?<=[.!?…])[\"'”»)]*\s+")
# A shorter piece ("Oh!", "1.") is spoken together with the next sentence.
MIN_SPOKEN_CHARS = 12


def split_sentences(text: str, last: bool = False) -> tuple[list[str], str]:
    """The complete sentences at the start of text, and the unfinished rest.

    last: nothing more will come, so the rest is a sentence too.
    """
    sentences, start = [], 0
    for match in SENTENCE_END.finditer(text):
        if match.end() - start >= MIN_SPOKEN_CHARS:
            sentences.append(text[start : match.end()].strip())
            start = match.end()
    rest = text[start:]
    if last and rest.strip():
        if sentences and len(rest.strip()) < MIN_SPOKEN_CHARS:
            sentences[-1] = f"{sentences[-1]} {rest.strip()}"
        else:
            sentences.append(rest.strip())
        rest = ""
    return sentences, rest


def submit(pool: ThreadPoolExecutor, function: Callable, *args) -> Future:
    """Start a function in the pool, with the learner's provider and a clean database end."""
    return pool.submit(copy_context().run, in_worker_thread, function, *args)


def in_worker_thread(function, *args):
    """Run a function in a worker thread, then close the database connection it opened.

    Django keeps one connection per thread and only closes it at the end of a request,
    which a worker thread never reaches.
    """
    try:
        return function(*args)
    finally:
        connections.close_all()


class Tutor:
    """Mira: her replies during a call, the end-of-call decision, and the review."""

    def _chat(
        self,
        messages: list[dict],
        timeout: int,
        json_format: bool = False,
        options: dict | None = None,
        model: str | None = None,
        reasoning: str = "minimal",
        purpose: str = "chat",
    ) -> str:
        """One request to the configured provider (see tutor.llm); returns the answer text."""
        result = get_client().chat(
            messages,
            timeout=timeout,
            json_format=json_format,
            options=options,
            model=model or default_chat_model(),
            reasoning=reasoning,
            purpose=purpose,
        )
        self._last.used = (result.provider, result.model)
        return result.content

    # Provider and model that answered this thread's last _chat (requests may run in parallel).
    _last = threading.local()

    @property
    def used(self) -> tuple[str, str]:
        return getattr(self._last, "used", ("ollama", ""))

    def opening(self, user, language_code: str, model: str) -> TutorReply:
        """Mira's first line of a call: a greeting with topic ideas, written for this learner."""
        started = perf_counter()
        language = get_language(language_code)
        briefing = build_briefing(user, language.code)
        weekday = timezone.localdate().strftime("%A")
        messages = [
            {"role": "system", "content": opening_prompt(language.name, briefing)},
            {"role": "user", "content": f"(The call starts. Today is {weekday}.)"},
        ]
        try:
            content = self._chat(
                messages, timeout=20, options={"temperature": 0.9}, model=model
            ).strip()
            if not content:
                raise ValueError("empty opening")
            provider, used_model = self.used
            return TutorReply(
                content, provider, used_model, int((perf_counter() - started) * 1000), True
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            return TutorReply(
                str(exc) if isinstance(exc, PaidRequestRefused) else language.opening,
                "fallback",
                model,
                int((perf_counter() - started) * 1000),
                False,
                str(exc),
            )

    def respond(
        self, conversation: Conversation, message: str
    ) -> tuple[EndDecision, TutorReply | None]:
        """The end-of-call check and Mira's reply, asked at the same time to save a round trip.
        The reply is None when the learner is leaving: then she answers the goodbye instead."""
        end_request = self._end_request(conversation, message)
        reply_request = self._reply_request(conversation, "chat")
        with ThreadPoolExecutor(max_workers=2) as pool:
            decision_future = submit(pool, self._decide, end_request)
            reply_future = submit(pool, self._reply_from, reply_request)
            decision, reply = decision_future.result(), reply_future.result()
        return decision, None if decision.end else reply

    def reply(self, conversation: Conversation, mode: str = "chat") -> TutorReply:
        """Mira's next line. mode: chat, or closing (answer the learner's goodbye)."""
        return self._reply_from(self._reply_request(conversation, mode))

    def _reply_request(self, conversation: Conversation, mode: str) -> dict:
        """Everything the reply needs from the database, read in the request's own thread."""
        if mode not in ("chat", "closing"):
            raise ValueError(f"Unknown reply mode: {mode}")
        language = get_language(conversation.language)
        correct = conversation.user.correct_during_call
        # The goodbye reviews the whole call; a normal reply needs only the recent turns.
        turns = list(
            conversation.turns.order_by("-created_at", "-id")[: 60 if mode == "closing" else 12]
        )
        turns.reverse()
        briefing = build_briefing(
            conversation.user, conversation.language, exclude_id=conversation.id
        )
        messages = [
            {
                "role": "system",
                "content": system_prompt(
                    language.name, briefing, seed=conversation.id, correct=correct
                ),
            }
        ]
        messages.extend({"role": turn.role, "content": turn.content} for turn in turns)
        if mode == "closing":
            messages.append(
                {"role": "system", "content": closing_instruction(language.name, correct)}
            )
        elif correct:
            # Like a teacher: after a few exchanges, offer a short spoken review; give it on yes.
            said = conversation.turns.filter(role=ConversationTurn.Role.USER).count()
            since = said - REVIEW_OFFER_AFTER
            if since >= 0 and since % REVIEW_OFFER_EVERY == 0:
                messages.append(
                    {"role": "system", "content": review_offer_instruction(language.name)}
                )
            elif since >= 1 and since % REVIEW_OFFER_EVERY == 1:
                messages.append(
                    {"role": "system", "content": spoken_review_instruction(language.name)}
                )
        return {
            "messages": messages,
            "model": chat_model_for(conversation),
            "mode": mode,
            "language": language,
            "last_message": turns[-1].content if turns else "",
        }

    def _reply_from(self, request: dict, say: Callable[[str], None] | None = None) -> TutorReply:
        """Mira's line. say gets each sentence as soon as it is written, where the provider
        can send its answer in pieces; otherwise all sentences at the end."""
        started = perf_counter()
        model, mode, language = request["model"], request["mode"], request["language"]
        said: list[str] = []

        def say_ready(text: str, last: bool = False) -> str:
            """Pass on the complete sentences of text; return the unfinished rest."""
            sentences, rest = split_sentences(text, last)
            for sentence in sentences:
                said.append(sentence)
                if say:
                    say(sentence)
            return rest

        try:
            client = get_client()
            if say and hasattr(client, "chat_stream"):
                content = rest = ""
                for piece in client.chat_stream(
                    request["messages"], timeout=60, model=model, purpose="chat"
                ):
                    content += piece
                    rest = say_ready(rest + piece)
                say_ready(rest, last=True)
                content = content.strip()
                self._last.used = (client.provider, model)
            else:
                content = self._chat(request["messages"], timeout=60, model=model).strip()
                say_ready(content, last=True)
            if not content:
                raise ValueError("Ollama returned an empty response")
            provider, model = self.used
            return TutorReply(
                content=content,
                provider=provider,
                model=model,
                latency_ms=int((perf_counter() - started) * 1000),
                success=True,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            last_message = request["last_message"]
            if said:
                # The answer broke off after Mira had started: keep what she said.
                return TutorReply(
                    content=" ".join(said),
                    provider=client.provider,
                    model=model,
                    latency_ms=int((perf_counter() - started) * 1000),
                    success=False,
                    error=str(exc),
                )
            if isinstance(exc, PaidRequestRefused):
                content = str(exc)
            elif mode == "closing":
                content = language.farewell
            else:
                content = (
                    "Sorry, my AI gave no answer just now, but your message was saved. "
                    f"You said: “{last_message}” Please say something again in a moment."
                )
            say_ready(content, last=True)
            return TutorReply(
                content=content,
                provider="fallback",
                model=model,
                latency_ms=int((perf_counter() - started) * 1000),
                success=False,
                error=str(exc),
            )

    def respond_in_sentences(
        self, conversation: Conversation, message: str
    ) -> Iterator[str | tuple[EndDecision, TutorReply | None]]:
        """Like respond, for a phone that speaks each sentence as soon as it is written.

        Yields Mira's sentences, then (decision, reply). Nothing is said before the
        end-of-call check has answered: when the learner is leaving, the reply is None and
        no sentence was yielded, so she can answer the goodbye instead.
        """
        end_request = self._end_request(conversation, message)
        reply_request = self._reply_request(conversation, "chat")
        sentences: queue.Queue[str] = queue.Queue()
        pool = ThreadPoolExecutor(max_workers=2)
        try:
            decision_future = submit(pool, self._decide, end_request)
            reply_future = submit(pool, self._reply_from, reply_request, sentences.put)
            decision = decision_future.result()
            if decision.end:
                yield decision, None
                return
            while not (reply_future.done() and sentences.empty()):
                try:
                    yield sentences.get(timeout=0.05)
                except queue.Empty:
                    pass
            yield decision, reply_future.result()
        finally:
            pool.shutdown(wait=False)

    def wants_to_end(self, conversation: Conversation, message: str) -> EndDecision:
        """Does the learner's latest message say they want to finish the call now?

        Ollama decides with Mira's previous line as context; unclear messages continue.
        Offline, a short list of unambiguous goodbye phrases decides.
        """
        return self._decide(self._end_request(conversation, message))

    def _end_request(self, conversation: Conversation, message: str) -> dict:
        language = get_language(conversation.language)
        previous = (
            conversation.turns.filter(role="assistant")
            .order_by("-created_at", "-id")
            .values_list("content", flat=True)
            .first()
            or ""
        )
        return {
            "messages": [
                {"role": "system", "content": END_PROMPT},
                {
                    "role": "user",
                    "content": f"Tutor said: {previous}\nLearner said in {language.name}: {message}",
                },
            ],
            "model": chat_model_for(conversation),
            "language": language,
            "message": message,
        }

    def _decide(self, request: dict) -> EndDecision:
        started = perf_counter()
        language, message = request["language"], request["message"]
        try:
            data = json.loads(
                self._chat(
                    request["messages"],
                    timeout=30,
                    json_format=True,
                    options=STRICT,
                    model=request["model"],
                )
            )
            end = data["end"]
            if not isinstance(end, bool):
                raise ValueError(f"Unexpected decision: {end!r}")
            return EndDecision(
                end=end,
                provider=self.used[0],
                latency_ms=int((perf_counter() - started) * 1000),
                success=True,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            return EndDecision(
                end=says_goodbye(message, language.goodbye_phrases),
                provider="fallback",
                latency_ms=int((perf_counter() - started) * 1000),
                success=False,
                error=str(exc),
            )

    def correction_holds(self, language: str, item: dict) -> bool:
        """Second opinion on one correction. Unconfirmed corrections are dropped: showing the
        learner a wrong "fix" is worse than missing a mistake."""
        try:
            data = json.loads(
                self._chat(
                    [
                        {"role": "system", "content": check_prompt(language)},
                        {
                            "role": "user",
                            "content": (
                                f"Learner said: {item['original']}\nProposed: {item['better']}\n"
                                f"Explanation: {item['explanation']}"
                            ),
                        },
                    ],
                    timeout=REVIEW_TIMEOUT,
                    json_format=True,
                    options=STRICT,
                    model=review_model(),
                    purpose="review",
                )
            )
            return data.get("valid") is True
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return False

    def remember(self, conversation: Conversation) -> str:
        """A short note about the call for later calls; empty if Ollama is unavailable."""
        turns = list(conversation.turns.order_by("created_at", "id"))
        if not any(turn.role == "user" for turn in turns):
            return ""
        transcript = "\n".join(
            f"{'Learner' if turn.role == 'user' else 'Tutor'}: {turn.content}"
            for turn in turns[-30:]
        )
        try:
            note = self._chat(
                [
                    {"role": "system", "content": MEMORY_PROMPT},
                    {"role": "user", "content": transcript},
                ],
                timeout=REVIEW_TIMEOUT,
                options={"temperature": 0.2, "num_predict": 90, "repeat_penalty": 1.15},
                model=review_model(),
                purpose="review",
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return ""
        return " ".join(note.split())[:400]

    def review_line(self, language: str, line: str) -> dict | None:
        data = json.loads(
            self._chat(
                [
                    {"role": "system", "content": line_review_prompt(language)},
                    {"role": "user", "content": line},
                ],
                timeout=REVIEW_TIMEOUT,
                json_format=True,
                options=STRICT,
                model=review_model(),
                purpose="review",
            )
        )
        item = line_correction(line, data)
        return item if item and self.correction_holds(language, item) else None

    def feedback(self, conversation: Conversation) -> dict:
        """Review each learner line separately, double-check every correction, then summarise.

        reviewed is False only when Ollama could not be reached at all, so the call has no result.
        """
        if get_client().reviews_whole_call:
            return self._call_feedback(conversation)
        language = get_language(conversation.language).name
        learner_lines = [
            turn.content
            for turn in conversation.turns.filter(role="user").order_by("created_at", "id")
        ]
        corrections: list[dict] = []
        answered = 0
        for line in learner_lines:
            if len(corrections) >= MAX_CORRECTIONS:
                break
            if len(normalize_text(line).split()) < MIN_REVIEW_WORDS:
                continue
            try:
                item = self.review_line(language, line)
                answered += 1
            except httpx.ConnectError:
                break  # Ollama is offline: do not wait on every line.
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                continue  # one unusable answer should not cost the whole review
            if item:
                corrections.append(item)

        summary = ""
        try:
            summary = self._chat(
                [
                    {"role": "system", "content": summary_prompt(language)},
                    {
                        "role": "user",
                        "content": "\n".join(f"Learner: {line}" for line in learner_lines),
                    },
                ],
                timeout=REVIEW_TIMEOUT,
                options={"temperature": 0.3, "num_predict": 70, "repeat_penalty": 1.15},
                model=review_model(),
                purpose="review",
            ).strip()
            answered += 1
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            pass

        if not answered:
            return {
                "summary": "Conversation completed. Start the AI tutor to generate detailed corrections.",
                "corrections": [],
                "reviewed": False,
            }
        return {
            "summary": summary or "Good work completing the conversation.",
            "corrections": corrections,
            "reviewed": True,
        }

    def _review_call(
        self, language: str, turns: list, hints: dict[int, dict] | None = None
    ) -> list[dict]:
        """All mistakes of the call in one request; for some providers a second one checks them.

        hints: what the grammar checker found, by learner line (from 0)."""
        lines, numbered, tutor_said = [], [], ""
        for index, turn in enumerate(turns):
            if turn.role == "assistant":
                tutor_said = turn.content
                continue
            lines.append(turn.content)
            # The tutor's answer right after the line: Mira may have corrected it there.
            answer = (
                turns[index + 1].content
                if index + 1 < len(turns) and turns[index + 1].role == "assistant"
                else ""
            )
            hint = (hints or {}).get(len(lines) - 1)
            checker = "".join(
                f"\n   (grammar checker: {m['wrong']} -> {m['right']})"
                for m in (hint["mistakes"] if hint else [])
            )
            numbered.append(
                f"{len(lines)}. (tutor had said: {tutor_said})\n"
                f"   Learner: {turn.content}\n   (tutor answered: {answer}){checker}"
            )
        if not lines:
            return []
        data = json.loads(
            self._chat(
                [
                    {"role": "system", "content": call_review_prompt(language, bool(hints))},
                    {"role": "user", "content": "\n".join(numbered)},
                ],
                timeout=REVIEW_TIMEOUT,
                json_format=True,
                options={"temperature": 0},
                model=review_model(),
                purpose="review",
                reasoning=REVIEW_REASONING,
            )
        )
        corrections = call_corrections(lines, data)
        if not corrections or not get_client().double_checks_review:
            return corrections
        proposed = "\n".join(
            f"{i}. Learner said: {c['original']}\n   Proposed: {c['better']}\n   Why: {c['explanation']}"
            for i, c in enumerate(corrections, start=1)
        )
        try:
            verdict = json.loads(
                self._chat(
                    [
                        {"role": "system", "content": corrections_check_prompt(language)},
                        {"role": "user", "content": proposed},
                    ],
                    timeout=REVIEW_TIMEOUT,
                    json_format=True,
                    options={"temperature": 0},
                    model=review_model(),
                    purpose="review",
                    reasoning=REVIEW_REASONING,
                )
            )
            # Only clear errors are dropped: a check that misses or garbles its answer must not
            # empty a review the reviewer filled (it once turned a call into "no mistakes").
            invalid = {n for n in verdict.get("invalid") or [] if isinstance(n, int)}
        except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
            return corrections  # the check could not run: keep the reviewer's answer
        return [c for i, c in enumerate(corrections, start=1) if i not in invalid]

    def _call_feedback(self, conversation: Conversation) -> dict:
        language = get_language(conversation.language).name
        turns = list(conversation.turns.order_by("created_at", "id"))
        learner_lines = [turn.content for turn in turns if turn.role == "user"]
        hints: dict[int, dict] = {}

        def review():
            hints.update(quick_corrections(conversation.language, learner_lines))
            for _attempt in range(2):  # free models are sometimes busy: one retry
                try:
                    return self._review_call(language, turns, hints)
                except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                    continue
            return None

        def summarise() -> dict:
            """A short title and a one-line summary, asked alongside the review."""
            try:
                data = json.loads(
                    self._chat(
                        [
                            {"role": "system", "content": overview_prompt(language)},
                            {
                                "role": "user",
                                "content": "\n".join(f"Learner: {line}" for line in learner_lines),
                            },
                        ],
                        timeout=REVIEW_TIMEOUT,
                        json_format=True,
                        options={"temperature": 0.3},
                        model=review_model(),
                        purpose="review",
                    )
                )
                return {
                    "summary": str(data.get("summary") or "").strip(),
                    "title": str(data.get("title") or "").strip()[:80],
                }
            except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                return {"summary": "", "title": ""}

        with ThreadPoolExecutor(max_workers=2) as pool:  # the summary does not wait for the review
            review_future = submit(pool, review)
            overview_future = submit(pool, summarise)
            corrections, overview = review_future.result(), overview_future.result()
        if corrections is None:
            # Never present a failed review as "no mistakes".
            return {
                "summary": refusal(review_model())
                or "The AI review could not run this time (the free models were busy). Your call was saved.",
                # What the grammar checker found is still worth reading; it is not a full review.
                "corrections": list(hints.values()),
                "title": overview["title"],
                "reviewed": False,
            }
        return {
            "summary": overview["summary"],
            "title": overview["title"],
            "corrections": corrections,
            "reviewed": True,
        }
