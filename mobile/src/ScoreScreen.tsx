import { StatusBar } from 'expo-status-bar';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle } from 'react-native-svg';

import { colors, styles } from './theme';
import { ConversationScore } from './types';

function ScoreRing({ value }: { value: number }) {
  const size = 180;
  const stroke = 16;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  return (
    <View style={styles.scoreRing}>
      <Svg width={size} height={size}>
        <Circle cx={size / 2} cy={size / 2} r={radius} stroke={colors.purpleSoft} strokeWidth={stroke} fill="none" />
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={colors.purple}
          strokeWidth={stroke}
          strokeLinecap="round"
          fill="none"
          strokeDasharray={`${circumference} ${circumference}`}
          strokeDashoffset={circumference * (1 - value / 100)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </Svg>
      <View style={styles.scoreRingCenter}>
        <Text style={styles.scoreValue}>{value}</Text>
        <Text style={styles.scoreOutOf}>/ 100</Text>
      </View>
    </View>
  );
}

function ScoreBar({ label, value, hint }: { label: string; value: number | null; hint: string }) {
  return (
    <View style={styles.scoreBarCard}>
      <View style={styles.headerRow}>
        <Text style={styles.cardTitle}>{label}</Text>
        <Text style={styles.scoreBarValue}>{value === null ? 'n/a' : value}</Text>
      </View>
      <View style={styles.scoreTrack}>
        <View style={[styles.scoreFill, { width: `${value ?? 0}%` }]} />
      </View>
      <Text style={styles.cardText}>{hint}</Text>
    </View>
  );
}

export function ScoreScreen({ score, onBack, onExit, exitLabel = 'Back to home' }: {
  score: ConversationScore;
  onBack: () => void;
  onExit: () => void;
  exitLabel?: string;
}) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to review" onPress={onBack} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  Review</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>YOUR SCORE</Text>
        <ScoreRing value={score.overall} />
        <Text style={styles.scoreLabel}>{score.label}</Text>

        <ScoreBar
          label="Accuracy"
          value={score.accuracy}
          hint={score.accuracy === null
            ? 'Not scored: the AI review was unavailable for this call.'
            : `${score.corrections} correction${score.corrections === 1 ? '' : 's'} in ${score.replies} replies.`}
        />
        <ScoreBar label="Fluency" value={score.fluency} hint={`About ${Math.round(score.words / Math.max(1, score.replies))} words per reply (goal: 12).`} />
        <ScoreBar label="Vocabulary" value={score.vocabulary} hint={`${score.unique_words} different words used (goal: 40).`} />

        <View style={styles.scoreStats}>
          {[
            ['Replies', score.replies],
            ['Words', score.words],
            ['Mistakes', score.corrections],
          ].map(([label, value]) => (
            <View key={label} style={styles.scoreStat}>
              <Text style={styles.scoreStatValue}>{value}</Text>
              <Text style={styles.meta}>{label}</Text>
            </View>
          ))}
        </View>

        <Pressable onPress={onExit} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
          <Text style={styles.buttonText}>{exitLabel}</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}
