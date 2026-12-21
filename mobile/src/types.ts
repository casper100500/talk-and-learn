export type Level = 'beginner' | 'intermediate' | 'advanced';
export type User = {
  id: number;
  email: string;
  name: string;
  first_name: string;
  needs_name: boolean;
  levels: Record<string, Level>;
  native_language: string;
  /** Mira corrects important mistakes during the call; otherwise only the review shows them. */
  correct_during_call: boolean;
};
export type AiProvider = 'openrouter' | 'openai' | 'ollama';
export type Exercise = { id: number; prompt: string; order: number };
export type Lesson = {
  id: number;
  title: string;
  description: string;
  language: string;
  order: number;
  exercise_count: number;
  exercises: Exercise[];
};
export type ChatMessage = { role: 'user' | 'assistant'; content: string };
/** One mistake inside a corrected sentence; category groups the review screen. */
export type Mistake = { wrong: string; right: string; why: string; category: string };
export type Correction = { original: string; better: string; explanation: string; mistakes?: Mistake[] };
export type ConversationFeedback = { summary: string; corrections: Correction[]; strengths?: string[] };
export type ConversationScore = {
  overall: number | null;
  label: string;
  replies: number;
  wrong_replies: number;
  words: number;
  unique_words: number;
  corrections: number;
};
export type ChatModel = { name: string; size_gb: number | null; parameters: string; family: string; default: boolean };
export type ChatModels = { default: string; review_model: string; models: ChatModel[] };

export type Transcript = {
  transcript: string;
  /** Time the server spent on Whisper; the rest of the wait is the upload. */
  server_ms: number;
};

export type CallStart = {
  conversation_id: number;
  /** Mira's greeting with topic ideas, written for this learner. */
  opening: string;
  provider: string;
  model: string;
};

export type VoiceReply = {
  conversation_id: number;
  /** Only from /tutor/voice/; /tutor/messages/ already knows the text. */
  transcript?: string;
  /** Time the server spent on Mira's answer (and the review when the call ends). */
  server_ms?: number;
  reply: string;
  provider: string;
  /** Model (Ollama or OpenRouter) that wrote this reply. */
  model: string;
  turn_count: number;
  /** True when the learner said goodbye: `reply` is Mira's farewell and the review is included. */
  completed: boolean;
  feedback: ConversationFeedback | null;
  score: ConversationScore | null;
};
export type Screen = 'home' | 'calls' | 'call' | 'practice' | 'progress' | 'language' | 'settings';

/** A finished call in the video call menu. */
export type RecentCall = {
  id: number;
  language: string;
  completed_at: string;
  title: string;
  replies: number;
  mistakes: number;
  reviewed: boolean;
  result: string;
};

export type FinishedConversation = {
  conversation_id: number;
  language: string;
  completed_at: string | null;
  feedback: ConversationFeedback;
  score: ConversationScore;
  turns: ChatMessage[];
};

export type AnswerFeedback = { is_correct: boolean; expected_answer: string; explanation: string };

export type Progress = {
  streak_days: number;
  active_days: number;
  calls: {
    completed: number;
    average_score: number | null;
    best_score: number | null;
    recent: { id: number; language: string; completed_at: string; score: ConversationScore | null }[];
  };
  mistakes: { saved: number; mastered: number };
  sentences: {
    answered: number;
    correct: number;
    accuracy: number | null;
    recent: {
      id: string;
      language: string;
      prompt: string;
      answer: string;
      expected_answer: string;
      is_correct: boolean;
      created_at: string;
    }[];
  };
  languages: {
    code: string;
    name: string;
    calls: number;
    average_score: number | null;
    sentences: number;
    accuracy: number | null;
    mistakes: number;
    mastered: number;
  }[];
};

/** What the backend tells Mira before each reply (GET /tutor/memory/). */
export type MiraMemory = {
  notes: { conversation_id: number; language: string; completed_at: string; memory: string }[];
  weak_points: { id: number; original: string; better: string }[];
};

export type ExerciseKind ='gap' | 'order' | 'choose';

/** A tap-to-answer exercise built from a call mistake (or a lesson sentence). */
export type PracticeExercise = {
  key: string;
  kind: ExerciseKind;
  source: 'call' | 'lesson';
  mistake_id: number | null;
  exercise_id: number | null;
  instruction: string;
  /** gap: the corrected sentence with "____" where the fix goes. */
  sentence?: string;
  /** gap and choose: the choices. */
  options?: string[];
  /** order: shuffled words of the corrected sentence. */
  tiles?: string[];
  answer: string;
  original: string;
  better: string;
  explanation: string;
};

export type PracticeSession = { language: string; mistakes_saved: number; exercises: PracticeExercise[] };

/** AI-written practice (POST /practice/quiz/). */
export type ChoiceItem = { sentence: string; options: string[]; answer: string; rule: string; mistake_id: number | null };
export type BuildItem = { source: string; tiles: string[]; answer: string; accepted: string[]; rule: string; mistake_id: number | null };
export type Quiz =
  | { kind: 'choice'; level: Level; items: ChoiceItem[] }
  | { kind: 'build'; level: Level; items: BuildItem[] };

/** What Settings shows about Mira's AI; the backend picks the model, the learner does not. */
export type AiStatus = {
  provider: AiProvider;
  /** The ones the owner allowed for this learner. */
  options: { provider: AiProvider; ready: boolean }[];
  /** True when the backend finds a free model by itself. */
  automatic: boolean;
  model: string;
  last_answer_ms: number | null;
  last_answer_at: string | null;
  /** How many free models OpenRouter lists; null when not in automatic mode. */
  free_models: number | null;
  free_models_checked_at: string | null;
  requests_today: number | null;
  refused_today: number;
  daily_limit: number | null;
  /** The result of the last "check now". */
  check: { ok: boolean; model: string; error: string; latency_ms: number; checked_at: string } | null;
  /** What the OpenAI requests cost, in US dollars; null with the other providers. */
  spending: Spending | null;
};

/** How long the money lasts with days like the usual practice days. */
export type PracticeForecast = {
  days_counted: number;
  calls_per_day: number;
  per_day: number;
  per_month: number;
  /** null: no limit is set on the PC. */
  days_left: number | null;
  days_to_reset: number;
  /** The day the monthly limit starts again, YYYY-MM-DD. */
  resets_on: string;
};

export type Spending = {
  state: 'ok' | 'near' | 'reached' | 'no_price';
  /** openai: with the amounts OpenAI reports; app: only the app's own count. */
  origin: 'openai' | 'app' | 'openai_failed';
  /** null: no limit is set on the PC. */
  limit: number | null;
  left: number | null;
  spent: number;
  today: number;
  chat: number;
  review: number;
  other: number;
  /** Reported by OpenAI but not counted by this app: older requests or other uses of the key. */
  elsewhere: number;
  per_call: number | null;
  /** null before the first practice day with OpenAI. */
  practice: PracticeForecast | null;
};

/** Today's online AI requests, shared by every learner of the PC. */
export type AiUsage = {
  provider: 'openrouter' | 'openai' | 'ollama';
  requests: number | null;
  rate_limited: number;
  free_tier?: boolean | null;
  daily_limit: number | null;
};
