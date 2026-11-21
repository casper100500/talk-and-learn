export type DiffToken = { text: string; changed: boolean };

/** Lower-case word without punctuation, so "Hier," and "hier" count as the same word. */
function normalize(word: string): string {
  return word.toLowerCase().replace(/[^\p{L}\p{N}']/gu, '').replace(/’/g, "'");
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
