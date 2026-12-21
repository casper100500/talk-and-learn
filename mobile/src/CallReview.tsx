import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { Text } from './AppText';

import { Strings } from './i18n';
import { inlineDiff } from './textDiff';
import { colors } from './theme';
import { ChatMessage, ConversationFeedback, ConversationScore, Correction } from './types';

// The learner's approved correction colours (same as the English lessons).
const RED = '#FF3B30';

/** Red for a poor call, green for a good or excellent one, grey without a review. */
export function resultColor(label: string | undefined) {
  if (!label) return colors.muted;
  return label === 'Poor' ? RED : '#15803D';
}

/** The result in one word, and in how many answers there was a mistake. */
export function CallResult({ score, t }: { score: ConversationScore; t: Strings }) {
  return (
    <View>
      <Text style={[s.result, { color: resultColor(score.label) }]}>{t.results[score.label] ?? score.label}</Text>
      <Text style={s.muted}>{t.resultLine(score.wrong_replies, score.replies)}</Text>
    </View>
  );
}

/** Each correction next to the answer it belongs to; the ones without an answer come last. */
function matchCorrections(messages: ChatMessage[], corrections: Correction[]) {
  const byMessage = new Map<number, Correction[]>();
  const unmatched: Correction[] = [];
  for (const correction of corrections) {
    const original = correction.original.trim();
    const exact = messages.findIndex((m) => m.role === 'user' && m.content.trim() === original);
    // Older reviews may quote only a part of the answer.
    const index = exact >= 0 ? exact : messages.findIndex((m) => m.role === 'user' && m.content.includes(original));
    if (original && index >= 0) byMessage.set(index, [...(byMessage.get(index) ?? []), correction]);
    else unmatched.push(correction);
  }
  return { byMessage, unmatched };
}

/** The short rules of a correction, one per mistake. */
function rules(correction: Correction): string[] {
  const whys = correction.mistakes?.length ? correction.mistakes.map((m) => m.why) : [correction.explanation];
  return [...new Set(whys.filter(Boolean))];
}

/** An answer with a mistake: a red bubble; a tap shows what to say instead and why. */
function WrongAnswer({ content, corrections }: { content: string; corrections: Correction[] }) {
  const [open, setOpen] = useState(false);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ expanded: open }}
      onPress={() => setOpen((value) => !value)}
      style={[s.bubble, s.mine, s.wrongBubble]}
    >
      {open ? corrections.map((correction, index) => (
        <View key={index} style={s.correction}>
          <Text style={s.text}>
            {inlineDiff(correction.original, correction.better).map((token, i) => (
              <Text key={i} style={token.kind === 'wrong' ? s.wrong : token.kind === 'right' ? s.right : undefined}>{token.text}</Text>
            ))}
          </Text>
          {rules(correction).map((why) => <Text key={why} style={s.rule}>{why}</Text>)}
        </View>
      )) : <Text style={[s.text, s.wrongText]}>{content}  ▾</Text>}
    </Pressable>
  );
}

/** The whole conversation, with the learner's wrong answers in red. */
export function CallReview({ feedback, messages, t }: { feedback: ConversationFeedback; messages: ChatMessage[]; t: Strings }) {
  const { byMessage, unmatched } = matchCorrections(messages, feedback.corrections);
  return (
    <View style={s.page}>
      {feedback.corrections.length ? <Text style={s.muted}>{t.tapToCorrect}</Text> : null}
      {messages.map((message, index) => {
        const corrections = byMessage.get(index);
        if (corrections) return <WrongAnswer key={index} content={message.content} corrections={corrections} />;
        return (
          <View key={index} style={[s.bubble, message.role === 'user' ? s.mine : s.mira]}>
            <Text style={s.text}>{message.content}</Text>
          </View>
        );
      })}
      {unmatched.map((correction, index) => <WrongAnswer key={`unmatched-${index}`} content={correction.original} corrections={[correction]} />)}
    </View>
  );
}

const s = StyleSheet.create({
  page: { gap: 10 },
  result: { fontSize: 26, fontWeight: '900' },
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  bubble: { maxWidth: '88%', paddingVertical: 10, paddingHorizontal: 13, borderRadius: 16 },
  mira: { alignSelf: 'flex-start', backgroundColor: '#F0EEF7' },
  mine: { alignSelf: 'flex-end', backgroundColor: '#E6E0FF' },
  wrongBubble: { backgroundColor: '#FFECEA', borderWidth: 1, borderColor: '#FFB4AE' },
  text: { color: colors.ink, fontSize: 16, lineHeight: 23 },
  wrongText: { color: '#C4231A' },
  correction: { gap: 6 },
  wrong: { color: RED, fontWeight: '700', textDecorationLine: 'line-through' },
  right: { color: '#15803D', fontWeight: '700' },
  rule: { color: colors.muted, fontSize: 14, lineHeight: 19 },
});
