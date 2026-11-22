"""Turn a mistake (what the learner said -> the corrected sentence) into tap-to-answer exercises.

Everything here is deterministic: no LLM runs while practising, so sessions open instantly
and an exercise can only be as wrong as the verified correction it came from.
"""

import difflib
import hashlib
import random
import re

from tutor.services import normalize_text

KINDS = ("gap", "order", "choose")
GAP = "____"
MIN_ORDER_TILES, MAX_ORDER_TILES = 3, 10

# Words learners mix up, used as the third option of a gap exercise.
CONFUSABLE = {
    "en": [
        ["a", "an", "the"], ["in", "on", "at", "to", "into"], ["for", "of", "from", "with", "about"],
        ["is", "are", "was", "were", "be", "been"], ["do", "does", "did", "don't", "doesn't", "didn't"],
        ["have", "has", "had"], ["much", "many"], ["this", "that", "these", "those"],
        ["he", "she", "it", "they"], ["his", "her", "its", "their"], ["go", "goes", "went", "gone"],
    ],
    "fr": [
        ["le", "la", "les", "l'", "un", "une", "des"], ["du", "de", "de la", "des", "d'"],
        ["à", "au", "aux", "en", "dans", "sur", "chez", "à la"], ["mon", "ma", "mes"], ["ton", "ta", "tes"],
        ["son", "sa", "ses"], ["ce", "cet", "cette", "ces"], ["ai", "as", "a", "suis", "es", "est"],
        ["avons", "avez", "ont", "sommes", "êtes", "sont"], ["parti", "partie", "partis", "parties"],
        ["allé", "allée", "allés", "allées"],
    ],
    "de": [
        ["der", "die", "das", "den", "dem", "des"], ["ein", "eine", "einen", "einem", "einer"],
        ["mein", "meine", "meinen", "meinem", "meiner"], ["dein", "deine", "deinen", "deinem"],
        ["mit", "zu", "bei", "nach", "von", "aus"], ["in", "an", "auf", "im", "am", "ins"],
        ["bin", "bist", "ist", "habe", "hast", "hat"], ["sind", "seid", "haben", "habt"],
    ],
}

_EDGE = re.compile(r"^[^\w']+|[^\w']+$")
_LESSON_PREFIX = re.compile(r"^[^:]{3,40}:\s*")


def mistake_key(original: str, better: str) -> str:
    return hashlib.sha1(f"{normalize_text(original)}|{normalize_text(better)}".encode()).hexdigest()


def core(token: str) -> str:
    """A token without surrounding punctuation or quotes ("«radio»," -> "radio")."""
    return _EDGE.sub("", token.replace("’", "'"))


def _norm(token: str) -> str:
    return core(token).lower()


def lesson_sentence(prompt: str) -> str | None:
    """The wrong sentence inside a lesson prompt ("Correct this sentence: I go ..."), if it is one."""
    if "___" in prompt:
        return None  # fill-in prompts are not a sentence with a mistake
    return _LESSON_PREFIX.sub("", prompt).strip() or None


def changed_span(original: str, better: str):
    """The single place where the two sentences differ, or None if they differ in several places."""
    a, b = original.split(), better.split()
    na = [_norm(t) for t in a]
    nb = [_norm(t) for t in b]
    ops = [
        op for op in difflib.SequenceMatcher(None, na, nb, autojunk=False).get_opcodes()
        if op[0] != "equal" and any(na[op[1]:op[2]] + nb[op[3]:op[4]])  # ignore punctuation-only tokens
    ]
    if len(ops) != 1:
        return None
    _, i1, i2, j1, j2 = ops[0]
    if not 1 <= j2 - j1 <= 3 or i2 - i1 > 3:
        return None
    return b, j1, j2, a[i1:i2]


def _distractor(language: str, correct: str, wrong: str, rng: random.Random) -> str | None:
    taken = {correct.lower(), wrong.lower()}
    for word in (correct.lower(), wrong.lower()):
        for group in CONFUSABLE.get(language, []):
            if word in group:
                choices = [option for option in group if option not in taken]
                if choices:
                    return rng.choice(choices)
    return None


def _match_case(word: str, like: str) -> str:
    return word[:1].upper() + word[1:] if like[:1].isupper() else word


def gap_exercise(language: str, original: str, better: str, rng: random.Random) -> dict | None:
    span = changed_span(original, better)
    if not span:
        return None
    tokens, j1, j2, wrong_tokens = span
    correct = " ".join(core(t) for t in tokens[j1:j2]).strip()
    wrong = " ".join(core(t) for t in wrong_tokens).strip()
    if not correct:
        return None
    lead = re.match(r"^[^\w']*", tokens[j1]).group()
    trail = re.search(r"[^\w']*$", tokens[j2 - 1]).group()
    sentence = " ".join(tokens[:j1] + [f"{lead}{GAP}{trail}"] + tokens[j2:])
    options = [correct]
    if wrong and wrong.lower() != correct.lower():
        options.append(wrong)
    extra = _distractor(language, correct, wrong, rng)
    if extra:
        options.append(_match_case(extra, correct))
    if len(options) < 2:
        return None
    rng.shuffle(options)
    return {"kind": "gap", "instruction": "Fill the gap", "sentence": sentence, "options": options, "answer": correct}


def order_exercise(better: str, rng: random.Random) -> dict | None:
    tokens = better.split()
    if not MIN_ORDER_TILES <= len(tokens) <= MAX_ORDER_TILES:
        return None
    tiles = tokens[:]
    for _ in range(5):  # make sure the tiles do not start in the right order
        rng.shuffle(tiles)
        if tiles != tokens:
            break
    return {"kind": "order", "instruction": "Build the correct sentence", "tiles": tiles, "answer": " ".join(tokens)}


def choose_exercise(original: str, better: str, rng: random.Random) -> dict | None:
    if normalize_text(original) == normalize_text(better):
        return None
    options = [better, original]
    rng.shuffle(options)
    return {"kind": "choose", "instruction": "Which sentence is correct?", "options": options, "answer": better}


def build_exercise(language: str, original: str, better: str, rng: random.Random, preferred: int = 0) -> dict | None:
    """One exercise, trying the kinds in rotation from `preferred` so a session mixes them."""
    makers = {
        "gap": lambda: gap_exercise(language, original, better, rng),
        "order": lambda: order_exercise(better, rng),
        "choose": lambda: choose_exercise(original, better, rng),
    }
    for offset in range(len(KINDS)):
        exercise = makers[KINDS[(preferred + offset) % len(KINDS)]]()
        if exercise:
            return exercise
    return None
