// The text of a letter with a question. The review desk and the Word file both take it from here, so they can never differ.
import { many, month } from './say.js';

/** The twelve months of the funding year, July to June, and any other month with a payment. */
export function calendar(r) {
  const paid = new Map(r.months.map(([m, a, b]) => [m, [a, b]]));
  const all = new Set(paid.keys());
  if (r.rhythm === 'monthly') for (let i = 0; i < 12; i++) all.add(`${r.year + (i > 5 ? 1 : 0)}-${String(((6 + i) % 12) + 1).padStart(2, '0')}`);
  return [...all].sort().map((m) => ({ m, paid: paid.get(m)?.[0] ?? 0, again: paid.get(m)?.[1] ?? 0 }));
}

export const good = (r) => r.draft?.passed && r.draft.read.verdict === 'fine';

/** The letter: the draft of the model if it passed all checks and the reading, or a fixed text. One sentence can be added by rule. */
export function letter(r, months = calendar(r)) {
  const empty = months.filter((m) => m.paid <= 0);
  const extra = r.pattern === 'Another month was never paid' ? `The records show no payment for ${empty.length === 1 ? month(empty[0].m) : many(empty.length, 'month')} of the agreed year. Please tell us which month each of these lines is for.` : '';
  const ask = (t) => (r.sender === 'S' ? t.replace("the supplier's bill", 'your bill') : t);
  const text = good(r) ? [r.draft.text.seen, r.draft.text.why, ask(r.draft.text.ask)] : [`Funding request ${r.request}, funding year ${r.year}. ${r.facts}`, 'Each service should be paid once, and the records do not show why these lines were paid again.', 'Please send us both invoices and your bill for that month.'];
  return [...text, extra].filter(Boolean).join('\n\n');
}
