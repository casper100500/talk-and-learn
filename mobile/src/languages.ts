// Keep the openings in sync with backend/tutor/languages.py (the backend stores them as Mira's first turn).
// Adding a language: see "Adding a language" in README.md.
export type LanguageCode = 'en' | 'fr';

export type PracticeLanguage = {
  code: LanguageCode;
  name: string;
  nativeName: string;
  speechLocale: string;
  /** 'device': phone text-to-speech. 'server': native neural voice from the backend. */
  voice: 'device' | 'server';
  opening: string;
};

export const LANGUAGES: PracticeLanguage[] = [
  {
    code: 'en',
    name: 'English',
    nativeName: 'English',
    speechLocale: 'en-US',
    // The PC's native English voice: a phone's own text-to-speech may read English with
    // another language's voice (heard as a Russian accent on one phone).
    voice: 'server',
    opening: 'Hi! How are you today? What would you like to talk about?',
  },
  {
    code: 'fr',
    name: 'French',
    nativeName: 'Français',
    speechLocale: 'fr-FR',
    voice: 'server',
    opening: "Salut ! Comment ça va aujourd'hui ? De quoi aimerais-tu parler ?",
  },
];
