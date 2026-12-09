import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { InlineToken, inlineDiff, markMistake } from './textDiff';
import { colors } from './theme';
import { ChatMessage, ConversationFeedback } from './types';

// The learner's approved correction colours (same as the English lessons).
const RED = '#FF3B30';
const GREEN = '#22C55E';
const ORANGE = '#F59E0B';

type Item = { category: string; tokens: InlineToken[]; why: string };

/** One entry per mistake, grouped by kind, most frequent kind first. */
function groupMistakes(feedback: ConversationFeedback) {
  const items: Item[] = feedback.corrections.flatMap((correction) => {
    const original = String(correction.original ?? '');
    const better = String(correction.better ?? '');
    if (correction.mistakes?.length) {
      return correction.mistakes.map((m) => ({
        category: m.category || 'Other',
        tokens: markMistake(original, better, m.wrong, m.right),
        why: m.why,
      }));
    }
    // Reviews from before mistake kinds were recorded: the whole sentence, one group.
    return [{ category: 'Corrections', tokens: inlineDiff(original, better), why: correction.explanation }];
  });
  const groups = new Map<string, Item[]>();
  for (const item of items) groups.set(item.category, [...(groups.get(item.category) ?? []), item]);
  return [...groups.entries()].sort((a, b) => b[1].length - a[1].length);
}

function priority(count: number) {
  if (count >= 3) return { label: 'High', color: RED };
  if (count === 2) return { label: 'Medium', color: ORANGE };
  return { label: 'Low', color: colors.muted };
}

function Corrected({ tokens }: { tokens: InlineToken[] }) {
  return (
    <Text style={s.sentence}>
      {tokens.map((token, index) => (
        <Text key={index} style={token.kind === 'wrong' ? s.wrong : token.kind === 'right' ? s.right : undefined}>
          {token.text}
        </Text>
      ))}
    </Text>
  );
}

/**
 * The call review in the learner's lesson format: what went well, a table of mistake kinds,
 * then each kind with the sentence written once (wrong words crossed out in red, the fix in
 * green) and one short rule. The full conversation stays folded away.
 */
export function CallReview({ feedback, messages }: { feedback: ConversationFeedback; messages: ChatMessage[] }) {
  const [showConversation, setShowConversation] = useState(false);
  const groups = groupMistakes(feedback);
  const total = groups.reduce((sum, [, items]) => sum + items.length, 0);
  const strengths = feedback.strengths ?? [];

  return (
    <View style={s.page}>
      <Text style={s.counts}>
        {total ? `${total} mistake${total === 1 ? '' : 's'} · ${groups.length} type${groups.length === 1 ? '' : 's'}` : 'No mistakes found'}
      </Text>
      {feedback.summary ? <Text style={s.muted}>{feedback.summary}</Text> : null}

      {strengths.length > 0 && (
        <View style={s.block}>
          <Text style={s.label}>WHAT WENT WELL</Text>
          {strengths.map((strength, index) => (
            <Text key={index} style={s.strength}><Text style={s.check}>✓ </Text>{strength}</Text>
          ))}
        </View>
      )}

      {total > 0 && (
        <>
          <View style={s.block}>
            <View style={[s.row, s.headerRow]}>
              <Text style={[s.cell, s.typeCell, s.headerText]}>Mistake type</Text>
              <Text style={[s.cell, s.countCell, s.headerText]}>×</Text>
              <Text style={[s.cell, s.priorityCell, s.headerText]}>Priority</Text>
            </View>
            {groups.map(([category, items]) => {
              const level = priority(items.length);
              return (
                <View key={category} style={s.row}>
                  <Text style={[s.cell, s.typeCell]}>{category}</Text>
                  <Text style={[s.cell, s.countCell]}>{items.length}</Text>
                  <Text style={[s.cell, s.priorityCell, { color: level.color, fontWeight: '700' }]}>{level.label}</Text>
                </View>
              );
            })}
          </View>

          <Text style={s.legend}>
            <Text style={s.wrong}>crossed out</Text> = what you said, <Text style={s.right}>green</Text> = correct
          </Text>

          {groups.map(([category, items], index) => (
            <View key={category} style={[s.section, index > 0 && s.divider]}>
              <Text style={s.sectionTitle}>
                {index + 1}. {category}{items.length > 1 ? ` (×${items.length})` : ''}
              </Text>
              {items.map((item, i) => (
                <View key={i} style={s.item}>
                  <Corrected tokens={item.tokens} />
                  {item.why ? <Text style={s.rule}>{item.why}</Text> : null}
                </View>
              ))}
            </View>
          ))}
        </>
      )}

      <Pressable
        accessibilityRole="button"
        onPress={() => setShowConversation((open) => !open)}
        style={[s.toggle, s.divider]}
      >
        <Text style={s.toggleText}>{showConversation ? 'Hide' : 'Show'} full conversation {showConversation ? '▴' : '▾'}</Text>
      </Pressable>
      {showConversation && messages.map((message, index) => (
        <Text key={index} style={s.line}>
          <Text style={s.speaker}>{message.role === 'user' ? 'You: ' : 'Mira: '}</Text>
          {message.content}
        </Text>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  page: { gap: 10 },
  counts: { color: colors.ink, fontSize: 17, fontWeight: '800' },
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  block: { gap: 4, marginTop: 6 },
  label: { color: colors.muted, fontSize: 11, fontWeight: '800', letterSpacing: 1.2 },
  strength: { color: colors.ink, fontSize: 15, lineHeight: 21 },
  check: { color: GREEN, fontWeight: '700' },
  row: { flexDirection: 'row', borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.border, paddingVertical: 6 },
  headerRow: { borderBottomColor: colors.muted },
  headerText: { color: colors.muted, fontSize: 12, fontWeight: '800' },
  cell: { color: colors.ink, fontSize: 15 },
  typeCell: { flex: 1 },
  countCell: { width: 40, textAlign: 'center' },
  priorityCell: { width: 76, textAlign: 'right' },
  legend: { color: colors.muted, fontSize: 13, marginTop: 6 },
  section: { gap: 8, paddingTop: 10 },
  divider: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  sectionTitle: { color: colors.ink, fontSize: 16, fontWeight: '800' },
  item: { gap: 2 },
  sentence: { color: colors.ink, fontSize: 16, lineHeight: 23 },
  wrong: { color: RED, fontWeight: '700', textDecorationLine: 'line-through' },
  right: { color: GREEN, fontWeight: '700' },
  rule: { color: colors.muted, fontSize: 14, lineHeight: 19 },
  toggle: { paddingVertical: 12, marginTop: 6 },
  toggleText: { color: colors.purple, fontSize: 15, fontWeight: '800' },
  line: { color: colors.ink, fontSize: 15, lineHeight: 21 },
  speaker: { color: colors.purple, fontWeight: '800' },
});
