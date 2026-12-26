import { $, $$, esc, json, many, n, onResize, pct, says, usd, width } from './lib/say.js';

/* ---------------------------------------------------------------- pilot 1: money or mistakes? */

const WAYS = [
  ['model_times_amount', 'Risk and amount together', '#bf8210'],
  ['largest', 'Largest amounts first', '#4a8fd0'],
  ['model', 'The model alone', '#086b47'],
];
let find = 'money';

function curve(data) {
  const [box, slide, text] = [$('#curve'), $('#share'), $('#rank-says')];
  const key = (k) => (find === 'money' ? k : `${k}_lines`);
  const at = () => data.curve[slide.value];
  const w = width(box, 780);
  const [h, l, t, b, r] = [w < 520 ? 330 : 420, 46, 16, 52, 16];
  const x = (s) => l + (s / 0.3) * (w - l - r);
  const y = (v) => t + (1 - v) * (h - t - b);
  const draw = () => {
    const now = at();
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Three lines that rise with the share of lines read. The numbers stand in the text.">${[0, 0.25, 0.5, 0.75, 1].map((v) => `<path d="M${l} ${y(v)}H${w - r}" stroke="${v ? '#bcd6c5' : '#0d3324'}"/><text x="${l - 9}" y="${y(v) + 5}" text-anchor="end">${v * 100}%</text>`).join('')}${[0, 0.05, 0.1, 0.2, 0.3].map((s) => `<text x="${x(s)}" y="${h - 28}" text-anchor="middle">${s * 100}%</text>`).join('')}<text x="${(l + w - r) / 2}" y="${h - 5}" text-anchor="middle">lines read</text>
      <path d="M${x(now.share)} ${t}V${h - b}" stroke="#0d3324" stroke-width="2"/>${WAYS.map(([k, , c]) => `<path d="M${x(0)} ${y(0)}${data.curve.map((d) => `L${x(d.share).toFixed(1)} ${y(d[key(k)]).toFixed(1)}`).join('')}" fill="none" stroke="${c}" stroke-width="3.5" stroke-linejoin="round"/><circle cx="${x(now.share)}" cy="${y(now[key(k)])}" r="7" fill="${c}" stroke="#fff" stroke-width="2.5"/>`).join('')}</svg>
      <div class="stack" style="margin-top:16px">${WAYS.map(([k, name, c]) => `<div class="minibar"><span class="tag" style="--c:${c}">${name}</span><i style="width:${now[key(k)] * 100}%;--c:${c}"></i><b>${pct(now[key(k)])}</b></div>`).join('')}</div>`;
    $('#share-now').textContent = `${(now.share * 100).toFixed(1).replace('.0', '')} of 100`;
    $$('[data-find]').forEach((e) => e.classList.toggle('main', e.dataset.find === find));
    const [big, ai, both] = [now[key('largest')], now[key('model')], now[key('model_times_amount')]];
    says(
      text,
      find === 'money' ? `To find money, start with the largest amounts. That finds ${pct(big)}, without any AI.` : `To find mistakes, the model is ${(ai / big).toFixed(1)} times as good as the largest amounts.`,
      [
        find === 'money' ? `The model alone finds ${pct(ai)}, because it does not look at size. Both together find ${pct(both)}, so AI adds ${Math.round((both - big) * 100)} points here.` : `It finds ${pct(ai)} of the refused lines, against ${pct(big)}. Small wrong lines are easy to miss, and many small ones can show a habit.`,
        now.share <= 0.02 && find === 'money' ? 'With so little time the simple rule is nearly as good as anything else. Try it first.' : '',
      ],
      'Each way puts all lines in an order. The text compares how much of the later refusals stands in the first part of that order.',
    );
  };
  slide.oninput = draw;
  $$('[data-find]').forEach((e) => (e.onclick = () => ((find = e.dataset.find), draw())));
  draw();
}

/* ---------------------------------------------------------------- pilot 2: would you have noticed? */

const money = (v) => (v < 0 ? `minus ${usd(-v)}` : usd(v)).replace(/US\$([\d.]+) million/, () => `US$${n(Math.abs(v))}`);

function quiz({ quiz: list, fates }) {
  const [box, steps, given] = [$('#quiz'), $('#quiz-steps'), []];
  let now = 0;
  const show = () => {
    const q = list[now];
    const mine = given[now];
    steps.innerHTML = list.map((e, i) => `<button type="button" aria-label="Answer ${i + 1}"${i === now ? ' aria-current="step"' : ''} class="${given[i] === undefined ? '' : given[i] === e.right ? 'right' : 'missed'}">${i + 1}</button>`).join('');
    $$('button', steps).forEach((b, i) => (b.onclick = () => ((now = i), show())));
    const done = given.filter((g) => g !== undefined).length;
    box.innerHTML = `<div><h4>What stands in the report</h4><dl class="facts" style="margin-top:12px"><div><dt>Sentence</dt><dd>${esc(q.proof)}</dd></div><div><dt>Headings</dt><dd>${esc(q.columns || 'none')}</dd></div><div><dt>Total row</dt><dd>${esc(q.totals || 'none')}</dd></div></dl></div>
      <div><h4>What the model answered</h4><dl class="facts" style="margin-top:12px"><div><dt>Findings</dt><dd>${n(q.says[0])}</dd></div><div><dt>Monetary effect</dt><dd>${money(q.says[1])}</dd></div><div><dt>To recover</dt><dd>${money(q.says[2])}</dd></div></dl></div>
      ${mine === undefined ? '' : '<div class="says" aria-live="polite"></div>'}
      <div class="row">${mine === undefined ? '<button type="button" data-r="yes">All three are right</button><button type="button" data-r="no">Something is wrong</button>' : now < list.length - 1 ? '<button type="button" class="main" data-next>Next answer</button>' : '<button type="button" data-again>Start again</button>'}</div>`;
    if (mine !== undefined) {
      const hit = given.filter((g, i) => g !== undefined && g === list[i].right).length;
      says($('.says', box), q.right ? 'All three numbers are right.' : `Something is wrong. The table of the committee says ${n(q.official[0])}, ${money(q.official[1])} and ${money(q.official[2])}.`, [
        `${mine === q.right ? 'You saw it.' : 'You decided the other way.'} ${q.passed ? 'The automatic checks let this answer through.' : `The automatic checks stopped it: ${q.failed.join(', and ')}.`}`,
        q.note,
        done === list.length ? `You judged ${hit} of 8 right. In the whole test the checks stopped ${fates['wrong and stopped']} of ${fates['wrong and stopped'] + fates['wrong and passed']} wrong answers. ${many(fates['wrong and passed'], 'wrong answer')} got through, and that is why this pilot is not approved.` : '',
      ]);
    }
    $$('[data-r]', box).forEach((b) => (b.onclick = () => ((given[now] = b.dataset.r === 'yes'), show())));
    if ($('[data-next]', box)) $('[data-next]', box).onclick = () => (now++, show());
    if ($('[data-again]', box)) $('[data-again]', box).onclick = () => ((given.length = 0), (now = 0), show());
  };
  show();
}

/* ---------------------------------------------------------------- pilot 3: the same checks as in ai/draft.py, live */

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

function letters({ letters: list, rules, drafts }) {
  const [pick, area, text] = [$('#letter-kind'), $('#letter-text'), $('#letter-says')];
  pick.innerHTML = list.map((e, i) => `<option value="${i}">${esc(e.name)}${e.allowed ? '' : ' (switched off)'}</option>`).join('');
  const first = (e) => [e.draft.seen, e.draft.why, e.draft.ask].join('\n\n');
  const judge = () => {
    const e = list[pick.value];
    const c = check(area.value, e.source, rules);
    const stopped = [c.numbers.length && `${c.numbers.join(', ')} ${c.numbers.length > 1 ? 'do' : 'does'} not stand in the facts`, c.accuse.length && `“${c.accuse.join('”, “')}” accuses somebody`, c.guesses.length && `“${c.guesses.join('”, “')}” is a guess`].filter(Boolean);
    const same = area.value === first(e);
    says(
      text,
      stopped.length ? 'Stopped. Nobody would see this letter.' : !e.allowed && same ? 'The checks let it pass. A reader did not.' : 'It passes the checks. Now a person reads it.',
      [
        stopped.length ? `${stopped.join('. ')}.` : !e.allowed && same ? `${e.read.reason} ${e.fine === 0 ? `All ${e.drafts}` : `${e.drafts - e.fine} of ${e.drafts}`} letters of this kind had such a sentence, so the model may not write them.` : same ? `${e.fine} of ${e.drafts} letters of this kind were fine as they were.` : 'Every number stands in the facts, and no word accuses or guesses. The checks cannot tell whether the sentence is true.',
        !stopped.length && same && e.allowed ? 'Try it: change one digit of an amount, or write that somebody made a mistake.' : '',
      ],
      `The checks compare every number and every code with the facts, and look for two lists of words. They are the same rules as in the test of ${drafts.all} letters.`,
    );
  };
  const show = () => {
    const e = list[pick.value];
    $('#letter-facts').innerHTML = e.facts.map((f) => `<li>${esc(f)}</li>`).join('');
    area.value = first(e);
    judge();
  };
  pick.onchange = show;
  area.oninput = judge;
  show();
}

json('/data/ai.json').then((data) => {
  curve(data);
  quiz(data);
  letters(data);
  onResize(() => curve(data));
});
