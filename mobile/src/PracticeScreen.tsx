import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { Text } from './AppText';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from './api';
import { Strings, strings } from './i18n';
import { PracticeLanguage } from './languages';
import { InlineToken, inlineDiff } from './textDiff';
import { colors, styles } from './theme';
import { BuildItem, ChoiceItem, Progress, Quiz, User } from './types';

// The learner's approved colours, as in the call review.
const RED = '#FF3B30';
const GREEN = '#22C55E';
const PASS_AT = 0.7;

/** Same comparison as the backend: case, apostrophes, punctuation and spacing do not matter. */
function normalize(text: string): string {
  return text.normalize('NFC').toLowerCase().replace(/’/g, "'").replace(/[.,!?;:«»"()]/g, ' ').replace(/\s+/g, ' ').trim();
}

function record(token: string, language: string, kind: 'gap' | 'order', prompt: string, answer: string, expected: string, correct: boolean, mistakeId: number | null) {
  api('/practice/attempts/', {
    method: 'POST',
    body: JSON.stringify({ language, kind, source: 'quiz', prompt, answer, expected, is_correct: correct, mistake_id: mistakeId }),
  }, token).catch(() => undefined);
}

/** Practice menu: pick an AI quiz (A/B/C/D or sentence building), written for the learner's level. */
export function PracticeScreen({ token, language, onExit }: {
  token: string;
  language: PracticeLanguage;
  onExit: () => void;
  onCall?: () => void;
}) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const [quiz, setQuiz] = useState<Quiz>();
  const [loading, setLoading] = useState<Quiz['kind']>();
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(0);
  const [native, setNative] = useState('uk');

  useEffect(() => {
    api<Progress>(`/progress/?language=${language.code}`, {}, token).then((p) => setSaved(p.mistakes.saved)).catch(() => undefined);
    api<User>('/auth/me/', {}, token).then((user) => setNative(user.native_language)).catch(() => undefined);
  }, [token, language.code]);

  async function start(kind: Quiz['kind']) {
    setLoading(kind);
    setError('');
    try {
      setQuiz(await api<Quiz>('/practice/quiz/', { method: 'POST', body: JSON.stringify({ language: language.code, kind }) }, token));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to write the quiz.');
    } finally {
      setLoading(undefined);
    }
  }

  const back = () => setQuiz(undefined);
  const header = (label: string, onPress: () => void) => (
    <View style={styles.reviewHeader}>
      <Pressable accessibilityLabel={`${t.back}: ${label}`} onPress={onPress} style={styles.reviewBack}>
        <Text style={styles.reviewBackText}>‹  {label}</Text>
      </Pressable>
    </View>
  );

  if (quiz) {
    return (
      <View style={[styles.app, { paddingTop: insets.top }]}>
        <StatusBar style="dark" />
        {header(t.quizMenu, back)}
        {quiz.kind === 'choice'
          ? <ChoiceQuiz key={quiz.items[0]?.sentence} items={quiz.items} t={t} bottom={insets.bottom} onDone={(rows) => rows.forEach((r) => record(token, language.code, 'gap', r.prompt, r.answer, r.expected, r.correct, r.mistakeId))} onAgain={() => start('choice')} onMenu={back} />
          : <BuildQuiz key={quiz.items[0]?.source} items={quiz.items} t={t} bottom={insets.bottom} onDone={(rows) => rows.forEach((r) => record(token, language.code, 'order', r.prompt, r.answer, r.expected, r.correct, r.mistakeId))} onAgain={() => start('build')} onMenu={back} />}
      </View>
    );
  }

  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      {header(t.home, onExit)}
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>{t.practiceTitle.toUpperCase()}</Text>
        <Text style={styles.title}>{t.quizMenu}</Text>
        <Text style={s.muted}>{t.practiceIntro(saved)}</Text>
        {[
          { kind: 'choice' as const, title: t.choiceQuiz, line: t.choiceQuizLine, icon: 'ABC' },
          { kind: 'build' as const, title: t.buildQuiz, line: t.buildQuizLine(t.nativeNames[native] ?? native), icon: '▭▭' },
        ].map((item) => (
          <Pressable
            key={item.kind}
            onPress={() => start(item.kind)}
            disabled={loading !== undefined}
            style={({ pressed }) => [s.menuRow, pressed && styles.buttonMuted]}
          >
            <View style={s.menuIcon}><Text style={s.menuIconText}>{item.icon}</Text></View>
            <View style={styles.flex}>
              <Text style={s.menuTitle}>{item.title}</Text>
              <Text style={s.muted}>{item.line}</Text>
            </View>
            {loading === item.kind ? <ActivityIndicator /> : <Text style={s.chevron}>›</Text>}
          </Pressable>
        ))}
        {loading ? <Text style={s.muted}>{t.writingQuiz}</Text> : null}
        {error ? <Text style={styles.error}>{error}</Text> : null}
      </ScrollView>
    </View>
  );
}

type Row = { prompt: string; answer: string; expected: string; correct: boolean; mistakeId: number | null };

function Summary({ right, total, t }: { right: number; total: number; t: Strings }) {
  const passed = total > 0 && right / total >= PASS_AT;
  return (
    <View style={s.summary}>
      <Text style={[s.verdict, { color: passed ? GREEN : RED }]}>{passed ? t.passed : t.failed}</Text>
      <Text style={s.summaryText}>{t.scoreLine(right, total)} · {Math.round((right / Math.max(1, total)) * 100)}%</Text>
    </View>
  );
}

function Actions({ t, onAgain, onMenu }: { t: Strings; onAgain: () => void; onMenu: () => void }) {
  return (
    <View style={{ gap: 10, marginTop: 10 }}>
      <Pressable onPress={onAgain} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
        <Text style={styles.buttonText}>{t.newQuiz}</Text>
      </Pressable>
      <Pressable onPress={onMenu} style={s.secondary}><Text style={s.secondaryText}>{t.quizMenu}</Text></Pressable>
    </View>
  );
}

/** Ten gap sentences, all on one page; options are full-width rows, checked together. */
function ChoiceQuiz({ items, t, bottom, onDone, onAgain, onMenu }: {
  items: ChoiceItem[];
  t: Strings;
  bottom: number;
  onDone: (rows: Row[]) => void;
  onAgain: () => void;
  onMenu: () => void;
}) {
  const [picked, setPicked] = useState<Record<number, string>>({});
  const [checked, setChecked] = useState(false);
  const count = Object.keys(picked).length;

  function check() {
    setChecked(true);
    onDone(items.map((item, i) => ({
      prompt: item.sentence, answer: picked[i] ?? '', expected: item.answer,
      correct: normalize(picked[i] ?? '') === normalize(item.answer), mistakeId: item.mistake_id,
    })));
  }

  if (checked) {
    const wrong = items.map((item, i) => ({ item, i })).filter(({ item, i }) => normalize(picked[i] ?? '') !== normalize(item.answer));
    return (
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: bottom + 28 }]}>
        <Summary right={items.length - wrong.length} total={items.length} t={t} />
        {wrong.length === 0 ? <Text style={s.muted}>{t.allCorrect}</Text> : null}
        {wrong.map(({ item, i }, n) => (
          <View key={i} style={[s.item, n > 0 && s.divider]}>
            <Text style={s.sentence}>{i + 1}. {item.sentence}</Text>
            <Text style={s.optionsRow}>
              {item.options.map((option, k) => {
                const isAnswer = option === item.answer;
                const isPick = option === picked[i];
                return (
                  <Text key={k}>
                    {k > 0 ? <Text style={s.dot}>  ·  </Text> : null}
                    <Text style={isAnswer ? s.right : isPick ? s.wrongPick : s.plainOption}>
                      {isAnswer ? '✓ ' : isPick ? '✕ ' : ''}{option}
                    </Text>
                  </Text>
                );
              })}
            </Text>
            {item.rule ? <Text style={s.rule}>{item.rule}</Text> : null}
          </View>
        ))}
        <Actions t={t} onAgain={onAgain} onMenu={onMenu} />
      </ScrollView>
    );
  }

  return (
    <View style={styles.flex}>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: 24 }]}>
        {items.map((item, i) => (
          <View key={i} style={[s.item, i > 0 && s.divider]}>
            <Text style={s.sentence}>{i + 1}. {item.sentence}</Text>
            {item.options.map((option) => {
              const selected = picked[i] === option;
              return (
                <Pressable
                  key={option}
                  accessibilityRole="radio"
                  accessibilityState={{ selected }}
                  onPress={() => setPicked((current) => ({ ...current, [i]: option }))}
                  style={[s.option, selected && s.optionSelected]}
                >
                  <Text style={[s.optionText, selected && s.optionTextSelected]}>{selected ? '✓  ' : ''}{option}</Text>
                </Pressable>
              );
            })}
          </View>
        ))}
      </ScrollView>
      <View style={[s.footer, { paddingBottom: bottom + 12 }]}>
        <Text style={s.muted}>{t.answered(count, items.length)}</Text>
        <Pressable
          onPress={check}
          disabled={count < items.length}
          style={({ pressed }) => [styles.button, s.footerButton, (pressed || count < items.length) && styles.buttonMuted]}
        >
          <Text style={styles.buttonText}>{t.check}</Text>
        </Pressable>
      </View>
    </View>
  );
}

function Corrected({ tokens }: { tokens: InlineToken[] }) {
  return (
    <Text style={s.sentence}>
      {tokens.map((token, k) => (
        <Text key={k} style={token.kind === 'wrong' ? s.wrongStrike : token.kind === 'right' ? s.right : undefined}>{token.text}</Text>
      ))}
    </Text>
  );
}

/**
 * Five sentences to build from word tiles, one at a time. A tapped tile moves into the
 * sentence and leaves an empty place in the bank; tapping it in the sentence puts it back.
 */
function BuildQuiz({ items, t, bottom, onDone, onAgain, onMenu }: {
  items: BuildItem[];
  t: Strings;
  bottom: number;
  onDone: (rows: Row[]) => void;
  onAgain: () => void;
  onMenu: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [built, setBuilt] = useState<number[][]>(() => items.map(() => []));
  const [checked, setChecked] = useState(false);
  const item = items[index]!;
  const chosen = built[index]!;
  const sentenceOf = (i: number) => built[i]!.map((k) => items[i]!.tiles[k]).join(' ');
  const isRight = (i: number) => items[i]!.accepted.includes(normalize(sentenceOf(i)));

  const update = (next: number[]) => setBuilt((all) => all.map((row, i) => (i === index ? next : row)));

  function next() {
    if (index < items.length - 1) {
      setIndex(index + 1);
      return;
    }
    setChecked(true);
    onDone(items.map((it, i) => ({
      prompt: it.source, answer: sentenceOf(i), expected: it.answer, correct: isRight(i), mistakeId: it.mistake_id,
    })));
  }

  if (checked) {
    const wrong = items.map((it, i) => i).filter((i) => !isRight(i));
    return (
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: bottom + 28 }]}>
        <Summary right={items.length - wrong.length} total={items.length} t={t} />
        {wrong.length === 0 ? <Text style={s.muted}>{t.allCorrect}</Text> : (
          <Text style={s.legend}>
            <Text style={s.wrongStrike}>abc</Text> = {t.yourAnswer.toLowerCase()}, <Text style={s.right}>abc</Text> = {t.correctAnswer.toLowerCase()}
          </Text>
        )}
        {wrong.map((i, n) => (
          <View key={i} style={[s.item, n > 0 && s.divider]}>
            <Text style={s.source}>{i + 1}. {items[i]!.source}</Text>
            <Corrected tokens={inlineDiff(sentenceOf(i) || '…', items[i]!.answer)} />
            {items[i]!.rule ? <Text style={s.rule}>{items[i]!.rule}</Text> : null}
          </View>
        ))}
        <Actions t={t} onAgain={onAgain} onMenu={onMenu} />
      </ScrollView>
    );
  }

  return (
    <View style={styles.flex}>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: 24 }]}>
        <Text style={s.muted}>{index + 1} / {items.length} · {t.translate}</Text>
        <Text style={s.source}>{item.source}</Text>
        <View style={s.answerArea}>
          {chosen.map((k) => (
            <Pressable key={k} onPress={() => update(chosen.filter((x) => x !== k))} style={[s.tile, s.tilePlaced]}>
              <Text style={s.tileText}>{item.tiles[k]}</Text>
            </Pressable>
          ))}
        </View>
        <View style={s.bank}>
          {item.tiles.map((tile, k) => (chosen.includes(k) ? (
            <View key={k} style={[s.tile, s.tileEmpty]}><Text style={[s.tileText, { opacity: 0 }]}>{tile}</Text></View>
          ) : (
            <Pressable key={k} onPress={() => update([...chosen, k])} style={s.tile}>
              <Text style={s.tileText}>{tile}</Text>
            </Pressable>
          )))}
        </View>
        {chosen.length > 0 && (
          <Pressable onPress={() => update([])} hitSlop={8}><Text style={s.link}>{t.reset}</Text></Pressable>
        )}
      </ScrollView>
      <View style={[s.footer, { paddingBottom: bottom + 12 }]}>
        <Text style={s.muted}>{index + 1}/{items.length}</Text>
        <Pressable
          onPress={next}
          disabled={chosen.length === 0}
          style={({ pressed }) => [styles.button, s.footerButton, (pressed || chosen.length === 0) && styles.buttonMuted]}
        >
          <Text style={styles.buttonText}>{index < items.length - 1 ? t.next : t.check}</Text>
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  menuRow: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 14, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.border },
  menuIcon: { width: 46, height: 46, borderRadius: 12, backgroundColor: colors.purpleSoft, alignItems: 'center', justifyContent: 'center' },
  menuIconText: { color: colors.purple, fontWeight: '900', fontSize: 13 },
  menuTitle: { color: colors.ink, fontSize: 17, fontWeight: '800' },
  chevron: { color: colors.muted, fontSize: 24 },
  item: { gap: 8, paddingVertical: 12 },
  divider: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  sentence: { color: colors.ink, fontSize: 17, lineHeight: 24 },
  source: { color: colors.ink, fontSize: 18, fontWeight: '700', lineHeight: 25 },
  option: { minHeight: 46, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF' },
  optionSelected: { backgroundColor: colors.purpleSoft, borderColor: colors.purple },
  optionText: { color: colors.ink, fontSize: 16 },
  optionTextSelected: { color: colors.purple, fontWeight: '800' },
  footer: { flexDirection: 'row', alignItems: 'center', gap: 14, paddingHorizontal: 22, paddingTop: 12, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border, backgroundColor: colors.cream },
  footerButton: { flex: 1 },
  summary: { gap: 2, paddingBottom: 6 },
  verdict: { fontSize: 22, fontWeight: '900' },
  summaryText: { color: colors.ink, fontSize: 15, fontWeight: '700' },
  optionsRow: { fontSize: 16, lineHeight: 24 },
  dot: { color: colors.muted },
  plainOption: { color: colors.muted },
  right: { color: GREEN, fontWeight: '700' },
  wrongPick: { color: RED, fontWeight: '700' },
  wrongStrike: { color: RED, fontWeight: '700', textDecorationLine: 'line-through' },
  rule: { color: colors.muted, fontSize: 14, lineHeight: 19 },
  legend: { color: colors.muted, fontSize: 13 },
  answerArea: { minHeight: 64, flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border },
  bank: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingTop: 12 },
  tile: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: 10, borderWidth: 1, borderColor: colors.border, backgroundColor: '#FFF', minHeight: 44, justifyContent: 'center' },
  tilePlaced: { backgroundColor: colors.purpleSoft, borderColor: colors.purple },
  tileEmpty: { backgroundColor: '#EFEBE6', borderColor: '#EFEBE6' },
  tileText: { color: colors.ink, fontSize: 16, fontWeight: '600' },
  link: { color: colors.purple, fontSize: 15, fontWeight: '800', paddingTop: 6 },
  secondary: { paddingVertical: 12, alignItems: 'center' },
  secondaryText: { color: colors.purple, fontSize: 15, fontWeight: '800' },
});
