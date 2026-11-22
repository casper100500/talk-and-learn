"""Languages Mira can practise, with the fixed lines she says in each one."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PracticeLanguage:
    code: str
    name: str
    opening: str
    farewell: str
    # Offline fallback when Ollama cannot tell whether the learner is ending the call.
    # Only unambiguous goodbyes: the check runs on every message, mid-conversation too.
    goodbye_phrases: tuple[str, ...] = ()


LANGUAGES = {
    "en": PracticeLanguage(
        code="en",
        name="English",
        opening="Hi! How are you today? What would you like to talk about?",
        farewell="It was really nice talking to you. See you next time, bye!",
        goodbye_phrases=(
            "bye", "goodbye", "good bye", "i have to go now", "i need to go now", "i have to go",
            "that's all for today", "let's finish here", "let's stop here", "see you next time",
        ),
    ),
    "fr": PracticeLanguage(
        code="fr",
        name="French",
        opening="Salut ! Comment ça va aujourd'hui ? De quoi aimerais-tu parler ?",
        farewell="C'était vraiment sympa de parler avec toi. À la prochaine, au revoir !",
        goodbye_phrases=(
            "au revoir", "à la prochaine", "à bientôt", "je dois y aller", "je dois partir",
            "c'est tout pour aujourd'hui", "on s'arrête là", "on arrête là", "bye",
        ),
    ),
    "de": PracticeLanguage(
        code="de",
        name="German",
        opening="Hallo! Wie geht es dir heute? Worüber möchtest du sprechen?",
        farewell="Es war wirklich schön, mit dir zu sprechen. Bis zum nächsten Mal, tschüss!",
        goodbye_phrases=(
            "tschüss", "tschüs", "auf wiedersehen", "bis zum nächsten mal", "bis bald",
            "ich muss gehen", "ich muss los", "das war's für heute", "das wars für heute",
            "hören wir hier auf", "bye",
        ),
    ),
}
DEFAULT_LANGUAGE = "en"
LANGUAGE_CHOICES = [(code, language.name) for code, language in LANGUAGES.items()]


def get_language(code: str | None) -> PracticeLanguage:
    return LANGUAGES.get(code or DEFAULT_LANGUAGE, LANGUAGES[DEFAULT_LANGUAGE])
