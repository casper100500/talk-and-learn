import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { Text } from './AppText';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { formatDate, strings } from './i18n';
import { PracticeLanguage } from './languages';
import { colors, styles } from './theme';
import { resultColor } from './CallReview';
import { Review, ReviewScreen } from './TutorScreen';
import { FinishedConversation, RecentCall } from './types';

/** The video call menu: call Mira, or reopen the review of a recent call. */
export function CallsScreen({ token, language, onCall, onExit }: {
  token: string;
  language: PracticeLanguage;
  onCall: () => void;
  onExit: () => void;
}) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const [calls, setCalls] = useState<RecentCall[]>();
  const [review, setReview] = useState<Review>();
  const [opening, setOpening] = useState<number>();
  const [error, setError] = useState('');

  useEffect(() => {
    api<{ calls: RecentCall[] }>(`/tutor/conversations/?language=${language.code}`, {}, token)
      .then((result) => setCalls(result.calls))
      .catch((reason) => setError(reason instanceof Error ? reason.message : t.reviewFailed));
  }, [token, language.code]);

  async function openCall(id: number) {
    setOpening(id);
    try {
      const result = await api<FinishedConversation>(`/tutor/conversations/${id}/`, {}, token);
      setReview({ feedback: result.feedback, score: result.score?.overall === undefined ? null : result.score, messages: result.turns });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : t.reviewFailed);
    } finally {
      setOpening(undefined);
    }
  }

  if (review) return <ReviewScreen review={review} onExit={() => setReview(undefined)} backLabel={t.calls} eyebrow={t.pastCall} language={language} token={token} />;

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to home" onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  {t.home}</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>{t.callTitle.toUpperCase()}</Text>
        <Text style={styles.title}>Mira</Text>
        <Pressable onPress={onCall} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
          <Text style={styles.buttonText}>📞  {t.callMira}</Text>
        </Pressable>

        <Text style={styles.sectionTitle}>{t.recentCalls}</Text>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {!calls && !error ? <ActivityIndicator /> : null}
        {calls?.length === 0 ? <Text style={styles.cardText}>{t.noCalls}</Text> : null}
        {calls?.map((call) => (
          <Pressable
            key={call.id}
            accessibilityLabel={`${call.title}, ${formatDate(call.completed_at, t)}`}
            onPress={() => openCall(call.id)}
            disabled={opening !== undefined}
            style={({ pressed }) => [s.row, pressed && styles.buttonMuted]}
          >
            <View style={styles.flex}>
              <Text style={s.title} numberOfLines={1}>{call.title || '…'}</Text>
              <Text style={s.meta} numberOfLines={1}>
                {formatDate(call.completed_at, t)} · {t.callMeta(call.replies, call.mistakes, call.reviewed)}
              </Text>
            </View>
            {opening === call.id ? <ActivityIndicator /> : <Text style={[s.score, { color: resultColor(call.result) }]}>{t.results[call.result] ?? '–'}</Text>}
          </Pressable>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.border },
  title: { color: colors.ink, fontSize: 15, fontWeight: '700' },
  meta: { color: colors.muted, fontSize: 12, marginTop: 2 },
  score: { fontSize: 15, fontWeight: '800', minWidth: 28, textAlign: 'right' },
});
