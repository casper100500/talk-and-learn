import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { LanguageCode, LANGUAGES, PracticeLanguage } from './languages';
import { styles } from './theme';
import { Review, ReviewScreen } from './TutorScreen';
import { FinishedConversation, MiraMemory, Progress } from './types';

function flagCode(code: string): LanguageCode {
  return LANGUAGES.find((language) => language.code === code)?.code ?? 'en';
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  return `${date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}, ${date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}`;
}

function StatTile({ value, label }: { value: string | number; label: string }) {
  return (
    <View style={styles.scoreStat}>
      <Text style={styles.scoreStatValue}>{value}</Text>
      <Text style={styles.meta}>{label}</Text>
    </View>
  );
}

function Meter({ label, value, detail }: { label: string; value: number | null; detail: string }) {
  return (
    <View style={styles.scoreBarCard}>
      <View style={styles.headerRow}>
        <Text style={styles.cardTitle}>{label}</Text>
        <Text style={styles.scoreBarValue}>{value === null ? '–' : `${value}`}</Text>
      </View>
      <View style={styles.scoreTrack}>
        <View style={[styles.scoreFill, { width: `${value ?? 0}%` }]} />
      </View>
      <Text style={styles.cardText}>{detail}</Text>
    </View>
  );
}

/** The notes and weak points the backend gives Mira before each reply, with a way to clear the notes. */
function MemoryCard({ token, language }: { token: string; language: PracticeLanguage }) {
  const [memory, setMemory] = useState<MiraMemory>();

  useEffect(() => {
    api<MiraMemory>(`/tutor/memory/?language=${language.code}`, {}, token).then(setMemory).catch(() => undefined);
  }, [language.code, token]);

  function forget() {
    Alert.alert('Forget the call notes?', 'Mira will no longer remember what you talked about. Your calls, scores and saved mistakes stay.', [
      { text: 'Keep', style: 'cancel' },
      {
        text: 'Forget',
        style: 'destructive',
        onPress: () => {
          api('/tutor/memory/', { method: 'DELETE' }, token)
            .then(() => setMemory((current) => (current ? { ...current, notes: [] } : current)))
            .catch(() => undefined);
        },
      },
    ]);
  }

  if (!memory) return null;
  return (
    <View style={styles.scoreBarCard}>
      <View style={styles.headerRow}>
        <Text style={styles.cardTitle}>What Mira remembers</Text>
        {memory.notes.length > 0 && (
          <Pressable accessibilityLabel="Forget the call notes" onPress={forget}>
            <Text style={styles.reportLink}>Forget</Text>
          </Pressable>
        )}
      </View>
      {memory.notes.length === 0 && memory.weak_points.length === 0 && (
        <Text style={styles.cardText}>Nothing yet. After your next call Mira will remember its topics.</Text>
      )}
      {memory.notes.map((note) => (
        <View key={note.conversation_id} style={styles.memoryRow}>
          {LANGUAGES.some((item) => item.code === note.language) && (
            <View style={styles.flagFrame}><Flag code={flagCode(note.language)} width={22} /></View>
          )}
          <Text style={[styles.cardText, styles.flex]}>{note.memory}</Text>
        </View>
      ))}
      {memory.weak_points.length > 0 && (
        <>
          <Text style={styles.correctionCaption}>SHE WILL HELP YOU PRACTISE ({language.name.toUpperCase()})</Text>
          {memory.weak_points.map((point) => (
            <Text key={point.id} style={styles.cardText}>• {point.better}</Text>
          ))}
        </>
      )}
    </View>
  );
}

/** Results dashboard: finished calls with their scores, sentence accuracy, and a per-language summary. */
export function ProgressScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const [progress, setProgress] = useState<Progress>();
  const [review, setReview] = useState<Review>();
  const [opening, setOpening] = useState<number>();
  const [error, setError] = useState('');

  useEffect(() => {
    api<Progress>(`/progress/?language=${language.code}`, {}, token)
      .then(setProgress)
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Unable to load your progress.'));
  }, [token, language.code]);

  async function openCall(id: number) {
    setOpening(id);
    try {
      const result = await api<FinishedConversation>(`/tutor/conversations/${id}/`, {}, token);
      setReview({ feedback: result.feedback, score: result.score?.overall === undefined ? null : result.score, messages: result.turns });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to open this call.');
    } finally {
      setOpening(undefined);
    }
  }

  if (review) return <ReviewScreen review={review} onExit={() => setReview(undefined)} backLabel="Progress" eyebrow="PAST CALL" language={language} />;

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to home" onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  Home</Text>
        </Pressable>
      </View>
      {error ? <View style={styles.centered}><Text style={styles.error}>{error}</Text></View> : null}
      {!progress && !error ? <ActivityIndicator style={styles.centered} /> : null}
      {progress && (
        <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
          <Text style={styles.eyebrow}>YOUR PROGRESS</Text>
          <Text style={styles.title}>Results</Text>
          <View style={styles.scoreStats}>
            <StatTile value={progress.calls.completed} label="Calls" />
            <StatTile value={progress.sentences.answered} label="Answers" />
            <StatTile value={progress.streak_days} label="Day streak" />
          </View>

          <MemoryCard token={token} language={language} />

          <Text style={styles.sectionTitle}>Video calls</Text>
          <Meter
            label="Average score"
            value={progress.calls.average_score}
            detail={progress.calls.completed
              ? `Across ${progress.calls.completed} finished call${progress.calls.completed === 1 ? '' : 's'} · best ${progress.calls.best_score ?? '–'}`
              : 'Finish a call to get your first score.'}
          />
          {progress.calls.recent.map((call) => (
            <Pressable
              key={call.id}
              accessibilityLabel={`Open the review of the call on ${formatDate(call.completed_at)}`}
              onPress={() => openCall(call.id)}
              disabled={opening !== undefined}
              style={({ pressed }) => [styles.historyRow, pressed && styles.buttonMuted]}
            >
              <View style={styles.flagFrame}><Flag code={flagCode(call.language)} width={30} /></View>
              <View style={styles.flex}>
                <Text style={styles.cardTitle}>{call.score?.label ?? 'Reviewed'}</Text>
                <Text style={styles.cardText}>{formatDate(call.completed_at)}{call.score ? ` · ${call.score.replies} replies · ${call.score.corrections} mistakes` : ''}</Text>
              </View>
              {opening === call.id ? <ActivityIndicator /> : <Text style={styles.scoreBadge}>{call.score?.overall ?? '–'}</Text>}
            </Pressable>
          ))}

          <Text style={styles.sectionTitle}>Practice</Text>
          <Meter
            label="Accuracy"
            value={progress.sentences.accuracy}
            detail={progress.sentences.answered
              ? `${progress.sentences.correct} of ${progress.sentences.answered} answers correct`
              : 'Practise your mistakes to see your accuracy.'}
          />
          <View style={styles.scoreStats}>
            <StatTile value={progress.mistakes.saved} label="Mistakes saved" />
            <StatTile value={progress.mistakes.mastered} label="Mastered" />
          </View>
          {progress.sentences.recent.map((attempt) => (
            <View key={attempt.id} style={styles.historyRow}>
              <Text style={[styles.resultMark, attempt.is_correct ? styles.resultMarkGood : styles.resultMarkBad]}>{attempt.is_correct ? '✓' : '✗'}</Text>
              <View style={styles.flex}>
                <Text style={styles.meta}>{attempt.is_correct ? 'Correct' : 'Wrong'} · {formatDate(attempt.created_at)}</Text>
                {attempt.prompt.includes('____') && <Text style={styles.cardText}>{attempt.prompt}</Text>}
                <Text style={styles.correctionOriginal}>{attempt.answer}</Text>
                {!attempt.is_correct && <Text style={styles.cardText}>Correct: {attempt.expected_answer}</Text>}
              </View>
              <View style={styles.flagFrame}><Flag code={flagCode(attempt.language)} width={24} /></View>
            </View>
          ))}

          <Text style={styles.sectionTitle}>By language</Text>
          {progress.languages.map((language) => (
            <View key={language.code} style={styles.historyRow}>
              <View style={styles.flagFrame}><Flag code={flagCode(language.code)} width={36} /></View>
              <View style={styles.flex}>
                <Text style={styles.cardTitle}>{language.name}</Text>
                <Text style={styles.cardText}>
                  {language.calls} call{language.calls === 1 ? '' : 's'}{language.average_score !== null ? ` · average ${language.average_score}` : ''}
                </Text>
                <Text style={styles.cardText}>
                  {language.sentences} answer{language.sentences === 1 ? '' : 's'}{language.accuracy !== null ? ` · ${language.accuracy}% correct` : ''}
                </Text>
                <Text style={styles.cardText}>
                  {language.mistakes} mistake{language.mistakes === 1 ? '' : 's'} saved · {language.mastered} mastered
                </Text>
              </View>
            </View>
          ))}
        </ScrollView>
      )}
    </View>
  );
}
