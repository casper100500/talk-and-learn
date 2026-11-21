import { useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';

import { api } from './api';
import { Button } from './Button';
import { styles } from './theme';
import { Lesson } from './types';

type Feedback = { is_correct: boolean; expected_answer: string; explanation: string };

export function LessonScreen({ lesson, token, onBack, onTutor }: {
  lesson: Lesson;
  token: string;
  onBack: () => void;
  onTutor: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState('');
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const exercise = lesson.exercises[index];

  async function checkAnswer() {
    if (!exercise) return;
    setLoading(true);
    setError('');
    try {
      const result = await api<Feedback>(
        `/lessons/${lesson.id}/answer/`,
        { method: 'POST', body: JSON.stringify({ exercise_id: exercise.id, answer }) },
        token,
      );
      setFeedback(result);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to check the answer.');
    } finally {
      setLoading(false);
    }
  }

  function next() {
    setIndex((current) => current + 1);
    setAnswer('');
    setFeedback(null);
  }

  const finished = index >= lesson.exercises.length;
  return (
    <ScrollView contentContainerStyle={styles.page} keyboardShouldPersistTaps="handled">
      <Pressable onPress={onBack}><Text style={styles.back}>‹ Lessons</Text></Pressable>
      <Text style={styles.eyebrow}>LESSON {lesson.order}</Text>
      <Text style={styles.title}>{lesson.title}</Text>
      {finished ? (
        <View style={styles.completeCard}>
          <Text style={styles.completeIcon}>✓</Text>
          <Text style={styles.heroTitle}>Lesson complete</Text>
          <Text style={styles.heroText}>Now use the same grammar in a real conversation.</Text>
          <Button label="Talk to the AI tutor" onPress={onTutor} />
        </View>
      ) : exercise ? (
        <View style={styles.exerciseCard}>
          <Text style={styles.meta}>QUESTION {index + 1} OF {lesson.exercises.length}</Text>
          <Text style={styles.question}>{exercise.prompt}</Text>
          <TextInput
            style={[styles.input, styles.answerInput]}
            value={answer}
            onChangeText={setAnswer}
            placeholder="Type your answer"
            multiline
            editable={!feedback}
          />
          {!!error && <Text style={styles.error}>{error}</Text>}
          {feedback && (
            <View style={[styles.feedback, feedback.is_correct ? styles.feedbackGood : styles.feedbackTry]}>
              <Text style={styles.feedbackTitle}>{feedback.is_correct ? 'Correct!' : 'Almost there'}</Text>
              {!feedback.is_correct && <Text style={styles.cardText}>Answer: {feedback.expected_answer}</Text>}
              <Text style={styles.cardText}>{feedback.explanation}</Text>
            </View>
          )}
          <Button label={feedback ? 'Continue' : loading ? 'Checking…' : 'Check answer'} onPress={feedback ? next : checkAnswer} disabled={loading || (!feedback && !answer.trim())} />
        </View>
      ) : null}
    </ScrollView>
  );
}
