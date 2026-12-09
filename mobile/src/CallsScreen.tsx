import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { PracticeLanguage } from './languages';
import { styles } from './theme';
import { Review, ReviewScreen } from './TutorScreen';
import { FinishedConversation, RecentCall } from './types';

function formatDate(iso: string): string {
  const date = new Date(iso);
  return `${date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}, ${date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}`;
}

/** The video call menu: call Mira, or reopen the review of a recent call. */
export function CallsScreen({ token, language, onCall, onExit }: {
  token: string;
  language: PracticeLanguage;
  onCall: () => void;
  onExit: () => void;
}) {
  const insets = useSafeAreaInsets();
  const [calls, setCalls] = useState<RecentCall[]>();
  const [review, setReview] = useState<Review>();
  const [opening, setOpening] = useState<number>();
  const [error, setError] = useState('');

  useEffect(() => {
    api<{ calls: RecentCall[] }>(`/tutor/conversations/?language=${language.code}`, {}, token)
      .then((result) => setCalls(result.calls))
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Unable to load your calls.'));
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

  if (review) return <ReviewScreen review={review} onExit={() => setReview(undefined)} backLabel="Calls" eyebrow="PAST CALL" />;

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to home" onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  Home</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>VIDEO CALL · {language.nativeName.toUpperCase()}</Text>
        <Text style={styles.title}>Mira</Text>
        <Pressable onPress={onCall} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
          <Text style={styles.buttonText}>📞  Call Mira</Text>
        </Pressable>

        <Text style={styles.sectionTitle}>Recent calls</Text>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {!calls && !error ? <ActivityIndicator /> : null}
        {calls?.length === 0 ? <Text style={styles.cardText}>Your finished calls and their reviews will appear here.</Text> : null}
        {calls?.map((call) => (
          <Pressable
            key={call.id}
            accessibilityLabel={`Open the review of the call on ${formatDate(call.completed_at)}`}
            onPress={() => openCall(call.id)}
            disabled={opening !== undefined}
            style={({ pressed }) => [styles.historyRow, pressed && styles.buttonMuted]}
          >
            <View style={styles.flagFrame}><Flag code={language.code} width={30} /></View>
            <View style={styles.flex}>
              <Text style={styles.cardTitle}>{formatDate(call.completed_at)}</Text>
              {call.topic ? <Text style={styles.cardText} numberOfLines={2}>{call.topic}</Text> : null}
              <Text style={styles.meta}>
                {call.replies} replies · {call.reviewed ? `${call.mistakes} mistake${call.mistakes === 1 ? '' : 's'}` : 'not reviewed'}
              </Text>
            </View>
            {opening === call.id ? <ActivityIndicator /> : <Text style={styles.scoreBadge}>{call.score ?? '–'}</Text>}
          </Pressable>
        ))}
      </ScrollView>
    </View>
  );
}
