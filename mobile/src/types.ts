export type User = { id: number; email: string; name: string };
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
export type Correction = { original: string; better: string; explanation: string };
export type ConversationFeedback = { summary: string; corrections: Correction[] };
export type ConversationScore = {
  overall: number;
  label: string;
  accuracy: number | null;
  fluency: number;
  vocabulary: number;
  replies: number;
  words: number;
  unique_words: number;
  corrections: number;
};
export type VoiceReply = {
  conversation_id: number;
  transcript: string;
  reply: string;
  provider: string;
  turn_count: number;
  max_turns: number;
  /** Mira just asked whether to keep talking; the next answer decides. */
  check_in: boolean;
  /** How the LLM read the learner's answer to that question. */
  decision: 'continue' | 'end' | null;
  completed: boolean;
  feedback: ConversationFeedback | null;
  score: ConversationScore | null;
};
export type Screen = 'home' | 'call' | 'drill' | 'progress' | 'language';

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
  sentences: {
    answered: number;
    correct: number;
    accuracy: number | null;
    recent: {
      id: number;
      language: string;
      prompt: string;
      answer: string;
      expected_answer: string;
      is_correct: boolean;
      created_at: string;
    }[];
  };
  languages: { code: string; name: string; calls: number; average_score: number | null; sentences: number; accuracy: number | null }[];
};
