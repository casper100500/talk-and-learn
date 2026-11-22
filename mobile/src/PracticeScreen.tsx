import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Button } from './Button';
import { Flag } from './Flag';
import { PracticeLanguage } from './languages';
import { styles } from './theme';
import { PracticeExercise, PracticeSession } from './types';

const BLANK = '____';

function same(a: string, b: string): boolean {
  const clean = (text: string) => text.toLowerCase().replace(/’/g, "'").replace(/\s+/g, ' ').trim();
  return clean(a) === clean(b);
}

/** Tap-to-answer practice built from the learner's own call mistakes. */
export function PracticeScreen({ token, language, onExit, onCall }: {
  token: string;
  language: PracticeLanguage;
  onExit: () => void;
  onCall: () => void;
}) {
  const insets = useSafeAreaInsets();
  const [session, setSession] = useState<PracticeSession>();
  const [index, setIndex] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setSession(undefined);
    setError('');
    setIndex(0);
    setCorrect(0);
    api<PracticeSession>(`/practice/session/?language=${language.code}`, {}, token)
      .then(setSession)
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Unable to load practice.'));
  }, [language.code, token]);

  useEffect(load, [load]);

  const exercises = session?.exercises ?? [];
  const exercise = exercises[index];

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to home" onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  Home</Text>
        </Pressable>
      </View>
      {error ? (
        <View style={styles.centered}><Text style={styles.error}>{error}</Text></View>
      ) : !session ? (
        <ActivityIndicator style={styles.centered} />
      ) : exercises.length === 0 ? (
        <View style={[styles.voiceReportPage, styles.flex]}>
          <View style={styles.completeCard}>
            <View style={styles.flagFrame}><Flag code={language.code} width={48} /></View>
            <Text style={styles.heroTitle}>Nothing to practise yet</Text>
            <Text style={[styles.heroText, { textAlign: 'center' }]}>
              Have a video call in {language.name}. The mistakes from its review will turn into exercises here.
            </Text>
          </View>
          <Button label="Call Mira" onPress={onCall} />
        </View>
      ) : !exercise ? (
        <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
          <View style={styles.completeCard}>
            <Text style={styles.completeIcon}>✓</Text>
            <Text style={styles.heroTitle}>Practice complete</Text>
            <Text style={styles.scoreValue}>{correct} / {exercises.length}</Text>
            <Text style={styles.heroText}>
              {session.mistakes_saved
                ? `${session.mistakes_saved} mistake${session.mistakes_saved === 1 ? '' : 's'} from your ${language.name} calls. The ones you still get wrong come back first.`
                : 'These sentences came from lessons. Your own call mistakes will appear here after your next reviewed call.'}
            </Text>
          </View>
          <Button label="Practise again" onPress={load} />
          <Pressable onPress={onExit}><Text style={styles.link}>Back to home</Text></Pressable>
        </ScrollView>
      ) : (
        <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
          <View style={styles.headerRow}>
            <Text style={styles.meta}>{index + 1} of {exercises.length}{exercise.source === 'call' ? ' · from your call' : ' · lesson'}</Text>
            <Text style={styles.meta}>{correct} correct</Text>
          </View>
          <View style={styles.scoreTrack}>
            <View style={[styles.scoreFill, { width: `${(index / exercises.length) * 100}%` }]} />
          </View>
          <ExerciseCard
            key={exercise.key}
            exercise={exercise}
            token={token}
            language={language}
            onDone={(wasCorrect) => {
              if (wasCorrect) setCorrect((value) => value + 1);
              setIndex((value) => value + 1);
            }}
          />
        </ScrollView>
      )}
    </View>
  );
}

function ExerciseCard({ exercise, token, language, onDone }: {
  exercise: PracticeExercise;
  token: string;
  language: PracticeLanguage;
  onDone: (wasCorrect: boolean) => void;
}) {
  const [choice, setChoice] = useState<string>();
  const [placed, setPlaced] = useState<number[]>([]); // indexes into exercise.tiles
  const [result, setResult] = useState<boolean>();

  const tiles = exercise.tiles ?? [];
  const answer = exercise.kind === 'order' ? placed.map((i) => tiles[i]).join(' ') : choice ?? '';
  const ready = exercise.kind === 'order' ? placed.length === tiles.length : choice !== undefined;
  const checked = result !== undefined;

  function check() {
    const isCorrect = same(answer, exercise.answer);
    setResult(isCorrect);
    api('/practice/attempts/', {
      method: 'POST',
      body: JSON.stringify({
        language: language.code,
        kind: exercise.kind,
        source: exercise.source,
        mistake_id: exercise.mistake_id,
        exercise_id: exercise.exercise_id,
        prompt: exercise.sentence ?? exercise.instruction,
        answer,
        expected: exercise.answer,
        is_correct: isCorrect,
      }),
    }, token).catch(() => undefined); // practice keeps working if recording fails
  }

  function reportWrong() {
    if (!exercise.mistake_id) return;
    Alert.alert(
      'Remove this correction?',
      `"${exercise.better}" will not be practised again. Use this when the review's correction is wrong.`,
      [
        { text: 'Keep', style: 'cancel' },
        {
          text: 'Remove',
          style: 'destructive',
          onPress: () => {
            api(`/practice/mistakes/${exercise.mistake_id}/`, { method: 'DELETE' }, token).catch(() => undefined);
            onDone(false);
          },
        },
      ],
    );
  }

  return (
    <View style={styles.exerciseCard}>
      <Text style={styles.correctionCaption}>{exercise.instruction.toUpperCase()}</Text>

      {exercise.kind === 'gap' && exercise.sentence ? (
        <Text style={styles.question}>
          {exercise.sentence.split(BLANK).map((part, i, parts) => (
            <Text key={i}>
              {part}
              {i < parts.length - 1 && (
                <Text style={[styles.gapBlank, checked && (result ? styles.gapRight : styles.gapWrong)]}>
                  {choice ? ` ${choice} ` : '      '}
                </Text>
              )}
            </Text>
          ))}
        </Text>
      ) : null}

      {exercise.kind === 'order' && (
        <View style={[styles.tileAnswer, checked && (result ? styles.tileAnswerRight : styles.tileAnswerWrong)]}>
          {placed.length === 0 && <Text style={styles.cardText}>Tap the words in the right order</Text>}
          {placed.map((tileIndex, position) => (
            <Pressable
              key={`${tileIndex}-${position}`}
              disabled={checked}
              onPress={() => setPlaced((current) => current.filter((_, i) => i !== position))}
              style={styles.tile}
            >
              <Text style={styles.tileText}>{tiles[tileIndex]}</Text>
            </Pressable>
          ))}
        </View>
      )}

      {exercise.kind === 'order' ? (
        <View style={styles.tileBank}>
          {tiles.map((tile, tileIndex) => {
            const used = placed.includes(tileIndex);
            return (
              <Pressable
                key={tileIndex}
                accessibilityLabel={tile}
                disabled={used || checked}
                onPress={() => setPlaced((current) => [...current, tileIndex])}
                style={[styles.tile, used && styles.tileUsed]}
              >
                <Text style={[styles.tileText, used && styles.tileTextUsed]}>{tile}</Text>
              </Pressable>
            );
          })}
        </View>
      ) : (
        <View style={exercise.kind === 'gap' ? styles.tileBank : styles.optionList}>
          {(exercise.options ?? []).map((option) => {
            const selected = choice === option;
            const isAnswer = same(option, exercise.answer);
            return (
              <Pressable
                key={option}
                accessibilityLabel={option}
                accessibilityState={{ selected }}
                disabled={checked}
                onPress={() => setChoice(option)}
                style={[
                  exercise.kind === 'gap' ? styles.tile : styles.optionCard,
                  selected && styles.optionSelected,
                  checked && isAnswer && styles.optionRight,
                  checked && selected && !isAnswer && styles.optionWrong,
                ]}
              >
                <Text style={exercise.kind === 'gap' ? styles.tileText : styles.optionText}>
                  {checked && isAnswer ? '✓ ' : checked && selected ? '✗ ' : ''}{option}
                </Text>
              </Pressable>
            );
          })}
        </View>
      )}

      {checked && (
        <View style={[styles.feedback, result ? styles.feedbackGood : styles.feedbackTry]}>
          <Text style={styles.feedbackTitle}>{result ? '✓  Correct!' : '✗  Not quite'}</Text>
          {!result && <Text style={styles.cardText}>Correct: {exercise.better}</Text>}
          {exercise.source === 'call' && <Text style={styles.cardText}>In the call you said: “{exercise.original}”</Text>}
          {!!exercise.explanation && <Text style={styles.cardText}>{exercise.explanation}</Text>}
        </View>
      )}

      {checked ? (
        <Button label="Continue" onPress={() => onDone(Boolean(result))} />
      ) : (
        <Button label="Check" onPress={check} disabled={!ready} />
      )}
      {exercise.mistake_id && (
        <Pressable accessibilityLabel="Report this correction as wrong" onPress={reportWrong}>
          <Text style={styles.reportLink}>This correction is wrong</Text>
        </Pressable>
      )}
    </View>
  );
}
