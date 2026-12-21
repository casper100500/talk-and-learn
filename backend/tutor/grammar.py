"""Quick corrections from LanguageTool, a rule-based grammar checker that runs on this PC.

It answers in well under a second and costs nothing, but it misses mistakes that need the
meaning of a sentence ("Yesterday I go"). So the learner sees its corrections while the AI
writes the review, and the AI gets them as hints.
"""

import logging
import re
import threading
from os.path import commonprefix

import httpx
from django.conf import settings

from .corrections import normalize_text

logger = logging.getLogger(__name__)

TIMEOUT = 6  # seconds; a help that comes late is no help
CHECKER_LANGUAGES = {"en": "en-US"}  # others have the same code as in the app
# The lines come from speech recognition: punctuation, capitals and spelling are not the
# learner's, and unknown words are mostly names.
IGNORED_CATEGORIES = "PUNCTUATION,TYPOGRAPHY,CASING,TYPOS,STYLE,REDUNDANCY,REPETITIONS_STYLE"
JE_BEFORE_VOWEL = re.compile(r"\b([Jj])e (?=[aeéêio])")


def _matches(language_code: str, text: str, timeout: float) -> list[dict]:
    response = httpx.post(
        f"{settings.LANGUAGETOOL_URL}/v2/check",
        data={
            "text": text,
            "language": CHECKER_LANGUAGES.get(language_code, language_code),
            "disabledCategories": IGNORED_CATEGORIES,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()["matches"]


def _best(language_code: str, wrong: str, suggestions: list[str]) -> str:
    """The first suggestion; in French the one that keeps most of the word's ending.

    After "si", LanguageTool offers "ai" and "avais" for "aurais"; the ending tells that the
    learner means "si j'avais ..., je voyagerais".
    """
    if language_code != "fr":
        return suggestions[0]
    return max(suggestions, key=lambda item: len(commonprefix([wrong[::-1], item[::-1]])))


def _corrected(language_code: str, line: str, matches: list[dict]) -> dict | None:
    """One learner line with its suggested fixes, in the same form as the AI's corrections."""
    better, free_until = line, len(line)
    mistakes: list[dict] = []
    # From the last to the first, so that the earlier positions stay right.
    for match in sorted(matches, key=lambda item: item["start"], reverse=True):
        start, end = match["start"], match["start"] + match["length"]
        wrong, right = line[start:end], match["right"]
        if end > free_until or normalize_text(wrong) == normalize_text(right):
            continue  # overlaps another fix, or changes only punctuation or capitals
        better = better[:start] + right + better[end:]
        free_until = start
        mistakes.insert(
            0, {"wrong": wrong, "right": right, "why": match["why"], "category": "Other"}
        )
    if language_code == "fr":
        better = JE_BEFORE_VOWEL.sub("\\1'", better)  # suis -> ai leaves "Je ai"
    if not mistakes:
        return None
    explanation = " ".join(f"{m['wrong']} → {m['right']}: {m['why']}" for m in mistakes)
    return {"original": line, "better": better, "explanation": explanation, "mistakes": mistakes}


def quick_corrections(language_code: str, lines: list[str]) -> dict[int, dict]:
    """Corrections by line number (from 0); empty when the checker is off or does not answer."""
    # LanguageTool counts characters outside the basic plane (emoji) as two.
    lines = ["".join(c if ord(c) <= 0xFFFF else " " for c in line) for line in lines]
    if not settings.LANGUAGETOOL_URL or not any(line.strip() for line in lines):
        return {}
    found: dict[int, list[dict]] = {}
    try:
        # One request for all lines; an empty line between them ends the sentence.
        matches = _matches(language_code, "\n\n".join(lines), TIMEOUT)
        starts = [sum(len(line) + 2 for line in lines[:number]) for number in range(len(lines))]
        for match in matches:
            number = max(n for n, start in enumerate(starts) if start <= match["offset"])
            start = match["offset"] - starts[number]
            if not match["replacements"] or start + match["length"] > len(lines[number]):
                continue
            found.setdefault(number, []).append(
                {
                    "start": start,
                    "length": match["length"],
                    "right": _best(
                        language_code,
                        lines[number][start : start + match["length"]],
                        [item["value"] for item in match["replacements"]],
                    ),
                    "why": match.get("shortMessage") or match["message"],
                }
            )
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        logger.warning("The grammar checker gave no answer: %s", exc)
        return {}
    corrected = {
        number: _corrected(language_code, lines[number], items) for number, items in found.items()
    }
    return {number: item for number, item in sorted(corrected.items()) if item}


def warm_up(language_code: str) -> None:
    """Let the checker load its rules while the call starts: the first check takes seconds."""
    if not settings.LANGUAGETOOL_URL:
        return

    def check() -> None:
        try:
            _matches(language_code, "Hello.", 60)
        except (httpx.HTTPError, KeyError, ValueError):
            pass

    threading.Thread(target=check, daemon=True).start()
