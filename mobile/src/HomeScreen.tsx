import { StatusBar } from 'expo-status-bar';
import { ReactNode, useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Flag } from './Flag';
import { ChartIcon, FlameIcon, PencilIcon, VideoIcon } from './Icons';
import { PracticeLanguage } from './languages';
import { styles } from './theme';
import { Progress } from './types';

type Activity = 'calls' | 'practice' | 'progress';

/** Activity menu: pick a video call, sentence correction, or the results dashboard. */
export function HomeScreen({ token, language, onOpen, onChangeLanguage }: {
  token: string;
  language: PracticeLanguage;
  onOpen: (activity: Activity) => void;
  onChangeLanguage: () => void;
}) {
  const insets = useSafeAreaInsets();
  const [progress, setProgress] = useState<Progress>();

  useEffect(() => {
    api<Progress>('/progress/', {}, token).then(setProgress).catch(() => undefined);
  }, [token]);

  const stats = progress?.languages.find((item) => item.code === language.code);
  const callLine = stats?.calls
    ? `${stats.calls} call${stats.calls === 1 ? '' : 's'} · average ${stats.average_score ?? '–'}`
    : 'Talk freely, say goodbye for your review';
  const practiceLine = stats?.mistakes
    ? `${stats.mistakes} mistake${stats.mistakes === 1 ? '' : 's'} from your calls · ${stats.mastered} mastered`
    : 'Tap-to-answer exercises from your calls';
  const progressLine = progress
    ? `${progress.calls.completed} calls · ${progress.sentences.answered} answers, all languages`
    : 'Calls, scores and accuracy';

  return (
    <ScrollView style={styles.homePage} contentContainerStyle={{ paddingTop: insets.top + 14, paddingBottom: insets.bottom + 28, paddingHorizontal: 22 }}>
      <StatusBar style="light" />
      <View style={styles.headerRow}>
        <Pressable accessibilityLabel={`Language: ${language.name}. Tap to change.`} onPress={onChangeLanguage} style={styles.languageChip}>
          <View style={styles.pillFlag}><Flag code={language.code} width={28} /></View>
          <Text style={styles.languageChipText}>{language.name}</Text>
          <Text style={styles.languageChipText}>▾</Text>
        </Pressable>
        <View accessibilityLabel={`${progress?.streak_days ?? 0} day streak`} style={styles.streakPill}>
          <FlameIcon />
          <Text style={styles.languageChipText}>{progress?.streak_days ?? 0}</Text>
        </View>
      </View>

      <Text style={[styles.pickerEyebrow, { marginTop: 28 }]}>TALK AND LEARN</Text>
      <Text style={styles.pickerTitle}>What do you want to practise?</Text>

      <View style={styles.pickerList}>
        <ActivityCard
          title="Video call with Mira"
          subtitle={callLine}
          color="#2FB2F2"
          icon={<VideoIcon />}
          onPress={() => onOpen('calls')}
        />
        <ActivityCard
          title="Practise my mistakes"
          subtitle={practiceLine}
          color="#3DB85C"
          icon={<PencilIcon />}
          onPress={() => onOpen('practice')}
        />
        <ActivityCard
          title="My progress"
          subtitle={progressLine}
          color="#8E6CEF"
          icon={<ChartIcon />}
          onPress={() => onOpen('progress')}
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
