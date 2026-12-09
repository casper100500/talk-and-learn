import { LanguageCode } from './languages';

/** Interface texts in the language being practised (the learner wants full immersion). */
const en = {
  locale: 'en-GB',
  // Home
  homeEyebrow: 'TALK AND LEARN',
  homeTitle: 'What do you want to practise?',
  callTitle: 'Video call with Mira',
  callLine: (calls: number, average: number | null) => `${calls} call${calls === 1 ? '' : 's'} · average ${average ?? '–'}`,
  callLineEmpty: 'Talk freely, say goodbye for your review',
  practiceTitle: 'Practise my mistakes',
  practiceLine: (mistakes: number, mastered: number) => `${mistakes} mistake${mistakes === 1 ? '' : 's'} from your calls · ${mastered} mastered`,
  practiceLineEmpty: 'Tap-to-answer exercises from your calls',
  progressTitle: 'My progress',
  progressLine: (calls: number, answers: number) => `${calls} calls · ${answers} answers, all languages`,
  progressLineEmpty: 'Calls, scores and accuracy',
  // Call menu
  home: 'Home',
  calls: 'Calls',
  callMira: 'Call Mira',
  recentCalls: 'Recent calls',
  noCalls: 'Your finished calls and their reviews will appear here.',
  callMeta: (replies: number, mistakes: number, reviewed: boolean) =>
    `${replies} replies · ${reviewed ? `${mistakes} mistake${mistakes === 1 ? '' : 's'}` : 'not reviewed'}`,
  // Call
  calling: 'Calling…',
  cancelCall: 'Cancel the call',
  tapToSpeak: 'TAP TO SPEAK',
  miraThinking: 'MIRA IS THINKING',
  miraSpeaking: 'MIRA IS SPEAKING',
  preparingReviewButton: 'PREPARING REVIEW',
  callingButton: 'CALLING MIRA…',
  you: 'You',
  lights: ['Voice', 'AI', 'Reply'],
  callEnded: 'Call ended',
  preparingReview: 'Mira is preparing your review.\nThis takes about 15 seconds.',
  reviewFailed: 'Call ended. The review could not be generated.',
  micTitle: 'Microphone permission',
  micText: 'Allow microphone access to practise speaking.',
  recordingFailed: 'The recording could not be saved. Please try again.',
  leaveTitle: 'Leave the call?',
  leaveText: 'You will leave without a review. Use the red button to end the call and see your review.',
  stay: 'Stay',
  leave: 'Leave',
  // Review
  reviewTitle: 'Call review',
  pastCall: 'PAST CALL',
  callComplete: 'CALL COMPLETE',
  scoreLabels: { Excellent: 'Excellent', 'Great job': 'Great job', Good: 'Good', 'Keep practising': 'Keep practising', 'Getting started': 'Getting started' } as Record<string, string>,
  accuracy: 'Accuracy',
  fluency: 'Fluency',
  vocabulary: 'Vocabulary',
  mistakesCount: (total: number, kinds: number) =>
    total ? `${total} mistake${total === 1 ? '' : 's'} · ${kinds} type${kinds === 1 ? '' : 's'}` : 'No mistakes found',
  mistakeType: 'Mistake type',
  priority: 'Priority',
  priorities: { High: 'High', Medium: 'Medium', Low: 'Low' } as Record<string, string>,
  legendWrong: 'crossed out',
  legendSaid: ' = what you said, ',
  legendRight: 'green',
  legendCorrect: ' = correct',
  why: 'Why?',
  showConversation: 'Show full conversation ▾',
  hideConversation: 'Hide full conversation ▴',
  categories: {} as Record<string, string>,
  back: 'Back',
};

type Strings = typeof en;

const fr: Strings = {
  locale: 'fr-FR',
  homeEyebrow: 'PARLER ET APPRENDRE',
  homeTitle: "Qu'est-ce que tu veux pratiquer ?",
  callTitle: 'Appel vidéo avec Mira',
  callLine: (calls, average) => `${calls} appel${calls === 1 ? '' : 's'} · moyenne ${average ?? '–'}`,
  callLineEmpty: 'Parle librement, dis au revoir pour ton bilan',
  practiceTitle: 'Travailler mes erreurs',
  practiceLine: (mistakes, mastered) => `${mistakes} erreur${mistakes === 1 ? '' : 's'} de tes appels · ${mastered} maîtrisée${mastered === 1 ? '' : 's'}`,
  practiceLineEmpty: 'Des exercices tirés de tes appels',
  progressTitle: 'Mes progrès',
  progressLine: (calls, answers) => `${calls} appels · ${answers} réponses, toutes langues`,
  progressLineEmpty: 'Appels, scores et précision',
  home: 'Accueil',
  calls: 'Appels',
  callMira: 'Appeler Mira',
  recentCalls: 'Appels récents',
  noCalls: 'Tes appels terminés et leurs bilans apparaîtront ici.',
  callMeta: (replies, mistakes, reviewed) =>
    `${replies} réponses · ${reviewed ? `${mistakes} erreur${mistakes === 1 ? '' : 's'}` : 'sans bilan'}`,
  calling: 'Appel en cours…',
  cancelCall: "Annuler l'appel",
  tapToSpeak: 'APPUIE POUR PARLER',
  miraThinking: 'MIRA RÉFLÉCHIT',
  miraSpeaking: 'MIRA PARLE',
  preparingReviewButton: 'BILAN EN COURS',
  callingButton: 'APPEL DE MIRA…',
  you: 'Toi',
  lights: ['Voix', 'IA', 'Réponse'],
  callEnded: 'Appel terminé',
  preparingReview: 'Mira prépare ton bilan.\nÇa prend environ 15 secondes.',
  reviewFailed: "Appel terminé. Le bilan n'a pas pu être préparé.",
  micTitle: 'Microphone',
  micText: "Autorise l'accès au microphone pour parler.",
  recordingFailed: "L'enregistrement n'a pas pu être sauvegardé. Réessaie.",
  leaveTitle: "Quitter l'appel ?",
  leaveText: "Tu partiras sans bilan. Utilise le bouton rouge pour terminer l'appel et voir ton bilan.",
  stay: 'Rester',
  leave: 'Quitter',
  reviewTitle: "Bilan de l'appel",
  pastCall: 'APPEL PASSÉ',
  callComplete: 'APPEL TERMINÉ',
  scoreLabels: { Excellent: 'Excellent', 'Great job': 'Très bien', Good: 'Bien', 'Keep practising': 'Continue comme ça', 'Getting started': 'Bon début' },
  accuracy: 'Précision',
  fluency: 'Aisance',
  vocabulary: 'Vocabulaire',
  mistakesCount: (total, kinds) =>
    total ? `${total} erreur${total === 1 ? '' : 's'} · ${kinds} type${kinds === 1 ? '' : 's'}` : 'Aucune erreur trouvée',
  mistakeType: "Type d'erreur",
  priority: 'Priorité',
  priorities: { High: 'Haute', Medium: 'Moyenne', Low: 'Basse' },
  legendWrong: 'barré',
  legendSaid: ' = ce que tu as dit, ',
  legendRight: 'vert',
  legendCorrect: ' = correct',
  why: 'Pourquoi ?',
  showConversation: 'Voir toute la conversation ▾',
  hideConversation: 'Masquer la conversation ▴',
  categories: {
    'Verb tense': 'Temps du verbe',
    'Verb form': 'Forme du verbe',
    'Gender & articles': 'Genre et articles',
    Prepositions: 'Prépositions',
    Agreement: 'Accord',
    Pronouns: 'Pronoms',
    'Word order': 'Ordre des mots',
    'Word choice': 'Choix des mots',
    Other: 'Autre',
    Corrections: 'Corrections',
  },
  back: 'Retour',
};

const STRINGS: Record<LanguageCode, Strings> = { en, fr };

export function strings(code: LanguageCode): Strings {
  return STRINGS[code] ?? en;
}

export type { Strings };

export function formatDate(iso: string, t: Strings): string {
  const date = new Date(iso);
  return `${date.toLocaleDateString(t.locale, { day: 'numeric', month: 'short' })}, ${date.toLocaleTimeString(t.locale, { hour: '2-digit', minute: '2-digit' })}`;
}
