// Keep the openings in sync with backend/tutor/languages.py (the backend stores them as Mira's first turn).
export type LanguageCode = 'en' | 'fr' | 'de';

export type PracticeLanguage = {
  code: LanguageCode;
  name: string;
  nativeName: string;
  speechLocale: string;
  opening: string;
};

export const LANGUAGES: PracticeLanguage[] = [
  {
    code: 'en',
    name: 'English',
    nativeName: 'English',
    speechLocale: 'en-US',
    opening: "Hi there! I'm Mira. What topic would you like to talk about today?",
  },
  {
    code: 'fr',
    name: 'French',
    nativeName: 'Français',
    speechLocale: 'fr-FR',
    opening: "Salut ! Je suis Mira. De quel sujet aimerais-tu parler aujourd'hui ?",
  },
  {
    code: 'de',
    name: 'German',
    nativeName: 'Deutsch',
    speechLocale: 'de-DE',
    opening: 'Hallo! Ich bin Mira. Worüber möchtest du heute sprechen?',
  },
];
