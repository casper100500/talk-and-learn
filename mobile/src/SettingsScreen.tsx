import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { setTextSize, Text, TEXT_SIZES, TextInput, useTextSize } from './AppText';
import { getVoiceSpeed, setVoiceSpeed, VOICE_SPEEDS, VoiceSpeed } from './voiceSpeed';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { strings } from './i18n';
import { LANGUAGES, PracticeLanguage } from './languages';
import { colors, styles } from './theme';
import { AiUsage, ChatModels, Level, User } from './types';
import * as SecureStore from 'expo-secure-store';
import { modelLabel } from './ModelPicker';
import { DETAILS_KEY, MODEL_KEY } from './TutorScreen';

const LEVELS: Level[] = ['beginner', 'intermediate', 'advanced'];
const NATIVE = ['uk', 'ru', 'en', 'fr'];

/** Level per practice language (how Mira speaks, how hard quizzes are), own language, AI usage. */
export function SettingsScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const [user, setUser] = useState<User>();
  const [usage, setUsage] = useState<AiUsage>();
  const [error, setError] = useState('');
  const [name, setName] = useState('');
  const [models, setModels] = useState<ChatModels>();
  const [model, setModel] = useState('');
  const [details, setDetails] = useState(false);
  const textSize = useTextSize();
  const [speed, setSpeed] = useState<VoiceSpeed>(getVoiceSpeed());

  useEffect(() => {
    api<User>('/auth/me/', {}, token).then((me) => { setUser(me); setName(me.needs_name ? '' : me.first_name); }).catch((reason) => setError(String(reason?.message ?? reason)));
    api<AiUsage>('/tutor/usage/', {}, token).then(setUsage).catch(() => undefined);
    Promise.all([api<ChatModels>('/tutor/models/', {}, token), SecureStore.getItemAsync(MODEL_KEY).catch(() => null)])
      .then(([available, saved]) => {
        setModels(available);
        setModel(available.models.some((m) => m.name === saved) ? saved! : available.default);
      })
      .catch(() => undefined);
    SecureStore.getItemAsync(DETAILS_KEY).then((value) => setDetails(value === 'on')).catch(() => undefined);
  }, [token]);

  function save(change: Partial<Pick<User, 'levels' | 'native_language' | 'first_name'>>) {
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

        {models && models.models.length > 1 && (
          <View style={s.block}>
            <Text style={s.label}>{t.aiModel}</Text>
            {models.models.map((m) => (
              <Pressable
                key={m.name}
                accessibilityRole="radio"
                accessibilityState={{ selected: model === m.name }}
                onPress={() => { setModel(m.name); SecureStore.setItemAsync(MODEL_KEY, m.name).catch(() => undefined); }}
                style={[s.choice, model === m.name && s.choiceOn]}
              >
                <View style={[s.radio, model === m.name && s.radioOn]} />
                <Text style={[s.choiceText, styles.flex, model === m.name && s.choiceTextOn]} numberOfLines={1}>{modelLabel(m.name)}</Text>
              </Pressable>
            ))}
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
  usage: { color: colors.purple, fontSize: 28, fontWeight: '900' },
});
