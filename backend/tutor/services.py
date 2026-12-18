import difflib
import json
import random
import re
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from time import perf_counter

import httpx
from django.conf import settings
from django.utils import timezone

from .languages import LANGUAGES, get_language
from .memory import build_briefing
from .models import Conversation, ConversationTurn
from .ollama_models import default_chat_model, review_model, uses_openrouter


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


# Mira's life: each call draws a few of these (the same ones for the whole call), so she has
# a job, friends and interests instead of only cooking at home.
MIRA_LIFE = (
    "you work as a translator for a small publishing house, mostly from home but sometimes at the office",
    "you go bouldering at a climbing gym with friends twice a week",
    "you play the bass in an amateur jazz band that rehearses on Thursdays",
    "you are learning to take film photographs with an old camera you found at a flea market",
    "you volunteer at the city library's reading club for children on Saturdays",
    "you follow science and space news and love a good documentary",
    "you cycle to work and are training for a 100 km ride",
    "you are renovating an old bookshelf and keep getting paint everywhere",
    "you have a younger brother who just moved abroad for his studies",
    "you play board games with neighbours on Friday evenings",
    "you are planning a trip by train next spring and keep changing the route",
    "you just started a pottery class and your bowls are still lopsided",
    "you go to small concerts and stand-up comedy nights in the city",
    "you look after a friend's cat that is always up to something",
    "you run in the park early in the morning, even in the rain",
)


def mira_life(seed: int | None) -> str:
    picks = random.Random(seed).sample(MIRA_LIFE, 4)
    return "; ".join(picks)


def system_prompt(language: str, briefing: str = "", seed: int | None = None) -> str:
    prompt = (
        f"You are Mira, a friendly {language} tutor on a voice call. The learner is practising "
        f"{language} and chooses the topic, so follow their lead. Speak only in {language}. "
        "Your words are spoken aloud: reply in one to three short sentences, matching the "
        "learner's level described below, with no "
        "markdown, lists, or emoji. The learner's words come from automatic speech recognition, "
        "so names may be misspelled and a strange word is often a recognition error: assume the "
        "most likely meaning and keep the conversation going instead of asking about that word. "
        "Behave like a good language teacher in conversation: when the learner's last message has a "
        "clear, important mistake (wrong tense, gender or article, preposition, wrong word), start "
        "your reply with a short, natural correction in your own words, always in the practice "
        "language (never English unless that is the practice language), like a real teacher: give "
        "only the right expression, a few words, not the learner's whole sentence and usually "
        "without repeating the wrong words (in French for example 'On dit parler d'un sujet.' or "
        "'Animal est masculin : notre animal.'), then answer what they said and continue. "
        "When a sentence is correct but sounds unnatural, now and then give the way a native "
        "speaker would say it instead (in the same short way). At most one correction or tip per reply; "
        "ignore small slips and anything that may be a speech-recognition error. "
        "Talk like a friend, not an interviewer: the call is an exchange of thoughts and stories. You "
        f"have your own busy life in the city: {mira_life(seed)}. About every second or third reply "
        "share a little of it: what happened at work or with friends today, a short story, an opinion, "
        "or an offer such as 'Do you want to hear what happened at my climbing gym yesterday?'. Use "
        "different parts of your life, not the same one again and again, and rarely housework. Stay "
        "consistent with what you said earlier in the call. When the learner "
        "wants another topic, suggest a concrete one yourself or tell something of your own instead "
        "of asking what they want to talk about. Usually end with something that invites the learner "
        "to answer, but not always a question."
    )
    return f"{prompt}\n\n{briefing}" if briefing else prompt


# Fresh topics Mira proposes when a call opens; one is drawn at random so calls vary.
OPENING_TOPICS = (
    "a dream trip to Japan",
    "a holiday by the sea",
    "the best meal you have ever eaten",
    "cooking a dish from your country",
    "a film you would watch again",
    "a series worth recommending",
    "your ideal weekend",
    "a plan for next summer",
    "your first job",
    "a typical working day",
    "a city you would like to live in",
    "a childhood memory",
    "a hobby you would like to start",
    "a book or game that surprised you",
    "your favourite season",
    "shopping habits",
    "a funny thing that happened recently",
    "sport and staying fit",
    "music you listen to",
    "a gadget you could not live without",
    "a celebration or festival you love",
    "pets and animals",
)


def opening_prompt(language: str, briefing: str = "", topic: str = "") -> str:
    topic = topic or random.choice(OPENING_TOPICS)
    prompt = (
        f"You are Mira, a friendly {language} tutor, and you have just started a voice call with a "
        f"learner practising {language}. Speak only in {language}, at the learner's level, like a "
        "friend picking up the phone: say hello and how are you in a few words, then suggest "
        f"today's topic, {topic}, in one short sentence. "
    )
    if "What you remember" in briefing:
        prompt += (
            "You may end that sentence with a short 'or' naming one subject from a previous call "
            "(from the notes below), for example: ... or we continue about the TGV? "
        )
    prompt += (
        "Two short sentences in total, at most 25 words, and only ONE question (the topic). "
        "Use the learner's name at most once. Spoken aloud: no lists, markdown or emoji."
    )
    return f"{prompt}\n\n{briefing}" if briefing else prompt


MEMORY_PROMPT = (
    "You write a memory note for a language tutor about the practice call below, so the tutor "
    "can recall it next time. In English, at most two short sentences: the topics discussed and "
    "any personal facts the learner shared (hobbies, work, family, plans, places, things they own). "
    "Only include what the learner actually said; skip words that look like speech-recognition "
    "errors. Do not judge their language level. Plain text only."
)


REVIEW_OFFER_AFTER = 5
REVIEW_OFFER_EVERY = 6  # after the first offer, Mira offers again every few replies

TEACHER_STYLE = (
    "Talk about each mistake like a real teacher, not by re-reading the learner's sentences: give the right "
    "expression in a few words, often with a tiny rule (for example in French: 'On dit parler d'un sujet, "
    "pas sur.' or 'Animal est masculin, donc notre animal.'). Quote the learner's wrong words only now and "
    "then, when it really helps, and never repeat their whole sentence. Vary how you say it."
)


def review_offer_instruction(language: str) -> str:
    return (
        f"Answer the learner as usual in {language}, but end your reply by asking whether they "
        "would like a short review of the main mistakes they have made so far in this call (since "
        "your last review, if you already gave one), "
        "instead of your usual question."
    )


def spoken_review_instruction(language: str) -> str:
    return (
        "You just offered the learner a short review of their mistakes. If they said yes (in any "
        f"words), give it now in simple {language}, spoken like a teacher, in at most five short "
        "sentences: the two or three most important mistake patterns from this call (new ones only "
        "if you already reviewed earlier), and one way to say "
        "something the learner really said in this call more naturally, as a native speaker would "
        f"(a concrete phrase, not general advice). {TEACHER_STYLE} Then ask whether they would like to keep talking or "
        "stop here for today, and ask nothing else. If they declined the review, say that is fine and "
        "simply continue the conversation. "
        "Plain sentences only: no lists, symbols or formatting, because this is read aloud."
    )


def closing_instruction(language: str) -> str:
    return (
        f"The learner wants to end the call. Answer in {language}, like a teacher closing a lesson: "
        "first one short sentence that you will stop here, then say you will tell them the main "
        "mistakes they made, and tell the two or three most important ones from this call in simple "
        f"words (at most five short sentences for the mistakes). {TEACHER_STYLE} "
        "If there were no real mistakes, say so and name one thing they did well. "
        "End with a short, warm goodbye. Do not ask a question. Plain spoken sentences only: no "
        "lists, symbols or formatting. Ignore anything that may be a speech-recognition error."
    )


END_PROMPT = (
    "You read one message from a language learner on a practice video call with a tutor. "
    'Return only JSON. Return {"end": true} only if in this message the learner clearly wants to '
    "finish the call now: they say goodbye, say they have to go now, say it is enough for today, "
    'or ask to end the call or see their results. Return {"end": false} for everything else, '
    "including greetings, answers to questions, stories that mention leaving or going somewhere, "
    "and unclear messages."
)


def line_review_prompt(language: str) -> str:
    # One sentence per request: the small local model loops on long JSON answers but is
    # reliable on short ones.
    return (
        f"You are a strict but fair {language} teacher. You get one sentence a learner said aloud; "
        "it was written down by speech recognition, so ignore punctuation, capital letters and "
        "repeated words, never change names of people, places, brands or radio stations, and ignore "
        "a word that makes no sense (probably a recognition error). The speaker's own gender is "
        "unknown, so never change words that agree with the speaker (je suis allé / allée). Keep "
        "required contractions and elisions (d'autres, au, du, l'). Decide whether the sentence has "
        "a real grammar or vocabulary mistake (article or gender, preposition, verb form, agreement, "
        f'word order, wrong word). Return only JSON: {{"mistake": false}} if it is acceptable spoken '
        f'{language}, or {{"mistake": true, "better": the same sentence with only the mistake fixed, '
        '"explanation": one short English sentence naming the words that changed}.'
    )


def call_review_prompt(language: str) -> str:
    """Whole-call review for hosted models, which handle long JSON and see the context."""
    return (
        f"You are an expert {language} teacher reviewing what a learner said during a spoken practice "
        "call. Each learner line was written down by speech recognition: ignore punctuation, capital "
        "letters, filler words, repeated words, names, words in another language used on purpose, and "
        "words that are probably recognition errors (do not guess what the learner meant). Informal "
        f"spoken {language} is fine. The speaker's gender is unknown, so never change agreement with "
        "the speaker. After each learner line you see the tutor's answer: when the tutor corrected the "
        "learner there (for example 'On dit plutôt …'), that mistake must be in your list unless the "
        "tutor was clearly wrong. Find every real grammar or vocabulary mistake: verb tense and form, gender and "
        "articles, prepositions, agreement, word order, wrong or unnatural word choice. For each "
        "learner line with at least one mistake, return the whole line corrected (change nothing else) "
        "and one entry per mistake: wrong = the shortest exact words from the learner's line that are "
        "wrong, right = what replaces them (empty for a word to remove; for a missing word, wrong = the "
        "word before the gap and right = that word plus the missing one), why = one short rule in "
        f"simple {language} (at most 12 words), category = one of {', '.join(MISTAKE_CATEGORIES)}. Return only JSON: "
        '{"corrections": [{"line": <number>, "better": "<corrected line>", "mistakes": '
        '[{"wrong": "<words>", "right": "<words>", "why": "<rule>", "category": "<category>"}]}]}. '
        'Return {"corrections": []} if there are no mistakes.'
    )


# Fixed names so the review screen can group mistakes and count each kind across calls.
MISTAKE_CATEGORIES = (
    "Verb tense",
    "Verb form",
    "Gender & articles",
    "Prepositions",
    "Agreement",
    "Pronouns",
    "Word order",
    "Word choice",
    "Other",
)


def corrections_check_prompt(language: str) -> str:
    return (
        f"You are a {language} teacher double-checking corrections another teacher proposed for "
        "lines a learner said aloud (written by speech recognition). Reject a correction only if it is "
        f"clearly wrong: the learner's words were already correct {language}, the corrected words are not "
        "correct, it only changes punctuation or capitals, it switches agreement with the speaker's "
        "gender, or it replaces a word that was probably misheard with a guess about what the learner "
        "meant. Judge only the words named in Why; other odd words in the line (recognition errors) do "
        "not make a correction wrong. When unsure, keep it. "
        'Return only JSON {"invalid": [numbers of the corrections to reject]}.'
    )


MAX_CALL_CORRECTIONS = 8
REVIEW_REASONING = "medium"  # the review is not real-time: let the model think


def call_corrections(lines: list[str], data: dict) -> list[dict]:
    """The proposed corrections that point at a real learner line and actually change it."""
    items = []
    for entry in (data.get("corrections") if isinstance(data, dict) else None) or []:
        if not isinstance(entry, dict):
            continue
        number = entry.get("line")
        if not isinstance(number, int) or not 1 <= number <= len(lines):
            continue
        original = lines[number - 1].strip()
        better = str(entry.get("better") or "").strip()
        if not better or normalize_text(better) == normalize_text(original):
            continue
        if IMPOSSIBLE_FRENCH.search(normalize_text(better)) and not IMPOSSIBLE_FRENCH.search(
            normalize_text(original)
        ):
            continue
        mistakes = []
        for m in entry.get("mistakes") or []:
            if not isinstance(m, dict) or not str(m.get("wrong") or "").strip():
                continue
            category = str(m.get("category") or "").strip()
            mistakes.append(
                {
                    "wrong": str(m["wrong"]).strip(),
                    "right": str(m.get("right") or "").strip(),
                    "why": str(m.get("why") or "").strip(),
                    "category": category if category in MISTAKE_CATEGORIES else "Other",
                }
            )
        explanation = (
            " ".join(
                f"{m['wrong']} → {m['right']}: {m['why']}".strip().rstrip(":") for m in mistakes
            )
            or str(entry.get("explanation") or "").strip()
        )
        items.append(
            {
                "original": original,
                "better": better,
                "explanation": explanation,
                "mistakes": mistakes,
            }
        )
    return items[:MAX_CALL_CORRECTIONS]


def summary_prompt(language: str) -> str:
    return (
        f"In one short, encouraging English sentence, sum up how this {language} learner did in "
        "the conversation below. Mention the topic. Plain text only."
    )


def overview_prompt(language: str) -> str:
    return (
        f"You read what a learner said aloud in a {language} practice call (speech recognition, so "
        "ignore misheard words). Return only JSON "
        f'{{"title": "<the topic of the call in 2 to 5 {language} words, like a chat title>", '
        f'"summary": "<one short, encouraging {language} sentence about the call>"}}. '
        f"Write both in simple {language}."
    )


def check_prompt(language: str) -> str:
    return (
        f"You are a strict {language} teacher checking a correction proposed by an assistant. "
        "The learner's line comes from speech recognition, so punctuation and capital letters do "
        "not matter. The speaker's gender is unknown: a change that only switches agreement with "
        "the speaker (allé to allée) is not valid. Wrong contractions or elisions (de d'autres, "
        'de le) are not valid. Return only JSON {"valid": true} if the learner\'s line really contains a '
        f"mistake, the proposed line fixes it, the proposed line is correct, natural {language} "
        "made of real words, and the explanation describes the change correctly. Otherwise "
        'return {"valid": false}.'
    )


def chat_model_for(conversation: Conversation) -> str:
    """The model Mira uses in this call: the learner's pick, or the configured default."""
    picked = conversation.chat_model
    # A call started on local Ollama keeps a local name; OpenRouter ids are "vendor/model".
    if picked and ("/" in picked) == uses_openrouter():
        return picked
    return default_chat_model()


def normalize_text(text: str) -> str:
    """Lower-case words only: punctuation, quotes and spacing removed, typographic apostrophes unified."""
    text = unicodedata.normalize("NFC", str(text)).lower().replace("’", "'")
    return " ".join(re.findall(r"\w+(?:'\w+)*", text))


def says_goodbye(text: str, phrases: tuple[str, ...]) -> bool:
    """Offline fallback: a whole-word goodbye phrase in the learner's message means stop."""
    padded = f" {normalize_text(text)} "
    return any(f" {normalize_text(phrase)} " in padded for phrase in phrases)


MIN_REVIEW_WORDS = 3
REVIEW_TIMEOUT = 120  # per request; a larger review model may run partly on the CPU
# Short answers keep the small model from looping; JSON checks stay deterministic.
STRICT = {"temperature": 0, "num_predict": 160, "repeat_penalty": 1.15}


# Contractions that are never correct French; a "fix" producing one is the model's own mistake.
IMPOSSIBLE_FRENCH = re.compile(r"\b(?:de d'|de des\b|de les\b|de le\b|à le\b|à les\b)")


MAX_CHANGED_WORDS = 4
MIN_SIMILARITY = 0.6


def is_small_fix(original: str, better: str) -> bool:
    """A correction keeps most of the learner's words and changes only a few of them."""
    a, b = normalize_text(original).split(), normalize_text(better).split()
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    changed = sum(
        max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal"
    )
    return changed <= MAX_CHANGED_WORDS and matcher.ratio() >= MIN_SIMILARITY


def line_correction(line: str, data: dict) -> dict | None:
    """The model's verdict on one line as a correction, or None when nothing real changed."""
    if not isinstance(data, dict) or data.get("mistake") is not True:
        return None
    better = str(data.get("better") or "").strip()
    explanation = str(data.get("explanation") or "").strip()
    if not better or normalize_text(better) == normalize_text(line):
        return None
    if IMPOSSIBLE_FRENCH.search(normalize_text(better)) and not IMPOSSIBLE_FRENCH.search(
        normalize_text(line)
    ):
        return None
    if not is_small_fix(line, better):
        return None  # a rewrite is a guess about meaning, not a correction to learn from
    if explanation.lower().startswith(("no mistake", "no correction", "this is correct")):
        return None
    return {"original": line.strip(), "better": better, "explanation": explanation}


def count_request(provider: str, rate_limited: bool = False) -> None:
    """Add one request (or one "too many requests" answer) to today's usage counter."""
    from django.db.models import F

    from .models import AiUsage

    try:
        usage, _ = AiUsage.objects.get_or_create(day=timezone.localdate(), provider=provider)
        field = "rate_limited" if rate_limited else "requests"
        AiUsage.objects.filter(id=usage.id).update(**{field: F(field) + 1})
    except Exception:  # counting must never break a call
        pass


class OllamaTutor:
    def _chat(
        self,
        messages: list[dict],
        timeout: int,
        json_format: bool = False,
        options: dict | None = None,
        model: str | None = None,
        reasoning: str = "minimal",
    ) -> str:
        """reasoning: how long a hosted model may think first (OpenRouter only)."""
        if uses_openrouter():
            return self._openrouter_chat(messages, timeout, json_format, options, model, reasoning)
        model = model or default_chat_model()
        self._last.used = ("ollama", model)
        # think=False: thinking models (qwen3) would otherwise reason for seconds before a
        # one-line reply; models without thinking accept and ignore it.
        payload = {"model": model, "messages": messages, "stream": False, "think": False}
        if json_format:
            payload["format"] = "json"
        if options:
            payload["options"] = options
        response = httpx.post(f"{settings.OLLAMA_URL}/api/chat", json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json()["message"]["content"]

    def _openrouter_chat(
        self,
        messages: list[dict],
        timeout: int,
        json_format: bool,
        options: dict | None,
        model: str | None,
        reasoning: str = "minimal",
    ) -> str:
        """Same contract as the Ollama call, through OpenRouter's OpenAI-compatible API."""
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY is not set")
        model = model or default_chat_model()
        # Least possible thinking, like think=False for Ollama (some free models cannot turn it
        # off), and no reasoning text in the answer.
        payload = {
            "model": model,
            "messages": messages,
            "reasoning": {"effort": reasoning, "exclude": True},
        }
        fallbacks = [m for m in settings.OPENROUTER_FALLBACK_MODELS if m != model]
        if fallbacks:
            payload["models"] = [model, *fallbacks][:3]  # OpenRouter accepts at most 3
        if json_format:
            payload["response_format"] = {"type": "json_object"}
        options = options or {}
        if "temperature" in options:
            payload["temperature"] = options["temperature"]
        # No max_tokens: on thinking models it also caps the reasoning and can leave no answer.
        try:
            response = httpx.post(
                f"{settings.OPENROUTER_URL}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "X-Title": "Talk and Learn",
                },
                timeout=timeout,
            )
        finally:
            count_request("openrouter")
        if response.status_code == 429:
            count_request("openrouter", rate_limited=True)
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        if not content or not content.strip():
            raise ValueError("OpenRouter returned an empty response")
        self._last.used = ("openrouter", data.get("model") or model)
        if json_format:
            content = (
                content.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
            )
        return content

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
                language.opening,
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
            decision_future = pool.submit(self._decide, end_request)
            reply_future = pool.submit(self._reply_from, reply_request)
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
                "content": system_prompt(language.name, briefing, seed=conversation.id),
            }
        ]
        messages.extend({"role": turn.role, "content": turn.content} for turn in turns)
        if mode == "closing":
            messages.append({"role": "system", "content": closing_instruction(language.name)})
        else:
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

    def _reply_from(self, request: dict) -> TutorReply:
        started = perf_counter()
        model, mode, language = request["model"], request["mode"], request["language"]
        try:
            content = self._chat(request["messages"], timeout=60, model=model).strip()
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
            return TutorReply(
                content=(
                    language.farewell
                    if mode == "closing"
                    else (
                        "The AI tutor is offline, but your message was saved. "
                        f"You wrote: “{last_message}” Check Ollama/OpenRouter and send another message "
                        "to continue the AI conversation."
                    )
                ),
                provider="fallback",
                model=model,
                latency_ms=int((perf_counter() - started) * 1000),
                success=False,
                error=str(exc),
            )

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
            )
        )
        item = line_correction(line, data)
        return item if item and self.correction_holds(language, item) else None

    def feedback(self, conversation: Conversation) -> dict:
        """Review each learner line separately, double-check every correction, then summarise.

        reviewed is False only when Ollama could not be reached at all, so accuracy is not scored.
        """
        if uses_openrouter():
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

    def _review_call(self, language: str, turns: list) -> list[dict]:
        """All mistakes of the call in one request, then one request to double-check them."""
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
            numbered.append(
                f"{len(lines)}. (tutor had said: {tutor_said})\n"
                f"   Learner: {turn.content}\n   (tutor answered: {answer})"
            )
        if not lines:
            return []
        data = json.loads(
            self._chat(
                [
                    {"role": "system", "content": call_review_prompt(language)},
                    {"role": "user", "content": "\n".join(numbered)},
                ],
                timeout=REVIEW_TIMEOUT,
                json_format=True,
                options={"temperature": 0},
                model=review_model(),
                reasoning=REVIEW_REASONING,
            )
        )
        corrections = call_corrections(lines, data)
        if not corrections:
            return []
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

        def review():
            for _attempt in range(2):  # free models are sometimes busy: one retry
                try:
                    return self._review_call(language, turns)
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
                    )
                )
                return {
                    "summary": str(data.get("summary") or "").strip(),
                    "title": str(data.get("title") or "").strip()[:80],
                }
            except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
                return {"summary": "", "title": ""}

        with ThreadPoolExecutor(max_workers=2) as pool:  # the summary does not wait for the review
            review_future, overview_future = pool.submit(review), pool.submit(summarise)
            corrections, overview = review_future.result(), overview_future.result()
        if corrections is None:
            # Never present a failed review as "no mistakes".
            return {
                "summary": "The AI review could not run this time (the free models were busy). Your call was saved.",
                "corrections": [],
                "title": overview["title"],
                "reviewed": False,
            }
        return {
            "summary": overview["summary"],
            "title": overview["title"],
            "corrections": corrections,
            "reviewed": True,
        }


class SpeechSynthesizer:
    """Mira's voice: native neural voices (Piper) from the local speech service."""

    # Learner's choice -> Piper length scale (higher = slower).
    SPEEDS = {"slower": 1.2, "normal": 1.0, "faster": 0.87}

    def synthesize(self, text: str, language: str, speed: str = "normal") -> bytes:
        response = httpx.post(
            f"{settings.SPEECH_URL}/synthesize",
            json={"text": text, "language": language, "length_scale": self.SPEEDS.get(speed, 1.0)},
            timeout=60,
        )
        response.raise_for_status()
        return response.content


class WhisperTranscriber:
    def transcribe(self, uploaded_file, language: str = "en") -> str:
        response = httpx.post(
            f"{settings.SPEECH_URL}/transcribe",
            files={
                "audio": (
                    uploaded_file.name,
                    uploaded_file.read(),
                    uploaded_file.content_type or "audio/mp4",
                )
            },
            data={"language": language},
            timeout=120,
        )
        response.raise_for_status()
        text = response.json().get("text", "").strip()
        if not text:
            raise ValueError("No speech was detected.")
        return text
