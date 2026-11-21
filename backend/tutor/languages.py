"""Languages Mira can practise, with the fixed lines she says in each one."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PracticeLanguage:
    code: str
    name: str
    opening: str
    farewell: str


LANGUAGES = {
    "en": PracticeLanguage(
        code="en",
        name="English",
        opening="Hi there! I'm Mira. What topic would you like to talk about today?",
        farewell="It was really nice talking to you, but I have to go now. See you next time!",
    ),
    "fr": PracticeLanguage(
        code="fr",
        name="French",
        opening="Salut ! Je suis Mira. De quel sujet aimerais-tu parler aujourd'hui ?",
        farewell="C'était vraiment sympa de parler avec toi, mais je dois y aller. À la prochaine !",
    ),
    "de": PracticeLanguage(
        code="de",
        name="German",
        opening="Hallo! Ich bin Mira. Worüber möchtest du heute sprechen?",
        farewell="Es war wirklich schön, mit dir zu sprechen, aber ich muss jetzt los. Bis zum nächsten Mal!",
    ),
}
DEFAULT_LANGUAGE = "en"
LANGUAGE_CHOICES = [(code, language.name) for code, language in LANGUAGES.items()]


def get_language(code: str | None) -> PracticeLanguage:
    return LANGUAGES.get(code or DEFAULT_LANGUAGE, LANGUAGES[DEFAULT_LANGUAGE])
