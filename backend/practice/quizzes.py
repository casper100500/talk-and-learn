"""AI-written practice quizzes that target the learner's saved mistakes, at their level.

Two kinds, as in the learner's English lessons:
- choice: 10 sentences with one gap and four plausible options, one correct;
- build: 5 sentences to translate from the learner's own language with word tiles,
  including 2-3 plausible extra tiles.
The model writes the items; this module checks every item and drops a broken one, so the
phone never gets a question without exactly one right answer or a sentence it cannot build.
"""

import json
import random
import re
import unicodedata

import httpx

from accounts.models import NATIVE_LANGUAGES
from tutor.chat_models import review_model
from tutor.languages import get_language
from tutor.services import Tutor
from tutor.spending import PaidRequestRefused

from .models import Mistake

GAP = "____"
CHOICE_COUNT = 10
BUILD_COUNT = 5
MIN_ITEMS = {"choice": 5, "build": 3}
MISTAKES_USED = 8
QUIZ_TIMEOUT = 90

LEVEL_NAMES = {
    "beginner": "beginner (A1-A2): short sentences, present and simple past, everyday words",
    "intermediate": "intermediate (B1): everyday topics, common tenses and expressions",
    "advanced": "advanced (B2-C1): natural, idiomatic language, subtle grammar and word choice",
}


def _mistake_lines(mistakes: list[Mistake]) -> str:
    if not mistakes:
        return "(no saved mistakes yet: choose typical problems for this level)"
    return "\n".join(
        f"{n}. said \"{m.original}\" -> better \"{m.better}\"{f' ({m.explanation})' if m.explanation else ''}"
        for n, m in enumerate(mistakes, 1)
    )


def choice_prompt(language: str, level: str, mistakes: list[Mistake]) -> str:
    return (
        f"You are a {language} teacher writing a multiple-choice quiz for a {LEVEL_NAMES[level]} learner. "
        f"Write {CHOICE_COUNT} questions about grammar, vocabulary and natural expressions. Each question "
        f"is one natural {language} sentence with exactly one gap written {GAP} and four options "
        "(a word or a short phrase) that all look plausible, with exactly one correct answer. About "
        "seven questions practise the same rules as the learner's mistakes below, in NEW sentences "
        "(never copy their sentence); the rest cover typical problems for this level. "
        f"rule = the reason in at most 12 simple {language} words. mistake = the number of the "
        "mistake it practises, or null. Return only JSON: "
        '{"questions": [{"sentence": "<sentence with ____>", "options": ["<a>", "<b>", "<c>", "<d>"], '
        '"answer": "<the correct option, exactly>", "rule": "<rule>", "mistake": <number or null>}]}'
        f"\n\nThe learner's mistakes:\n{_mistake_lines(mistakes)}"
    )


def build_prompt(language: str, native: str, level: str, mistakes: list[Mistake]) -> str:
    return (
        f"You are a {language} teacher writing a sentence-building exercise for a {LEVEL_NAMES[level]} "
        f"learner whose own language is {native}. Write {BUILD_COUNT} items. Each item: source = a "
        f"natural {native} sentence; answer = its natural {language} translation, 4 to 10 words for "
        "this level; alternatives = other correct translations that use only the same words "
        "(often none); distractors = 2 or 3 single plausible wrong words that are NOT in the answer "
        "(a wrong tense, gender, preposition or article). Most items practise the rules of the "
        "learner's mistakes below, in new sentences. "
        f"rule = the key point in at most 12 simple {language} words. mistake = the number of the "
        "mistake it practises, or null. Return only JSON: "
        '{"items": [{"source": "<sentence>", "answer": "<translation>", "alternatives": [], '
        '"distractors": ["<w>", "<w>"], "rule": "<rule>", "mistake": <number or null>}]}'
        f"\n\nThe learner's mistakes:\n{_mistake_lines(mistakes)}"
    )


def normalize(text: str) -> str:
    """Compare answers ignoring case, accents of apostrophes, punctuation and spacing."""
    text = unicodedata.normalize("NFC", text).lower().replace("’", "'")
    text = re.sub(r"[.,!?;:«»\"()]", " ", text)
    return " ".join(text.split())


def words(text: str) -> list[str]:
    """The tiles of a sentence: its words, without the final punctuation."""
    return re.sub(r"[.!?…]+$", "", text.strip()).split()


def _mistake_id(item: dict, mistakes: list[Mistake]) -> int | None:
    number = item.get("mistake")
    if isinstance(number, int) and 1 <= number <= len(mistakes):
        return mistakes[number - 1].id
    return None


def check_choice(item: dict, mistakes: list[Mistake], rng: random.Random) -> dict | None:
    sentence = re.sub(r"_{2,}|…{2,}|\.{4,}", GAP, str(item.get("sentence") or "")).strip()
    options = [str(o).strip() for o in item.get("options") or [] if str(o).strip()]
    answer = str(item.get("answer") or "").strip()
    if sentence.count(GAP) != 1 or len(options) != 4 or len({normalize(o) for o in options}) != 4:
        return None
    matches = [o for o in options if normalize(o) == normalize(answer)]
    if len(matches) != 1:
        return None
    rng.shuffle(options)
    return {
        "sentence": sentence,
        "options": options,
        "answer": matches[0],
        "rule": str(item.get("rule") or "").strip(),
        "mistake_id": _mistake_id(item, mistakes),
    }


def check_build(item: dict, mistakes: list[Mistake], rng: random.Random) -> dict | None:
    source = str(item.get("source") or "").strip()
    answer = str(item.get("answer") or "").strip()
    tiles = words(answer)
    if not source or not 3 <= len(tiles) <= 14:
        return None
    answer_words = {normalize(t) for t in tiles}
    distractors = []
    for word in item.get("distractors") or []:
        word = str(word).strip()
        if (
            word
            and " " not in word
            and normalize(word) not in answer_words
            and word not in distractors
        ):
            distractors.append(word)
    all_tiles = tiles + distractors[:3]
    pool = sorted(normalize(t) for t in all_tiles)

    def buildable(sentence: str) -> bool:
        # Tile check: an accepted sentence must be made only of the tiles shown.
        left = list(pool)
        for word in words(sentence):
            if normalize(word) not in left:
                return False
            left.remove(normalize(word))
        return True

    accepted = [answer] + [
        str(a).strip()
        for a in item.get("alternatives") or []
        if str(a).strip() and buildable(str(a))
    ]
    rng.shuffle(all_tiles)
    return {
        "source": source,
        "tiles": all_tiles,
        "answer": " ".join(tiles),
        "accepted": sorted({normalize(" ".join(words(a))) for a in accepted}),
        "rule": str(item.get("rule") or "").strip(),
        "mistake_id": _mistake_id(item, mistakes),
    }


def make_quiz(user, language_code: str, kind: str, rng: random.Random | None = None) -> dict:
    """Ask the model for a quiz and keep only the items that pass the checks."""
    if kind not in MIN_ITEMS:
        raise ValueError(f"Unknown quiz kind: {kind}")
    rng = rng or random.Random()
    language = get_language(language_code).name
    level = user.level(language_code)
    mistakes = list(
        Mistake.objects.filter(user=user, language=language_code).order_by(
            "times_correct", "-created_at"
        )[:MISTAKES_USED]
    )
    if kind == "choice":
        prompt = choice_prompt(language, level, mistakes)
    else:
        native = NATIVE_LANGUAGES.get(user.native_language, "English")
        if native == language:
            native = "English" if language != "English" else "Ukrainian"
        prompt = build_prompt(language, native, level, mistakes)

    tutor = Tutor()
    for _ in range(2):  # one retry when the answer is broken or too short
        try:
            data = json.loads(
                tutor._chat(
                    [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": "Write the quiz now."},
                    ],
                    timeout=QUIZ_TIMEOUT,
                    json_format=True,
                    options={"temperature": 0.8},
                    model=review_model(),
                    purpose="other",
                    reasoning="low",
                )
            )
        except PaidRequestRefused:
            raise  # say why; a second try would be refused too
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            continue
        raw = (
            data.get("questions" if kind == "choice" else "items")
            if isinstance(data, dict)
            else None
        )
        check = check_choice if kind == "choice" else check_build
        items = [
            c for c in (check(i, mistakes, rng) for i in raw or [] if isinstance(i, dict)) if c
        ]
        if len(items) >= MIN_ITEMS[kind]:
            limit = CHOICE_COUNT if kind == "choice" else BUILD_COUNT
            return {"kind": kind, "level": level, "items": items[:limit]}
    raise ValueError("The quiz could not be written this time (the free models may be busy).")
