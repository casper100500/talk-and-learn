// Keep the openings in sync with backend/tutor/languages.py (the backend stores them as Mira's first turn).
export type LanguageCode = 'en' | 'fr' | 'de';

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
    voice: 'device',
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
  {
    code: 'de',
    name: 'German',
    nativeName: 'Deutsch',
    speechLocale: 'de-DE',
    voice: 'server',
    opening: 'Hallo! Wie geht es dir heute? Worüber möchtest du sprechen?',
  },
];
