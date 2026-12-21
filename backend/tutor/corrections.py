"""Text rules for the review: which proposed corrections are real and worth showing."""

import difflib
import re
import unicodedata

from .prompts import MISTAKE_CATEGORIES


def normalize_text(text: str) -> str:
    """Lower-case words only: punctuation, quotes and spacing removed, typographic apostrophes unified."""
    text = unicodedata.normalize("NFC", str(text)).lower().replace("’", "'")
    return " ".join(re.findall(r"\w+(?:'\w+)*", text))


def says_goodbye(text: str, phrases: tuple[str, ...]) -> bool:
    """Offline fallback: a whole-word goodbye phrase in the learner's message means stop."""
    padded = f" {normalize_text(text)} "
    return any(f" {normalize_text(phrase)} " in padded for phrase in phrases)


MAX_CALL_CORRECTIONS = 20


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
