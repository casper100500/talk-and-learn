export type DiffToken = { text: string; changed: boolean };

/** Lower-case word without punctuation, so "Hier," and "hier" count as the same word. */
function normalize(word: string): string {
  return word.toLowerCase().replace(/’/g, "'").replace(/[^\p{L}\p{N}']/gu, '');
}

function tokenize(sentence: string): string[] {
  return sentence.split(/(\s+)/).filter((part) => part.length > 0);
}

/**
 * Word-level comparison of what the learner said with the corrected sentence.
 * Returns both sentences as tokens; only words that differ are marked `changed`,
 * so the review can highlight the actual mistake instead of the whole sentence.
 */
export function diffWords(original: string, better: string): { original: DiffToken[]; better: DiffToken[] } {
  const a = tokenize(original);
  const b = tokenize(better);
  const aWords = a.map((token, index) => ({ index, key: normalize(token) })).filter((w) => w.key);
  const bWords = b.map((token, index) => ({ index, key: normalize(token) })).filter((w) => w.key);

  // Longest common subsequence of words: those are the parts the learner got right.
  const n = aWords.length;
  const m = bWords.length;
  const table: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i -= 1) {
    for (let j = m - 1; j >= 0; j -= 1) {
      table[i]![j] = aWords[i]!.key === bWords[j]!.key
        ? table[i + 1]![j + 1]! + 1
        : Math.max(table[i + 1]![j]!, table[i]![j + 1]!);
    }
  }
  const keptA = new Set<number>();
  const keptB = new Set<number>();
  for (let i = 0, j = 0; i < n && j < m;) {
    if (aWords[i]!.key === bWords[j]!.key) {
      keptA.add(aWords[i]!.index);
      keptB.add(bWords[j]!.index);
      i += 1;
      j += 1;
    } else if (table[i + 1]![j]! >= table[i]![j + 1]!) {
      i += 1;
    } else {
      j += 1;
    }
  }

  const mark = (tokens: string[], kept: Set<number>): DiffToken[] =>
    tokens.map((text, index) => ({ text, changed: normalize(text) !== '' && !kept.has(index) }));
  return { original: mark(a, keptA), better: mark(b, keptB) };
}

export type InlineToken = { text: string; kind: 'same' | 'wrong' | 'right' };

/**
 * The learner's sentence written once, with the correction inside it: removed words marked
 * 'wrong' (shown crossed out in red), added words 'right' (green), right after each other.
 */
export function inlineDiff(original: string, better: string): InlineToken[] {
  const words = (tokens: DiffToken[]) => tokens.filter((token) => token.text.trim());
  const { original: said, better: fixed } = diffWords(original, better);
  const a = words(said);
  const b = words(fixed);
  const out: InlineToken[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    // At each change: first what was said (crossed out), then the fix.
    while (i < a.length && a[i]!.changed) out.push({ text: a[i++]!.text, kind: 'wrong' });
    while (j < b.length && b[j]!.changed) out.push({ text: b[j++]!.text, kind: 'right' });
    // Then one word both sentences share (the comparison keeps them in the same order).
    if (i < a.length && j < b.length) {
      out.push({ text: a[i]!.text, kind: 'same' });
      i += 1;
      j += 1;
    } else if (i < a.length || j < b.length) {
      if (i < a.length) out.push({ text: a[i++]!.text, kind: 'same' });
      else j += 1;
    }
  }
  // Words are separated by single spaces, which belong to no change.
  return out.flatMap((token, index) => (index ? [{ text: ' ', kind: 'same' as const }, token] : [token]));
}

const fold = (text: string) => text.toLowerCase().replace(/’/g, "'");

/**
 * One mistake inside its sentence: the wrong words crossed out with the right ones after them.
 * Falls back to comparing the whole sentences when the model's words are not found verbatim.
 */
export function markMistake(original: string, better: string, wrong: string, right: string): InlineToken[] {
  const at = fold(original).indexOf(fold(wrong));
  if (!wrong || at < 0) return inlineDiff(original, better);
  const before = original.slice(0, at);
  const said = original.slice(at, at + wrong.length);
  const after = original.slice(at + wrong.length);
  // Compare the two spans word by word, so unchanged words inside them stay plain
  // ("je le fais" → "je le faisais" crosses out only "fais"); a missing word is just inserted.
  const tokens: InlineToken[] = [
    { text: before, kind: 'same' },
    ...inlineDiff(said, right),
    { text: after, kind: 'same' },
  ];
  return tokens.filter((token) => token.text);
}
