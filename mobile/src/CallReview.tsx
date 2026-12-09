import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { Text } from './AppText';

import { Strings } from './i18n';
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

/** A corrected sentence; its short rule shows only when asked for, to keep the page light. */
function Mistake({ item, t }: { item: Item; t: Strings }) {
  const [open, setOpen] = useState(false);
  return (
    <View style={s.item}>
      <Corrected tokens={item.tokens} />
      {item.why ? (
        open ? (
          <Pressable onPress={() => setOpen(false)}><Text style={s.rule}>{item.why}</Text></Pressable>
        ) : (
          <Pressable accessibilityRole="button" onPress={() => setOpen(true)} hitSlop={8}>
            <Text style={s.whyButton}>{t.why}</Text>
          </Pressable>
        )
      ) : null}
    </View>
  );
}

/**
 * The call review in the learner's lesson format: a table of mistake kinds, then each kind
 * with the sentence written once (wrong words crossed out in red, the fix in green); the short
 * rule behind a tap. The full conversation stays folded away.
 */
export function CallReview({ feedback, messages, t }: { feedback: ConversationFeedback; messages: ChatMessage[]; t: Strings }) {
  const [showConversation, setShowConversation] = useState(false);
  const groups = groupMistakes(feedback);
  const total = groups.reduce((sum, [, items]) => sum + items.length, 0);
  const name = (category: string) => t.categories[category] ?? category;

  return (
    <View style={s.page}>
      <Text style={s.counts}>{t.mistakesCount(total, groups.length)}</Text>
      {feedback.summary ? <Text style={s.muted}>{feedback.summary}</Text> : null}

      {total > 0 && (
        <>
          <View style={s.block}>
            <View style={[s.row, s.headerRow]}>
              <Text style={[s.cell, s.typeCell, s.headerText]}>{t.mistakeType}</Text>
              <Text style={[s.cell, s.countCell, s.headerText]}>×</Text>
              <Text style={[s.cell, s.priorityCell, s.headerText]}>{t.priority}</Text>
            </View>
            {groups.map(([category, items]) => {
              const level = priority(items.length);
              return (
                <View key={category} style={s.row}>
                  <Text style={[s.cell, s.typeCell]}>{name(category)}</Text>
                  <Text style={[s.cell, s.countCell]}>{items.length}</Text>
                  <Text style={[s.cell, s.priorityCell, { color: level.color, fontWeight: '700' }]}>{t.priorities[level.label] ?? level.label}</Text>
                </View>
              );
            })}
          </View>

          <Text style={s.legend}>
            <Text style={s.wrong}>{t.legendWrong}</Text>{t.legendSaid}<Text style={s.right}>{t.legendRight}</Text>{t.legendCorrect}
          </Text>

          {groups.map(([category, items], index) => (
            <View key={category} style={[s.section, index > 0 && s.divider]}>
              <Text style={s.sectionTitle}>
                {index + 1}. {name(category)}{items.length > 1 ? ` (×${items.length})` : ''}
              </Text>
              {items.map((item, i) => <Mistake key={i} item={item} t={t} />)}
            </View>
          ))}
        </>
      )}

      <Pressable
        accessibilityRole="button"
        onPress={() => setShowConversation((open) => !open)}
        style={[s.toggle, s.divider]}
      >
        <Text style={s.toggleText}>{showConversation ? t.hideConversation : t.showConversation}</Text>
      </Pressable>
      {showConversation && messages.map((message, index) => (
        <Text key={index} style={s.line}>
          <Text style={s.speaker}>{message.role === 'user' ? `${t.you}: ` : 'Mira: '}</Text>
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
  whyButton: { color: colors.purple, fontSize: 13, fontWeight: '700' },
  toggle: { paddingVertical: 12, marginTop: 6 },
  toggleText: { color: colors.purple, fontSize: 15, fontWeight: '800' },
  line: { color: colors.ink, fontSize: 15, lineHeight: 21 },
  speaker: { color: colors.purple, fontWeight: '800' },
});
