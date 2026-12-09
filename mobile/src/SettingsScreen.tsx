import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { strings } from './i18n';
import { LANGUAGES, PracticeLanguage } from './languages';
import { colors, styles } from './theme';
import { AiUsage, Level, User } from './types';

const LEVELS: Level[] = ['beginner', 'intermediate', 'advanced'];
const NATIVE = ['uk', 'en', 'ru', 'pl', 'de', 'es'];

/** Level per practice language (how Mira speaks, how hard quizzes are), own language, AI usage. */
export function SettingsScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const [user, setUser] = useState<User>();
  const [usage, setUsage] = useState<AiUsage>();
  const [error, setError] = useState('');

  useEffect(() => {
    api<User>('/auth/me/', {}, token).then(setUser).catch((reason) => setError(String(reason?.message ?? reason)));
    api<AiUsage>('/tutor/usage/', {}, token).then(setUsage).catch(() => undefined);
  }, [token]);

  function save(change: Partial<Pick<User, 'levels' | 'native_language'>>) {
    if (!user) return;
    setUser({ ...user, ...change, levels: { ...user.levels, ...(change.levels ?? {}) } });
    api<User>('/auth/me/', { method: 'PATCH', body: JSON.stringify(change) }, token)
      .then(setUser)
      .catch((reason) => setError(String(reason?.message ?? reason)));
  }

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel={`${t.back}: ${t.home}`} onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  {t.home}</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.title}>{t.settings}</Text>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {!user && !error ? <ActivityIndicator /> : null}
        {user && LANGUAGES.map((item) => {
          const current = user.levels[item.code] ?? 'intermediate';
          return (
            <View key={item.code} style={s.block}>
              <View style={s.labelRow}>
                <Flag code={item.code} width={22} />
                <Text style={s.label}>{t.levelFor(item.nativeName)}</Text>
              </View>
              <View style={s.segments}>
                {LEVELS.map((level) => (
                  <Pressable
                    key={level}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: level === current }}
                    onPress={() => save({ levels: { [item.code]: level } })}
                    style={[s.segment, level === current && s.segmentOn]}
                  >
                    <Text style={[s.segmentText, level === current && s.segmentTextOn]}>{t.levels[level]}</Text>
                  </Pressable>
                ))}
              </View>
              <Text style={s.hint}>{t.levelHints[current]}</Text>
            </View>
          );
        })}

        {user && (
          <View style={s.block}>
            <Text style={s.label}>{t.nativeLanguage}</Text>
            <View style={s.wrap}>
              {NATIVE.map((code) => (
                <Pressable
                  key={code}
                  onPress={() => save({ native_language: code })}
                  style={[s.chip, user.native_language === code && s.segmentOn]}
                >
                  <Text style={[s.segmentText, user.native_language === code && s.segmentTextOn]}>{t.nativeNames[code]}</Text>
                </Pressable>
              ))}
            </View>
          </View>
        )}

        {usage && (
          <View style={s.block}>
            <Text style={s.label}>{t.usageTitle}</Text>
            {usage.requests !== null ? (
              <Text style={s.usage}>{usage.requests}{usage.daily_limit ? <Text style={s.hint}> / ~{usage.daily_limit}</Text> : null}</Text>
            ) : null}
            {usage.rate_limited > 0 ? <Text style={[s.hint, { color: '#C2410C' }]}>{t.busy(usage.rate_limited)}</Text> : null}
            <Text style={s.hint}>{t.usageNote(usage.daily_limit)}</Text>
          </View>
        )}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  block: { gap: 8, paddingVertical: 12, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  labelRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  label: { color: colors.ink, fontSize: 15, fontWeight: '800' },
  segments: { flexDirection: 'row', gap: 6 },
  segment: { flex: 1, minHeight: 44, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF', alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  segmentOn: { backgroundColor: colors.purple, borderColor: colors.purple },
  segmentText: { color: colors.ink, fontSize: 13, fontWeight: '700', textAlign: 'center' },
  segmentTextOn: { color: '#FFF' },
  hint: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { minHeight: 40, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF', alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12 },
  usage: { color: colors.purple, fontSize: 28, fontWeight: '900' },
});
