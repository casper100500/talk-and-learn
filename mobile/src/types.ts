export type User = { id: number; email: string; name: string };
export type Exercise = { id: number; prompt: string; order: number };
export type Lesson = {
  id: number;
  title: string;
  description: string;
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
  completed: boolean;
  feedback: ConversationFeedback | null;
  score: ConversationScore | null;
};
export type Screen = 'home' | 'lesson' | 'tutor';

export type FinishedConversation = {
  conversation_id: number;
  language: string;
  feedback: ConversationFeedback;
  score: ConversationScore;
  turns: ChatMessage[];
};
