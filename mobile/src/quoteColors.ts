import type { InlineToken } from './textDiff';

const QUOTE = /«[^»]+»|“[^”]+”|"[^"]+"/g;
// The words just before a quote tell what it is: "not …" is the mistake, "say …" the correction.
// Other quotes, such as the name of a song, match neither and keep their colour.
const WRONG_BEFORE = /(?:^|[^\p{L}])(?:not|instead of|rather than|(?:don't|never) say|you said|pas|jamais|au lieu de|plutôt que|tu as dit)[\s,:]*$/iu;
const RIGHT_BEFORE = /(?:^|[^\p{L}])(?:say|on dit|dis|dire|on dit plutôt|dis plutôt|dire plutôt)[\s,:]*$/iu;
// “X”, not “Y”: the quote before "not" is the correction.
const RIGHT_AFTER = /^[\s,;.]*(?:and |et )?(?:not|instead of|rather than|pas|non|au lieu de|plutôt que)[\s,:]*[«“"]/iu;

/** Mira's line with the quoted mistakes marked 'wrong' and the quoted corrections 'right'. */
export function colorQuotes(line: string): InlineToken[] {
  const tokens: InlineToken[] = [];
  let end = 0;
  for (const match of line.matchAll(QUOTE)) {
    const start = match.index;
    const before = line.slice(0, start).replace(/’/g, "'");
    const after = line.slice(start + match[0].length);
    const kind = WRONG_BEFORE.test(before) ? 'wrong' : RIGHT_BEFORE.test(before) || RIGHT_AFTER.test(after) ? 'right' : 'same';
    tokens.push({ text: line.slice(end, start), kind: 'same' }, { text: match[0], kind });
    end = start + match[0].length;
  }
  tokens.push({ text: line.slice(end), kind: 'same' });
  return tokens.filter((token) => token.text);
}
