"""Languages Mira can practise, with the fixed lines she says in each one."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PracticeLanguage:
    code: str
    name: str
    opening: str
    farewell: str
    check_in: str
    # Offline fallback when Ollama cannot decide whether the learner wants to stop.
    goodbye_phrases: tuple[str, ...] = ()


LANGUAGES = {
    "en": PracticeLanguage(
        code="en",
        name="English",
        opening="Hi there! I'm Mira. What topic would you like to talk about today?",
        farewell="It was really nice talking to you, but I have to go now. See you next time!",
        check_in="Shall we keep talking, or is that all for today?",
        goodbye_phrases=(
            "bye", "goodbye", "that's all", "that is all", "that's it", "enough", "no more",
            "results", "review", "finish", "i have to go", "i need to go", "no thanks", "no thank you",
        ),
    ),
    "fr": PracticeLanguage(
        code="fr",
        name="French",
        opening="Salut ! Je suis Mira. De quel sujet aimerais-tu parler aujourd'hui ?",
        farewell="C'était vraiment sympa de parler avec toi, mais je dois y aller. À la prochaine !",
        check_in="On continue à parler, ou c'est tout pour aujourd'hui ?",
        goodbye_phrases=(
            "au revoir", "c'est tout", "ça suffit", "ca suffit", "résultats",
            "fini", "je dois y aller", "je dois partir", "non merci", "à la prochaine", "bye",
        ),
    ),
    "de": PracticeLanguage(
        code="de",
        name="German",
        opening="Hallo! Ich bin Mira. Worüber möchtest du heute sprechen?",
        farewell="Es war wirklich schön, mit dir zu sprechen, aber ich muss jetzt los. Bis zum nächsten Mal!",
        check_in="Wollen wir weiterreden, oder ist das alles für heute?",
        goodbye_phrases=(
            "tschüss", "tschüs", "auf wiedersehen", "das war's", "das wars", "das ist alles", "genug",
            "ergebnisse", "schluss", "ich muss gehen", "ich muss los", "nein danke", "bye",
        ),
    ),
}
DEFAULT_LANGUAGE = "en"
LANGUAGE_CHOICES = [(code, language.name) for code, language in LANGUAGES.items()]


def get_language(code: str | None) -> PracticeLanguage:
    return LANGUAGES.get(code or DEFAULT_LANGUAGE, LANGUAGES[DEFAULT_LANGUAGE])
