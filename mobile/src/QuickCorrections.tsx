import { ScrollView, StyleSheet, View } from 'react-native';

import { Text } from './AppText';
import type { Strings } from './i18n';
import { inlineDiff } from './textDiff';
import { colors } from './theme';
import type { Correction } from './types';

/** The grammar checker's first corrections, to read while the AI writes the full review. */
export function QuickCorrections({ corrections, t }: { corrections: Correction[]; t: Strings }) {
  return (
    <View style={c.card} accessibilityLiveRegion="polite">
      <Text style={c.title}>{t.quickTitle}</Text>
      <ScrollView contentContainerStyle={c.list}>
        {corrections.map((correction, index) => (
          <Text key={index} style={c.sentence}>
            {inlineDiff(correction.original, correction.better).map((token, i) => (
              <Text key={i} style={token.kind === 'wrong' ? c.wrong : token.kind === 'right' ? c.right : undefined}>
                {token.text}
              </Text>
            ))}
          </Text>
        ))}
      </ScrollView>
      <Text style={c.note}>{t.quickNote}</Text>
    </View>
  );
}

const c = StyleSheet.create({
  card: { alignSelf: 'stretch', marginHorizontal: 20, maxHeight: '55%', backgroundColor: '#FFF', borderRadius: 14, padding: 14, gap: 8 },
  title: { color: colors.ink, fontSize: 16, fontWeight: '800' },
  list: { gap: 8 },
  sentence: { color: colors.ink, fontSize: 16, lineHeight: 23 },
  // The learner's approved correction colours, as in the review.
  wrong: { color: '#FF3B30', fontWeight: '700', textDecorationLine: 'line-through' },
  right: { color: '#22C55E', fontWeight: '700' },
  note: { color: colors.muted, fontSize: 13, lineHeight: 18 },
});
