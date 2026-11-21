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
export type Screen = 'home' | 'lesson' | 'tutor';

