import { strings } from './i18n';
import { StatusBar } from 'expo-status-bar';
import { ReactNode, useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { ChartIcon, FlameIcon, PencilIcon, VideoIcon } from './Icons';
import { PracticeLanguage } from './languages';
import { styles } from './theme';
import { AiUsage, Progress, User } from './types';

type Activity = 'calls' | 'practice' | 'progress';

/** Activity menu: pick a video call, sentence correction, or the results dashboard. */
export function HomeScreen({ token, language, onOpen, onChangeLanguage, onSettings }: {
  token: string;
  language: PracticeLanguage;
  onOpen: (activity: Activity) => void;
  onChangeLanguage: () => void;
  onSettings: () => void;
}) {
  const insets = useSafeAreaInsets();
  const [progress, setProgress] = useState<Progress>();
  const [usage, setUsage] = useState<AiUsage>();
  const [nickname, setNickname] = useState('');

  useEffect(() => {
    api<Progress>(`/progress/?language=${language.code}`, {}, token).then(setProgress).catch(() => undefined);
    api<AiUsage>('/tutor/usage/', {}, token).then(setUsage).catch(() => undefined);
    api<User>('/auth/me/', {}, token).then((me) => setNickname(me.needs_name ? '' : me.first_name)).catch(() => undefined);
  }, [token, language.code]);

  const stats = progress?.languages.find((item) => item.code === language.code);
  const t = strings(language.code);
  const callLine = stats?.calls ? t.callLine(stats.calls, stats.average_score) : t.callLineEmpty;
  const practiceLine = stats?.mistakes ? t.practiceLine(stats.mistakes, stats.mastered) : t.practiceLineEmpty;
  const progressLine = progress ? t.progressLine(progress.calls.completed, progress.sentences.answered) : t.progressLineEmpty;

  return (
    <ScrollView style={styles.homePage} contentContainerStyle={{ paddingTop: insets.top + 14, paddingBottom: insets.bottom + 28, paddingHorizontal: 22 }}>
      <StatusBar style="light" />
      <View style={styles.headerRow}>
        <Pressable accessibilityLabel={`Language: ${language.name}. Tap to change.`} onPress={onChangeLanguage} style={styles.languageChip}>
          <View style={styles.pillFlag}><Flag code={language.code} width={28} /></View>
          <Text style={styles.languageChipText}>{language.nativeName}</Text>
          <Text style={styles.languageChipText}>▾</Text>
        </Pressable>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          {usage?.requests !== null && usage?.requests !== undefined ? (
            <Pressable accessibilityLabel={`${t.usageTitle}: ${usage.requests}`} onPress={onSettings} style={styles.streakPill}>
              <Text style={[styles.languageChipText, usage.rate_limited ? { color: '#FDBA74' } : null]}>
                ⚡ {usage.requests}{usage.daily_limit ? `/${usage.daily_limit}` : ''}
              </Text>
            </Pressable>
          ) : null}
          <View accessibilityLabel={`${progress?.streak_days ?? 0} day streak`} style={styles.streakPill}>
            <FlameIcon />
            <Text style={styles.languageChipText}>{progress?.streak_days ?? 0}</Text>
          </View>
        </View>
      </View>

      <Text style={[styles.pickerEyebrow, { marginTop: 28 }]}>{t.homeEyebrow}</Text>
      <Text style={styles.pickerTitle}>{t.greeting(nickname)} {t.homeTitle}</Text>

      <View style={styles.pickerList}>
        <ActivityCard
          title={t.callTitle}
          subtitle={callLine}
          color="#2FB2F2"
          icon={<VideoIcon />}
          onPress={() => onOpen('calls')}
        />
        <ActivityCard
          title={t.practiceTitle}
          subtitle={practiceLine}
          color="#3DB85C"
          icon={<PencilIcon />}
          onPress={() => onOpen('practice')}
        />
        <ActivityCard
          title={t.progressTitle}
          subtitle={progressLine}
          color="#8E6CEF"
          icon={<ChartIcon />}
          onPress={() => onOpen('progress')}
        />
        <ActivityCard
          title={t.settings}
          subtitle={t.settingsLine}
          color="#6F6A75"
          icon={<Text style={{ color: '#FFF', fontSize: 28, lineHeight: 32 }}>⚙</Text>}
          onPress={onSettings}
        />
      </View>
    </ScrollView>
  );
}

function ActivityCard({ title, subtitle, color, icon, onPress }: {
  title: string;
  subtitle: string;
  color: string;
  icon: ReactNode;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityLabel={title}
      onPress={onPress}
      style={({ pressed }) => [styles.languageCard, pressed && styles.languageCardPressed]}
    >
      <View style={[styles.activityIcon, { backgroundColor: color }]}>{icon}</View>
      <View style={styles.flex}>
        <Text style={styles.activityTitle}>{title}</Text>
        <Text style={styles.languageNative}>{subtitle}</Text>
      </View>
      <Text style={styles.languageChevron}>›</Text>
    </Pressable>
  );
}
