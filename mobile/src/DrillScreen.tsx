import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Button } from './Button';
import { Flag } from './Flag';
import { PracticeLanguage } from './languages';
import { diffWords } from './textDiff';
import { styles } from './theme';
import { AnswerFeedback, Lesson } from './types';

/** Sentence-correction practice for the chosen language: lesson list, then one sentence at a time. */
export function DrillScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const [lessons, setLessons] = useState<Lesson[]>();
  const [lesson, setLesson] = useState<Lesson>();
  const [error, setError] = useState('');

  useEffect(() => {
    api<Lesson[]>(`/lessons/?language=${language.code}`, {}, token)
      .then((items) => {
        const available = items.filter((item) => item.exercises.length > 0);
        setLessons(available);
        if (available.length === 1) setLesson(available[0]);
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Unable to load the sentences.'));
  }, [language.code, token]);

  const back = lesson && lessons && lessons.length > 1 ? () => setLesson(undefined) : onExit;

  return (
    <KeyboardAvoidingView style={[styles.app, { paddingTop: insets.top }]} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back" onPress={back} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  {back === onExit ? 'Home' : 'Lessons'}</Text>
        </Pressable>
      </View>
      {error ? (
        <View style={styles.centered}><Text style={styles.error}>{error}</Text></View>
      ) : !lessons ? (
        <ActivityIndicator style={styles.centered} />
      ) : lesson ? (
        <Exercises key={lesson.id} lesson={lesson} token={token} onExit={onExit} bottomInset={insets.bottom} />
      ) : (
        <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
          <View style={styles.drillTitleRow}>
            <View style={styles.flagFrame}><Flag code={language.code} width={34} /></View>
            <Text style={styles.eyebrow}>FIX THE SENTENCE · {language.name.toUpperCase()}</Text>
          </View>
          <Text style={styles.title}>Choose a lesson</Text>
          {lessons.length === 0 && <Text style={styles.cardText}>No sentences for {language.name} yet.</Text>}
          {lessons.map((item, index) => (
            <Pressable key={item.id} onPress={() => setLesson(item)} style={({ pressed }) => [styles.lessonCard, pressed && styles.buttonMuted]}>
              <View style={styles.lessonNumber}><Text style={styles.lessonNumberText}>{index + 1}</Text></View>
              <View style={styles.flex}>
                <Text style={styles.cardTitle}>{item.title}</Text>
                <Text style={styles.cardText}>{item.description}</Text>
                <Text style={styles.meta}>{item.exercises.length} sentences</Text>
              </View>
              <Text style={styles.chevron}>›</Text>
            </Pressable>
          ))}
        </ScrollView>
      )}
    </KeyboardAvoidingView>
  );
}

function Exercises({ lesson, token, onExit, bottomInset }: { lesson: Lesson; token: string; onExit: () => void; bottomInset: number }) {
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState('');
  const [submitted, setSubmitted] = useState('');
  const [feedback, setFeedback] = useState<AnswerFeedback>();
  const [correct, setCorrect] = useState(0);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState('');
  const total = lesson.exercises.length;
  const exercise = lesson.exercises[index];

  async function check() {
    if (!exercise || !answer.trim()) return;
    setChecking(true);
    setError('');
    try {
      const result = await api<AnswerFeedback>(
        `/lessons/${lesson.id}/answer/`,
        { method: 'POST', body: JSON.stringify({ exercise_id: exercise.id, answer }) },
        token,
      );
      setSubmitted(answer.trim());
      setFeedback(result);
      if (result.is_correct) setCorrect((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to check the answer.');
    } finally {
      setChecking(false);
    }
  }

  function next() {
    setIndex((value) => value + 1);
    setAnswer('');
    setFeedback(undefined);
  }

  function restart() {
    setIndex(0);
    setCorrect(0);
    setAnswer('');
    setFeedback(undefined);
  }

  if (!exercise) {
    const percent = Math.round((correct / Math.max(1, total)) * 100);
    return (
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: bottomInset + 28 }]}>
        <View style={styles.completeCard}>
          <Text style={styles.completeIcon}>✓</Text>
          <Text style={styles.heroTitle}>Lesson complete</Text>
          <Text style={styles.scoreValue}>{correct} / {total}</Text>
          <Text style={styles.heroText}>{percent}% correct on the first try.</Text>
        </View>
        <Button label="Practise again" onPress={restart} />
        <Pressable onPress={onExit}><Text style={styles.link}>Back to home</Text></Pressable>
      </ScrollView>
    );
  }

  const diff = feedback && !feedback.is_correct ? diffWords(submitted, feedback.expected_answer) : undefined;

  return (
    <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: bottomInset + 28 }]} keyboardShouldPersistTaps="handled">
      <View style={styles.headerRow}>
        <Text style={styles.meta}>Sentence {index + 1} of {total}</Text>
        <Text style={styles.meta}>{correct} correct</Text>
      </View>
      <View style={styles.scoreTrack}>
        <View style={[styles.scoreFill, { width: `${((index + (feedback ? 1 : 0)) / total) * 100}%` }]} />
      </View>

      <View style={styles.exerciseCard}>
        <Text style={styles.correctionCaption}>{lesson.description.toUpperCase()}</Text>
        <Text style={styles.question}>{exercise.prompt}</Text>
        <TextInput
          style={[styles.input, styles.answerInput]}
          value={answer}
          onChangeText={setAnswer}
          placeholder="Type the correct sentence"
          multiline
          autoCorrect={false}
          editable={!feedback}
        />
        {!feedback && (
          <Pressable accessibilityLabel="Copy the sentence into the answer to edit it" onPress={() => setAnswer(exercise.prompt.replace(/^[^:]*:\s*/, ''))} style={styles.copyChip}>
            <Text style={styles.copyChipText}>✎  Start from the original sentence</Text>
          </Pressable>
        )}
        {!!error && <Text style={styles.error}>{error}</Text>}
        {feedback && (
          <View style={[styles.feedback, feedback.is_correct ? styles.feedbackGood : styles.feedbackTry]}>
            <Text style={styles.feedbackTitle}>{feedback.is_correct ? '✓  Correct!' : '✗  Not quite'}</Text>
            {diff && (
              <>
                <Text style={styles.correctionCaption}>YOU WROTE</Text>
                <Text style={styles.correctionOriginal}>
                  {diff.original.map((token, i) => <Text key={i} style={token.changed ? styles.mistakeWord : undefined}>{token.text}</Text>)}
                </Text>
                <Text style={styles.correctionCaption}>CORRECT</Text>
                <Text style={styles.correctionBetter}>
                  {diff.better.map((token, i) => <Text key={i} style={token.changed ? styles.fixedWord : undefined}>{token.text}</Text>)}
                </Text>
              </>
            )}
            {!!feedback.explanation && <Text style={styles.cardText}>{feedback.explanation}</Text>}
          </View>
        )}
        <Button
          label={feedback ? (index + 1 < total ? 'Continue' : 'See result') : checking ? 'Checking…' : 'Check'}
          onPress={feedback ? next : check}
          disabled={checking || (!feedback && !answer.trim())}
        />
      </View>
    </ScrollView>
  );
}
