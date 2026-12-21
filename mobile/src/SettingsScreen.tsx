import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { setTextSize, Text, TEXT_SIZES, TextInput, useTextSize } from './AppText';
import { getVoicePause, setVoicePause, VOICE_PAUSES, VoicePause } from './voicePause';
import { getVoiceSpeed, setVoiceSpeed, VOICE_SPEEDS, VoiceSpeed } from './voiceSpeed';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { strings } from './i18n';
import { LANGUAGES, PracticeLanguage } from './languages';
import { SpendingCard } from './SpendingCard';
import { colors, styles } from './theme';
import { AiProvider, AiStatus, Level, User } from './types';
import * as SecureStore from 'expo-secure-store';
import { modelLabel } from './ModelPicker';
import { DETAILS_KEY } from './TutorScreen';

const LEVELS: Level[] = ['beginner', 'intermediate', 'advanced'];
const NATIVE = ['uk', 'ru', 'en', 'fr'];

/** Level per practice language (how Mira speaks, how hard quizzes are), own language, Mira's AI. */
export function SettingsScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const [user, setUser] = useState<User>();
  const [ai, setAi] = useState<AiStatus>();
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState('');
  const [name, setName] = useState('');
  const [details, setDetails] = useState(false);
  const textSize = useTextSize();
  const [speed, setSpeed] = useState<VoiceSpeed>(getVoiceSpeed());
  const [pause, setPause] = useState<VoicePause>(getVoicePause());

  useEffect(() => {
    api<User>('/auth/me/', {}, token).then((me) => { setUser(me); setName(me.needs_name ? '' : me.first_name); }).catch((reason) => setError(String(reason?.message ?? reason)));
    api<AiStatus>('/tutor/ai/', {}, token).then(setAi).catch(() => undefined);
    SecureStore.getItemAsync(DETAILS_KEY).then((value) => setDetails(value === 'on')).catch(() => undefined);
  }, [token]);

  function save(change: Partial<Pick<User, 'levels' | 'native_language' | 'first_name' | 'correct_during_call'>>) {
    if (!user) return;
    setUser({ ...user, ...change, levels: { ...user.levels, ...(change.levels ?? {}) } });
    api<User>('/auth/me/', { method: 'PATCH', body: JSON.stringify(change) }, token)
      .then(setUser)
      .catch((reason) => setError(String(reason?.message ?? reason)));
  }

  /** Choose who writes Mira's answers, then show that provider's model and numbers. */
  function chooseAi(provider: AiProvider) {
    if (!ai || provider === ai.provider) return;
    setAi({ ...ai, provider });
    setError('');
    api('/auth/me/', { method: 'PATCH', body: JSON.stringify({ ai_provider: provider }) }, token)
      .catch((reason) => setError(String(reason?.message ?? reason)))
      .then(() => api<AiStatus>('/tutor/ai/', {}, token))
      .then(setAi)
      .catch(() => undefined);
  }

  /** Ask the backend to test the AI now; with free models it also looks for one that answers. */
  function checkAi() {
    setChecking(true);
    api<AiStatus>('/tutor/ai/check/', { method: 'POST' }, token)
      .then(setAi)
      .catch((reason) => setError(String(reason?.message ?? reason)))
      .finally(() => setChecking(false));
  }

  const clock = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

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
        <View style={s.block}>
          <Text style={s.label}>{t.voiceSpeed}</Text>
          {VOICE_SPEEDS.map((value) => (
            <Pressable
              key={value}
              accessibilityRole="radio"
              accessibilityState={{ selected: speed === value }}
              onPress={() => { setSpeed(value); setVoiceSpeed(value); }}
              style={[s.choice, speed === value && s.choiceOn]}
            >
              <View style={[s.radio, speed === value && s.radioOn]} />
              <Text style={[s.choiceText, styles.flex, speed === value && s.choiceTextOn]}>{t.voiceSpeeds[value]}</Text>
            </Pressable>
          ))}
        </View>

        <View style={s.block}>
          <Text style={s.label}>{t.voicePause}</Text>
          <Text style={s.hint}>{t.voicePauseHint}</Text>
          {VOICE_PAUSES.map((value) => (
            <Pressable
              key={value}
              accessibilityRole="radio"
              accessibilityState={{ selected: pause === value }}
              onPress={() => { setPause(value); setVoicePause(value); }}
              style={[s.choice, pause === value && s.choiceOn]}
            >
              <View style={[s.radio, pause === value && s.radioOn]} />
              <Text style={[s.choiceText, styles.flex, pause === value && s.choiceTextOn]}>{t.voicePauses[value]}</Text>
            </Pressable>
          ))}
        </View>

        <View style={s.block}>
          <Text style={s.label}>{t.textSize}</Text>
          {TEXT_SIZES.map((size) => (
            <Pressable
              key={size}
              accessibilityRole="radio"
              accessibilityState={{ selected: textSize === size }}
              onPress={() => setTextSize(size)}
              style={[s.choice, textSize === size && s.choiceOn]}
            >
              <View style={[s.radio, textSize === size && s.radioOn]} />
              <Text style={[s.choiceText, styles.flex, textSize === size && s.choiceTextOn]}>{t.textSizes[size]}</Text>
            </Pressable>
          ))}
        </View>

        {user && (
          <View style={s.block}>
            <Text style={s.label}>{t.nickname}</Text>
            <TextInput
              value={name}
              onChangeText={setName}
              onEndEditing={() => { if (name.trim() && name.trim() !== user.first_name) save({ first_name: name.trim() }); }}
              maxLength={40}
              autoCapitalize="words"
              returnKeyType="done"
              placeholder={t.nickname}
              style={s.input}
            />
          </View>
        )}
        {user && LANGUAGES.map((item) => {
          const current = user.levels[item.code] ?? 'intermediate';
          return (
            <View key={item.code} style={s.block}>
              <View style={s.labelRow}>
                <Flag code={item.code} width={22} />
                <Text style={[s.label, styles.flex]}>{t.levelFor(item.nativeName)}</Text>
              </View>
              {LEVELS.map((level) => (
                <Pressable
                  key={level}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: level === current }}
                  onPress={() => save({ levels: { [item.code]: level } })}
                  style={[s.choice, level === current && s.choiceOn]}
                >
                  <View style={[s.radio, level === current && s.radioOn]} />
                  <View style={styles.flex}>
                    <Text style={[s.choiceText, level === current && s.choiceTextOn]}>{t.levels[level]}</Text>
                    <Text style={s.hint}>{t.levelHints[level]}</Text>
                  </View>
                </Pressable>
              ))}
            </View>
          );
        })}

        {user && (
          <View style={s.block}>
            <Text style={s.label}>{t.nativeLanguage}</Text>
            {NATIVE.map((code) => (
              <Pressable
                key={code}
                accessibilityRole="radio"
                accessibilityState={{ selected: user.native_language === code }}
                onPress={() => save({ native_language: code })}
                style={[s.choice, user.native_language === code && s.choiceOn]}
              >
                <View style={[s.radio, user.native_language === code && s.radioOn]} />
                <Text style={[s.choiceText, user.native_language === code && s.choiceTextOn]}>{t.nativeNames[code]}</Text>
              </Pressable>
            ))}
          </View>
        )}

        {user && (
          <View style={s.block}>
            <Pressable
              accessibilityRole="switch"
              accessibilityState={{ checked: user.correct_during_call }}
              onPress={() => save({ correct_during_call: !user.correct_during_call })}
              style={[s.choice, user.correct_during_call && s.choiceOn]}
            >
              <View style={[s.radio, { borderRadius: 4 }, user.correct_during_call && s.radioOn]} />
              <View style={styles.flex}>
                <Text style={[s.choiceText, user.correct_during_call && s.choiceTextOn]}>{t.corrections}</Text>
                <Text style={s.hint}>{t.correctionsHint}</Text>
              </View>
            </Pressable>
          </View>
        )}

        <View style={s.block}>
          <Pressable
            accessibilityRole="switch"
            accessibilityState={{ checked: details }}
            onPress={() => { const next = !details; setDetails(next); SecureStore.setItemAsync(DETAILS_KEY, next ? 'on' : 'off').catch(() => undefined); }}
            style={[s.choice, details && s.choiceOn]}
          >
            <View style={[s.radio, { borderRadius: 4 }, details && s.radioOn]} />
            <View style={styles.flex}>
              <Text style={[s.choiceText, details && s.choiceTextOn]}>{t.callDetails}</Text>
              <Text style={s.hint}>{t.callDetailsHint}</Text>
            </View>
          </Pressable>
        </View>

        {ai && (
          <View style={s.block}>
            <Text style={s.label}>{t.aiTitle}</Text>
            {ai.options.map(({ provider, ready }) => {
              const selected = provider === ai.provider;
              return (
                <Pressable
                  key={provider}
                  accessibilityRole="radio"
                  accessibilityState={{ selected, disabled: !ready }}
                  disabled={!ready || selected}
                  onPress={() => chooseAi(provider)}
                  style={[s.choice, selected && s.choiceOn, !ready && !selected && s.checkMuted]}
                >
                  <View style={[s.radio, selected && s.radioOn]} />
                  <View style={styles.flex}>
                    <Text style={[s.choiceText, selected && s.choiceTextOn]}>{t.aiChoices[provider]}</Text>
                    <Text style={s.hint}>{ready ? t.aiChoiceHints[provider] : t.aiOffline}</Text>
                  </View>
                </Pressable>
              );
            })}
            <View style={s.card}>
              <View style={s.row}>
                <Text style={s.rowName}>{t.aiProvider}</Text>
                <Text style={s.rowValue}>{t.aiProviders[ai.provider]}{ai.automatic ? `, ${t.aiFreeModels}` : ''}</Text>
              </View>
              <View style={s.row}>
                <Text style={s.rowName}>{t.aiModelNow}</Text>
                <Text style={s.rowValue} numberOfLines={2}>{ai.model ? modelLabel(ai.model) : t.aiNoModelYet}</Text>
              </View>
              {ai.last_answer_ms !== null ? (
                <View style={s.row}>
                  <Text style={s.rowName}>{t.aiLastAnswer}</Text>
                  <Text style={s.rowValue}>{t.aiSeconds(ai.last_answer_ms)}</Text>
                </View>
              ) : null}
              {ai.free_models !== null && ai.free_models_checked_at ? (
                <View style={s.row}>
                  <Text style={s.rowName}>{t.aiFreeList}</Text>
                  <Text style={s.rowValue}>{t.aiFreeListAt(ai.free_models, clock(ai.free_models_checked_at))}</Text>
                </View>
              ) : null}
              {ai.requests_today !== null ? (
                <View style={s.row}>
                  <Text style={s.rowName}>{t.aiRequests}</Text>
                  <Text style={s.rowValue}>{t.aiRequestsOf(ai.requests_today, ai.daily_limit)}</Text>
                </View>
              ) : null}
            </View>
            {ai.spending ? <SpendingCard spending={ai.spending} t={t} /> : null}
            {ai.refused_today > 0 ? <Text style={[s.hint, { color: '#C2410C' }]}>{t.busy(ai.refused_today)}</Text> : null}
            {ai.check && ai.spending?.state !== 'reached' ? (
              <Text style={[s.result, !ai.check.ok && s.resultBad]}>
                {ai.check.ok ? t.aiCheckOk(modelLabel(ai.check.model), ai.check.latency_ms) : t.aiCheckFailed}
              </Text>
            ) : null}
            <Pressable
              accessibilityRole="button"
              disabled={checking}
              onPress={checkAi}
              style={({ pressed }) => [s.check, (pressed || checking) && s.checkMuted]}
            >
              {checking ? <ActivityIndicator color={colors.purple} /> : null}
              <Text style={s.checkText}>{checking ? t.aiChecking : ai.provider === 'openrouter' ? t.aiCheck : t.aiCheckLocal}</Text>
            </Pressable>
            <Text style={s.hint}>{t.aiNote}</Text>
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
  input: { backgroundColor: '#FFF', borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: 12, minHeight: 46, fontSize: 16, color: colors.ink },
  choice: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48, paddingHorizontal: 12, paddingVertical: 8, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF' },
  choiceOn: { borderColor: colors.purple, backgroundColor: colors.purpleSoft },
  choiceText: { color: colors.ink, fontSize: 15, fontWeight: '700' },
  choiceTextOn: { color: colors.purple },
  radio: { width: 18, height: 18, borderRadius: 9, borderWidth: 2, borderColor: colors.border },
  radioOn: { borderColor: colors.purple, backgroundColor: colors.purple },
  segments: { flexDirection: 'row', gap: 6 },
  segment: { flex: 1, minHeight: 44, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF', alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  segmentOn: { backgroundColor: colors.purple, borderColor: colors.purple },
  segmentText: { color: colors.ink, fontSize: 13, fontWeight: '700', textAlign: 'center' },
  segmentTextOn: { color: '#FFF' },
  hint: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { minHeight: 40, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF', alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12 },
  card: { backgroundColor: '#FFF', borderWidth: 1, borderColor: colors.border, borderRadius: 10, paddingHorizontal: 12 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 44, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.border },
  rowName: { color: colors.muted, fontSize: 14, flexShrink: 0 },
  rowValue: { color: colors.ink, fontSize: 15, fontWeight: '700', flex: 1, textAlign: 'right' },
  result: { color: colors.green, backgroundColor: '#E8F5EF', fontSize: 14, fontWeight: '700', padding: 10, borderRadius: 10 },
  resultBad: { color: '#A33232', backgroundColor: '#FCECEC' },
  check: { flexDirection: 'row', gap: 10, minHeight: 48, borderRadius: 10, borderWidth: 1, borderColor: colors.purple, backgroundColor: colors.purpleSoft, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12 },
  checkMuted: { opacity: 0.6 },
  checkText: { color: colors.purple, fontSize: 15, fontWeight: '800' },
});
