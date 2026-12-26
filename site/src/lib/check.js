// The same checks as in ai/draft.py: every number and every code must stand in the facts, and two lists of words are not allowed.
// A test runs both on the same letters and compares the answers.
const numbers = (t) => new Set([...t.matchAll(/\d[\d,]*(?:\.\d+)?/g)].map((m) => m[0].replaceAll(',', '').replace(/\.0+$/, '')));
const codes = (t) => new Set(t.match(/\b(?:[RSC]-[0-9A-Z]{6,8}|user_\d+|vendorID_\d+)\b/g) ?? []);
export function check(text, source, rules) {
  const words = (pattern) => [...new Set((text.match(new RegExp(pattern, 'gi')) ?? []).map((w) => w.toLowerCase()))].sort();
  return {
    numbers: [...[...numbers(text)].filter((v) => !numbers(source).has(v)), ...[...codes(text)].filter((v) => !codes(source).has(v))],
    accuse: words(rules.accuse),
    guesses: words(rules.guess),
  };
}
