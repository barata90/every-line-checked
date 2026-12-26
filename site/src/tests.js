import { $, $$, esc, exact, json, many, n, pct, says, usd } from './lib/say.js';
import { engine, rows, script, year } from './lib/engine.js';

const box = $('#detail');
const euro = (t) => (t.area === 'Purchases' ? '€' : 'US$');
const STEPS = [0, 10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000];

/** Counts in one shape for both areas. */
function counts(t) {
  const x = t.numbers;
  if (t.area === 'Invoices') return { found: x.found, stopped: x.stopped, explained: x.explained, unknown: x.unknown, open: x.open, money: x.open_amount };
  const by = (k) => x.by_status[k]?.n ?? 0;
  return { found: x.found, stopped: by('stopped'), explained: by('explained') + by('returned'), unknown: by('cannot be checked'), open: by('open'), money: x.by_status.open?.value ?? 0 };
}

/** What the numbers of a test mean, in words. The rules are the same for all tests. */
function meaning(t) {
  const c = counts(t);
  const s = euro(t);
  const x = t.numbers;
  const why = [];
  let main;
  if (!t.approved) {
    main = 'Tried, and not approved.';
    why.push(`It points at ${n(c.found)} lines, but the official reviewer had refused or reduced only ${pct(x.agreement)} of them. A team that follows this test would ask more needless questions than useful ones.`);
  } else if (c.open === 0 && c.unknown === 0) {
    main = `This control works: all ${n(c.found)} lines were stopped.`;
    why.push('The test stays switched on. The day it finds a paid line is the day the control has changed.');
  } else if (c.open === 0) {
    main = `${n(c.unknown)} lines cannot be checked with this file.`;
    why.push('The test says so instead of guessing. The missing field stands under “What it cannot see”.');
  } else {
    main = `${n(c.open)} of ${n(c.found)} lines need a question${c.money ? `, worth ${usd(c.money, s)}` : ''}.`;
    const parts = [c.stopped && `${n(c.stopped)} were already stopped by the reviewer`, c.explained && `${n(c.explained)} are explained by a record`, c.unknown && `${n(c.unknown)} cannot be checked`].filter(Boolean);
    if (parts.length) why.push(`Of the rest, ${parts.join(', ').replace(/, ([^,]*)$/, ' and $1')}.`);
  }
  if (t.approved && x.recall) why.push(`The official reviewer refused ${n(x.official)} lines for the same reason. The test finds ${Math.round(x.recall * 100)} of every 100 of them.${x.recall < 0.7 ? ' The rest was refused on papers that are not in this file.' : ''}`);
  return [main, why, t.approved ? 'Found, stopped, explained and open are counted by the SQL below. “Finds 90 of 100” compares the test with the reason codes that the reviewer of the fund wrote on each refused line.' : 'The reviewer decided on every line of this file. A test is approved only if most of the lines it points at were refused or reduced, or if the rest can be explained.'];
}

function bars(t) {
  const c = counts(t);
  const list = [['Stopped by the reviewer', c.stopped, 'stop'], ['Explained by a record', c.explained, 'known'], ['Cannot be checked', c.unknown, 'blind'], [t.approved ? 'Question to ask' : 'Paid', c.open, 'ask']].filter((r) => r[1]);
  return `<div class="stack">${list.map(([name, v, k]) => `<div class="minibar"><span class="tag ${k}">${name}</span><i style="width:${Math.max(0.6, (v / c.found) * 100)}%;--c:var(--${k})"></i><b>${n(v)}</b></div>`).join('')}</div>`;
}

function amount(t) {
  if (!t.amounts.length || t.amounts.length < 20) return '';
  return `<div class="block"><h3>How large must an amount be?</h3><p>Nobody has time for every question. Move the limit and see what you would lose.</p>
  <label for="least">Smallest amount worth a question: <span id="least-now"></span></label><input type="range" id="least" min="0" max="${STEPS.length - 1}" value="0">
  <div class="stack" id="least-bars"></div><div class="says" id="least-says" aria-live="polite"></div></div>`;
}

function setAmount(t) {
  const slide = $('#least');
  if (!slide) return;
  const s = euro(t);
  const all = t.amounts.reduce((a, b) => a + b, 0) / 100;
  // The best limit: the largest one that still covers 95% of the money.
  let best = 0;
  STEPS.forEach((v, i) => t.amounts.filter((a) => a >= v * 100).reduce((a, b) => a + b, 0) / 100 >= 0.95 * all && (best = i));
  slide.value = best;
  const draw = () => {
    const least = STEPS[slide.value];
    const kept = t.amounts.filter((a) => a >= least * 100);
    const money = kept.reduce((a, b) => a + b, 0) / 100;
    const [a, b] = [kept.length / t.amounts.length, money / all];
    $('#least-now').textContent = least ? `${s}${n(least)}` : 'no limit';
    $('#least-bars').innerHTML = `<div class="minibar"><span>Questions</span><i style="width:${a * 100}%"></i><b>${n(kept.length)}</b></div><div class="minibar"><span>Money covered</span><i style="width:${b * 100}%;--c:var(--ask)"></i><b>${usd(money, s)}</b></div>`;
    says(
      $('#least-says'),
      !kept.length ? 'With this limit nothing is left to ask.' : least === 0 ? `All ${n(kept.length)} questions, ${usd(all, s)}.` : `${pct(a)} of the questions cover ${pct(b)} of the money.`,
      [Number(slide.value) === best && least ? `${s}${n(least)} is the largest limit in this list that still covers 95% of the money. It saves ${many(t.amounts.length - kept.length, 'question')}.` : b < 0.8 && kept.length ? 'That is a lot of money to leave out. Many small lines can also be one large habit.' : '', 'A limit is a decision of the audit team, not of the test. It belongs in the plan, with a reason.'],
      'The amounts of all open lines are sorted, and the lines below the limit are left out. The page starts at the largest limit that keeps 95% of the money.',
    );
  };
  slide.addEventListener('input', draw);
  draw();
}

let names = null;
const shown = {
  line: (v) => n(v),
  request: (v) => names?.R[v] ?? `request ${n(v)}`,
  supplier: (v) => names?.S[v] ?? `supplier ${n(v)}`,
  money: (v) => exact(v),
  day: (v) => (v ? new Date(v).toISOString().slice(0, 10) : ''),
  text: (v) => String(v ?? ''),
  code: (v) => v,
};

function runner(t) {
  if (t.area !== 'Invoices') return `<div class="block"><h3>Run it yourself</h3><p>This test needs the full file of 1.6 million steps, which is too large for a browser. <a href="https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1">The file is public</a>, and one command in the repository runs all eight tests on it.</p></div>`;
  return `<div class="block"><h3>Run it now, on your own computer</h3><p>Your browser loads one funding year, runs the same SQL file, and compares the result with the published one. Nothing is sent anywhere.</p>
  <div class="row" style="margin:16px 0"><label for="year">Funding year</label><select id="year">${Object.keys(t.years).length ? ['2017', '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025', '2026'].map((y) => `<option${y === '2025' ? ' selected' : ''}>${y}</option>`).join('') : ''}</select><button type="button" class="main" id="run">Run the test</button></div>
  <div id="run-out" aria-live="polite"></div></div>`;
}

async function run(t) {
  const [out, button, y] = [$('#run-out'), $('#run'), $('#year').value];
  button.disabled = true;
  out.innerHTML = '<p id="step">Starting</p><progress max="1" value="0"></progress>';
  const tell = (share, text) => {
    if (typeof text === 'string') $('#step', out).textContent = text;
    $('progress', out).value = share;
  };
  try {
    names ??= await json('/data/codes.json').catch(() => ({ R: {}, S: {} }));
    const began = performance.now();
    const con = await year(y, tell);
    const lines = rows(await con.query(`select count(*) as n from lines where year = ${y}`))[0].n;
    tell(1, `Testing ${n(lines)} lines`);
    const loadedAt = performance.now();
    await script(con, t.sql);
    const took = performance.now() - loadedAt;
    const got = rows(await con.query(`select count(*) as found, count(*) filter (status = 'stopped') as stopped, count(*) filter (status in ('explained', 'returned')) as explained, count(*) filter (status = 'cannot be checked') as unknown, count(*) filter (status = 'open') as open, coalesce(sum(at_stake) filter (status = 'open'), 0)::double as money from t_${t.id} where year = ${y}`))[0];
    const by = t.id === 'above_agreement' ? 'request, supplier, agreed::double as agreed, paid::double as paid, at_stake::double as at_stake, because' : 'line, request, supplier, received, asked::double as asked, paid::double as paid, at_stake::double as at_stake';
    const top = rows(await con.query(`select ${by} from t_${t.id} where status = 'open' and year = ${y} order by at_stake desc, 1 limit 10`));
    await con.close();
    const was = t.years[y] ?? { found: 0, stopped: 0, explained: 0, returned: 0, unknown: 0, open: 0, money: 0 };
    const same = got.found === was.found && got.stopped === was.stopped && got.explained === was.explained + was.returned && got.unknown === was.unknown && got.open === was.open && Math.abs(got.money - was.money) < 1;
    out.innerHTML = '<div class="says"></div>';
    const biggest = top[0]?.at_stake ?? 0;
    says(
      $('.says', out),
      got.found === 0 ? `Nothing found among ${n(lines)} lines of ${y}.` : got.open === 0 ? `${n(got.found)} lines found in ${y}, and none of them is open.` : `${n(got.open)} open ${got.open === 1 ? 'question' : 'questions'} in ${y}, worth ${usd(got.money)}.`,
      [
        `Your browser tested ${n(lines)} lines in ${took < 950 ? `${Math.max(1, Math.round(took / 10) * 10)} milliseconds` : `${(took / 1000).toFixed(1)} seconds`}. ${same ? 'The result is equal to the published one, to the dollar.' : `The published result is different (${n(was.open)} open, ${usd(was.money)}). Please tell me.`}`,
        got.open > 3 && biggest / got.money > 0.3 ? `The largest line alone holds ${pct(biggest / got.money)} of the amount.` : got.stopped ? `The reviewer had stopped ${n(got.stopped)} of the ${n(got.found)} lines (${pct(got.stopped / got.found)}).` : '',
      ],
      `Loading took ${((loadedAt - began) / 1000).toFixed(1)} seconds. The database is DuckDB. It runs inside this page.`,
    );
    if (top.length) {
      const kind = { line: 'line', request: 'request', supplier: 'supplier', received: 'day', asked: 'money', paid: 'money', at_stake: 'money', agreed: 'money', because: 'text' };
      const head = { line: 'Line', request: 'Request', supplier: 'Supplier', received: 'Received', asked: 'Asked', paid: 'Paid', at_stake: 'In question', agreed: 'Approved today', because: 'What the records say' };
      const cols = Object.keys(top[0]);
      out.insertAdjacentHTML('beforeend', `<div class="scroll" style="margin-top:20px"><table class="bars"><caption>The ${top.length === 1 ? 'only' : top.length} largest open ${top.length === 1 ? 'line' : 'lines'}</caption><thead><tr>${cols.map((c) => `<th${kind[c] === 'money' || kind[c] === 'line' ? ' class="r"' : ''}>${head[c]}</th>`).join('')}</tr></thead><tbody>${top.map((r) => `<tr>${cols.map((c) => `<td${kind[c] === 'money' || kind[c] === 'line' ? ' class="r"' : c === 'because' ? '' : ' class="nb"'}>${esc(shown[kind[c]](r[c]))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
    }
  } catch (e) {
    out.innerHTML = `<div class="says"><p class="main-point">The test could not run here.</p><p>${esc(e.message)}</p><p>The published result above is not touched by this. An older browser or a blocked download is the usual reason.</p></div>`;
  }
  button.disabled = false;
}

function show(t) {
  const row = (name, v) => (v ? `<div><dt>${name}</dt><dd>${esc(v)}</dd></div>` : '');
  box.innerHTML = `<h2>${esc(t.question)}</h2><div class="says" id="means"></div>${bars(t)}
  <div class="block case"><h3>The test in words</h3><dl class="facts words">${row('What could go wrong', t.risk)}${row('What should be true', t.goal)}${row('The rule', t.rule)}${row('What it cannot see', t.limit)}${row('Often a false alarm', t.false_alarms)}${row('What to ask for', t.ask_for)}${row('Fields it needs', t.needs)}${row('Auditors call it', t.auditors_call_it)}</dl></div>
  ${t.approved ? amount(t) : ''}${runner(t)}
  <div class="block"><details><summary>Read the SQL</summary><pre tabindex="0"><code>${esc(t.sql.split('\n').filter((l) => !/^-- [a-z ]+: /.test(l)).join('\n').trim())}</code></pre><p class="note"><a href="https://github.com/barata90/every-line-checked/blob/main/sql/${t.area.toLowerCase()}/${t.id}.sql">The same file on GitHub</a>, with all its versions.</p></details></div>`;
  says($('#means'), ...meaning(t));
  setAmount(t);
  $('#run')?.addEventListener('click', () => run(t));
  $('#run')?.addEventListener('pointerenter', () => engine().catch(() => {}), { once: true });
  $$('[data-test]').forEach((b) => b.toggleAttribute('aria-current', b.dataset.test === t.id));
  $('#pick').value = t.id;
}

json('/data/tests.json').then((tests) => {
  const find = (id) => tests.find((t) => t.id === id) ?? tests[0];
  const go = (id, move) => {
    history.replaceState(null, '', `#${id}`);
    show(find(id));
    if (move) box.scrollIntoView({ block: 'start' });
  };
  $$('[data-test]').forEach((b) => b.addEventListener('click', () => go(b.dataset.test, box.getBoundingClientRect().top < 0)));
  $('#pick').addEventListener('change', (e) => go(e.target.value));
  addEventListener('hashchange', () => show(find(location.hash.slice(1))));
  show(find(location.hash.slice(1)));
});
