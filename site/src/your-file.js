import { $, $$, calm, esc, json, many, n, one, pct, says } from './lib/say.js';
import { engine, rows } from './lib/engine.js';

const FIELDS = [
  ['supplier', 'Supplier', /supplier|vendor|payee|beneficiar|creditor|pemasok|rekanan|penerima|fournisseur|lieferant|proveedor|merchant/i],
  ['number', 'Invoice number', /(invoice|inv|bill|document|doc|voucher|faktur|kwitansi).{0,12}(no|num|nr|#|id|nomor)|(no|nomor|number).{0,6}(invoice|faktur|dokumen)|reference|^ref/i],
  ['day', 'Date', /(invoice|bill|document|doc|posting).{0,8}(date|day)|date|tanggal|tgl|datum|fecha/i],
  ['amount', 'Amount', /amount|gross|net|total|value|jumlah|nilai|betrag|montant|importe/i],
  ['entered_by', 'Entered by', /(enter|creat|input|prepar|record|post|maker|request|dibuat).{0,8}(by|user|name|oleh)?|^user/i],
  ['approved_by', 'Approved by', /approv|authori[sz]|releas|checker|setuju|verif/i],
  ['entity', 'Country or company', /country|entity|company|opco|branch|subsidiary|business.?unit|region|negara|cabang|unit/i],
];
const NOT = { amount: /tax|vat|curr|by|date|rate|no\b/i, supplier: /(no|num|id|code|date)$/i, number: /date|by|supplier|vendor/i, entered_by: /date|time|amount|number/i, approved_by: /date|time|amount/i, day: /by$|due/i, entity: /amount|date/i };
const WORDS = { strong: ['Look at these first', 'ask'], weak: ['Can be fine', 'blind'], hint: ['Only a hint', 'known'] };
const HARD = { another_amount: 'Second copy with another amount', swapped_digits: 'Two digits changed places', parts_on_different_days: 'Parts on different days' };
const MOST = 60e6;
const quote = (c) => `"${c.replaceAll('"', '""')}"`;
let [setup, file, map, how, found, open] = [null, null, {}, null, [], 'repeated_invoice'];

/* ---------------------------------------------------------------- reading a file */

const status = (t, share) => ($('#state').innerHTML = t ? `<p>${esc(t)}</p>${share === undefined ? '' : `<progress max="1"${share ? ` value="${share}"` : ''}></progress>`}` : '');

/** Text in the usual encodings. A file from an old system is often not UTF-8. */
function decode(buffer) {
  const b = new Uint8Array(buffer);
  if (b[0] === 0xff && b[1] === 0xfe) return new TextDecoder('utf-16le').decode(b);
  if (b[0] === 0xfe && b[1] === 0xff) return new TextDecoder('utf-16be').decode(b);
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(b);
  } catch {
    return new TextDecoder('windows-1252').decode(b);
  }
}

const excel = (buffer, sheet) =>
  new Promise((ok, no) => {
    const w = new Worker('/js/xlsx-worker.js', { type: 'module' });
    w.onmessage = ({ data }) => (w.terminate(), data.error ? no(new Error(data.error)) : ok(data));
    w.onerror = () => (w.terminate(), no(new Error('The Excel file could not be read.')));
    w.postMessage({ buffer, sheet });
  });

async function take(source, sample = false) {
  try {
    $('#work').hidden = true;
    let [text, name, sheets] = [source.text, source.name, null];
    if (source.file) {
      if (source.file.size > MOST) throw new Error('This file is larger than 60 MB. Please take one year, or one company.');
      status(`Reading ${source.file.name}`, 0);
      name = source.file.name;
      const buffer = await source.file.arrayBuffer();
      if (/\.xls[xm]?$/i.test(name)) ({ text, sheets } = await excel(buffer, source.sheet ?? 0));
      else text = decode(buffer);
    }
    if (!text?.trim()) throw new Error('There is nothing in this file.');
    status('Loading the database into this page', 0);
    const db = await engine((share, t) => status(t, share));
    const con = await db.connect();
    await db.registerFileText('given.csv', text);
    await con.query(`create or replace table raw as select * from read_csv('given.csv', all_varchar = true, header = true, null_padding = true, ignore_errors = true, sample_size = -1)`);
    await db.dropFile('given.csv').catch(() => {});
    const columns = rows(await con.query('describe raw')).map((r) => r.column_name);
    const lines = rows(await con.query('select count(*) as n from raw'))[0].n;
    if (columns.length < 2) throw new Error('Only one column was found. The first line should hold the names of the columns.');
    if (!lines) throw new Error('The file has names of columns, but no lines.');
    const first = rows(await con.query('select * from raw limit 200'));
    await con.close();
    file = { name, columns, lines, first, sample, sheets, source };
    map = guess(columns, first);
    how = await looks();
    choose();
    status('');
    $('#work').hidden = false;
    await test();
    if (!sample) $('#work').scrollIntoView({ block: 'start', behavior: calm() ? 'auto' : 'smooth' });
  } catch (e) {
    status('');
    $('#state').innerHTML = `<div class="says"><p class="main-point">This did not work.</p><p>${esc(e.message)}</p></div>`;
  }
}

/** Which column holds what? First by its name, then by what stands in it. A person can change every choice. */
function guess(columns, first) {
  const [out, used] = [{}, new Set()];
  for (const [id, , name] of FIELDS) {
    const c = columns.filter((c) => !used.has(c) && name.test(c) && !NOT[id]?.test(c));
    const best = id === 'day' ? (c.find((x) => /invoice|bill|doc/i.test(x)) ?? c[0]) : c[0];
    if (best) used.add((out[id] = best));
  }
  const share = (c, r) => first.filter((x) => r.test(String(x[c] ?? '').trim())).length / first.length;
  if (!out.day) out.day = columns.find((c) => !used.has(c) && share(c, /^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}/) > 0.7);
  if (!out.amount) out.amount = columns.find((c) => !used.has(c) && c !== out.day && share(c, /^[^\w]*\(?-?[\d.,]+\)?$/) > 0.8 && share(c, /[.,]\d{2}$/) > 0.3);
  return out;
}

/** 03/04 can be the third of April or the fourth of March. The file usually tells which one it is. */
async function looks() {
  const con = await (await engine()).connect();
  const out = { days: 'day first', sure: true, amounts: '1,234.56', weekend: how?.weekend ?? 'Saturday and Sunday', limit: how?.limit ?? 10000, today: new Date().toISOString().slice(0, 10) };
  if (map.day) {
    const [r] = rows(await con.query(`with p as (select regexp_extract(trim(${quote(map.day)}), '^(\\d{1,2})[/.-](\\d{1,2})[/.-]\\d{2,4}', ['a', 'b']) as x from raw) select max(try_cast(x.a as int)) as a, max(try_cast(x.b as int)) as b from p`));
    if (r.b > 12) out.days = 'month first';
    else if (r.a !== null && r.a <= 12) out.sure = false;
  }
  if (map.amount) {
    const c = `trim(${quote(map.amount)})`;
    const [r] = rows(await con.query(`select count(*) filter (regexp_matches(${c}, ',\\d{1,2}[^0-9]*$')) as comma, count(*) filter (regexp_matches(${c}, '\\.\\d{1,2}[^0-9]*$')) as point, count(*) filter (regexp_matches(${c}, '\\.\\d{3}[^0-9,]*$')) as groups from raw`));
    if (r.comma > r.point || (!r.comma && !r.point && r.groups > 0)) out.amounts = '1.234,56';
  }
  await con.close();
  return out;
}

/* ---------------------------------------------------------------- the choices of the person */

function choose() {
  const option = (v, on) => `<option value="${esc(v)}"${on ? ' selected' : ''}>${esc(v)}</option>`;
  $('#file-name').textContent = file.sample ? 'The invented sample' : (file.name ?? 'Your cells');
  $('#fields').innerHTML = FIELDS.map(([id, name]) => `<div><label for="f-${id}">${name}</label><select id="f-${id}" data-field="${id}"><option value="">not in this file</option>${file.columns.map((c) => option(c, map[id] === c)).join('')}</select></div>`).join('');
  $('#settings').innerHTML = `${file.sheets?.length > 1 ? `<div><label for="s-sheet">Sheet</label><select id="s-sheet">${file.sheets.map((s, i) => `<option value="${i}"${i === (file.source.sheet ?? 0) ? ' selected' : ''}>${esc(s)}</option>`).join('')}</select></div>` : ''}
    <div><label for="s-limit">Approval limit</label><input type="number" id="s-limit" min="1" value="${how.limit}"></div>
    <div><label for="s-days">Dates are written</label><select id="s-days">${Object.keys(setup.days).map((k) => option(k, how.days === k)).join('')}</select></div>
    <div><label for="s-amounts">Amounts look like</label><select id="s-amounts">${Object.keys(setup.amounts).map((k) => option(k, how.amounts === k)).join('')}</select></div>
    <div><label for="s-weekend">Weekend</label><select id="s-weekend">${Object.keys(setup.weekends).map((k) => option(k, how.weekend === k)).join('')}</select></div>`;
  $$('[data-field]').forEach((s) => (s.onchange = () => ((map[s.dataset.field] = s.value || undefined), again())));
  for (const [id, key] of [['s-days', 'days'], ['s-amounts', 'amounts'], ['s-weekend', 'weekend']]) $(`#${id}`).onchange = (e) => ((how[key] = e.target.value), key === 'days' && (how.sure = true), again());
  $('#s-limit').oninput = (e) => Number(e.target.value) > 0 && ((how.limit = Number(e.target.value)), again());
  if ($('#s-sheet')) $('#s-sheet').onchange = (e) => take({ ...file.source, sheet: Number(e.target.value) });
}

let wait = 0;
const again = () => (clearTimeout(wait), (wait = setTimeout(test, 250)));

/** The SQL that gives the columns of this file the names that the tests use. Nobody else sees the names. */
function prepare() {
  let t = setup.lines;
  for (const [id] of FIELDS) t = t.replaceAll(`{${id}}`, () => (map[id] ? quote(map[id]) : 'null::varchar'));
  const [a, b] = setup.weekends[how.weekend];
  for (const [k, v] of Object.entries({ day_formats: setup.days[how.days], amount_text: setup.amounts[how.amounts], limit: how.limit, today: how.today, weekend_1: a, weekend_2: b })) t = t.replaceAll(`{${k}}`, () => v);
  return t;
}

/* ---------------------------------------------------------------- the tests */

let turn = 0;
async function test() {
  const mine = ++turn;
  const con = await (await engine()).connect();
  try {
    for (const q of prepare().split(/;\s*(?:\n|$)/)) if (q.replace(/--.*$/gm, '').trim()) await con.query(q);
    const [all] = rows(await con.query('select count(*) as lines, count(amount) as amounts, count(day) as days, coalesce(sum(amount), 0)::double as money, min(day)::varchar as first, max(day)::varchar as last, count(distinct supplier) as suppliers from lines'));
    const out = [];
    for (const t of setup.tests) {
      const missing = t.needs.split(', ').filter((f) => f !== 'limit' && !map[f]);
      if (missing.length) {
        out.push({ ...t, missing });
        continue;
      }
      await con.query(`create or replace temp table hits as ${t.sql.replace(/^--.*$/gm, '').trim().replace(/;$/, '')}`);
      if (t.id === 'first_digits') out.push({ ...t, digits: rows(await con.query('select * from hits')), lines: 0, money: 0 });
      else {
        const [r] = rows(await con.query('select count(*) as n, coalesce(sum(amount), 0)::double as money from hits'));
        const at = rows(await con.query('select h.line, h.because, r.* from hits h join (select *, row_number() over () as line from raw) r using (line) order by abs(coalesce(h.amount, 0)) desc, h.line limit 40'));
        const every = rows(await con.query('select line from hits order by 1')).map((x) => x.line);
        out.push({ ...t, lines: r.n, money: r.money, rows: at, every });
      }
    }
    const [near] = map.amount ? rows(await con.query('select count(*) filter (amount < approval_limit and amount >= 0.95 * approval_limit) as below, count(*) filter (amount >= approval_limit and amount < 1.05 * approval_limit) as above from lines, settings')) : [{ below: 0, above: 0 }];
    const strong = new Set(out.filter((t) => t.strength === 'strong').flatMap((t) => t.every ?? []));
    let where = [];
    if (map.entity && strong.size) where = rows(await con.query(`select entity, count(*) as n, count(*) filter (line in (${[...strong].join(',')})) as hits from lines where entity is not null group by 1 having count(*) >= 5 order by hits desc, n desc limit 12`));
    const money = strong.size ? rows(await con.query(`select coalesce(sum(amount), 0)::double as v from lines where line in (${[...strong].join(',')})`))[0].v : 0;
    if (mine !== turn) return;
    found = { all, tests: out, near, strong, where, money };
    show();
  } catch (e) {
    if (mine === turn) says($('#total'), 'These choices do not fit together.', [e.message.split('\n')[0]]);
  } finally {
    await con.close();
  }
}

/* ---------------------------------------------------------------- what it means */

const EXPECTED = [0.301, 0.176, 0.125, 0.097, 0.079, 0.067, 0.058, 0.051, 0.046];
function digits(t) {
  const sum = t.digits.reduce((a, d) => a + d.n, 0);
  const seen = EXPECTED.map((_, i) => (t.digits.find((d) => d.digit === i + 1)?.n ?? 0) / (sum || 1));
  const apart = seen.reduce((a, v, i) => a + Math.abs(v - EXPECTED[i]), 0) / 9;
  const most = seen.map((v, i) => [v - EXPECTED[i], i + 1]).sort((a, b) => b[0] - a[0])[0];
  return { sum, seen, apart, most };
}

function meaning(t) {
  if (t.missing) return [`This test needs ${t.missing.map((f) => FIELDS.find((x) => x[0] === f)[1].toLowerCase()).join(' and ')}.`, ['Choose the column above, or leave the test out.']];
  const share = t.lines / found.all.lines;
  if (t.id === 'first_digits') {
    const d = digits(t);
    if (d.sum < 500) return ['There are too few amounts for this test.', [`It needs 500, and this file has ${n(d.sum)}.`]];
    return [
      d.apart < 0.015 ? 'The first digits look natural.' : `Amounts that begin with ${d.most[1]} are more frequent than usual.`,
      [d.apart < 0.015 ? 'This is no proof that everything is right. It only says that the list as a whole looks like other lists.' : `${pct(d.seen[d.most[1] - 1])} instead of ${pct(EXPECTED[d.most[1] - 1])}. Fixed prices, rents and limits cause this too, so look at those lines before you draw a conclusion.`],
      `The text compares the nine shares with the usual ones. The average gap is ${(d.apart * 100).toFixed(1)} points, and more than 1.5 points counts as unusual (M. Nigrini, Benford's Law, 2012).`,
    ];
  }
  if (t.id === 'below_limit') {
    const { below, above } = found.near;
    const crowd = below >= 10 && below >= 2 * Math.max(1, above);
    return [crowd ? `Amounts crowd just below ${n(how.limit)}: ${n(below)} below, ${n(above)} above.` : `No crowd below ${n(how.limit)}: ${n(below)} below, ${n(above)} above.`, [crowd ? 'Without a reason to stay below the limit, both sides would be about equal. Look at who entered the lines.' : 'Both sides are about equal, so the single lines mean nothing.', t.lines ? `These ${n(t.lines)} lines hold ${n(t.money)}.` : ''], 'The text compares the lines within 5% below the limit with the lines within 5% above it.'];
  }
  if (!t.lines) return ['Nothing found.', [t.strength === 'strong' ? 'Keep the test switched on. It costs nothing.' : '']];
  const top = t.rows[0];
  const big = map.amount && t.money > 0 ? Math.abs(found.top?.[t.id] ?? 0) / t.money : 0;
  return [
    `${many(t.lines, 'line')}${map.amount && t.money ? `, together ${n(t.money)}` : ''}.`,
    [`${share > 0.2 ? `That is ${pct(share)} of the whole file, so this test does not fit this file well. ` : ''}Ask for ${t.ask_for[0].toLowerCase()}${t.ask_for.slice(1)}`, t.strength === 'strong' ? '' : t.limit, big > 0.4 && t.lines > 2 ? `Line ${n(top.line)} alone holds ${pct(big)} of it.` : ''],
  ];
}

const listing = (words) => words.join(', ').replace(/, ([^,]*)$/, ' and $1');

function total() {
  const { all, tests, strong, where, money } = found;
  const hit = tests.filter((t) => t.strength === 'strong' && t.lines);
  const unread = [map.amount && all.lines - all.amounts, map.day && all.lines - all.days];
  const worst = where.length > 1 ? where.map((w) => ({ ...w, more: w.hits / strong.size - w.n / all.lines })).sort((a, b) => b.more - a.more)[0] : null;
  says(
    $('#total'),
    strong.size ? `Start with ${many(strong.size, 'line')} of ${n(all.lines)}${money ? `. ${strong.size > 1 ? 'Together they hold' : 'It holds'} ${n(money)}` : ''}.` : `Nothing in ${many(all.lines, 'line')} asks for a closer look at once.`,
    [
      hit.length ? `${listing(hit.map((t) => `${n(t.lines)} for “${t.name.toLowerCase()}”`))}.` : 'The weak tests and the hints below can still be worth a minute.',
      worst && worst.more > 0.08 && worst.hits > 4 ? `${worst.entity} has ${pct(worst.hits / strong.size)} of these lines, but only ${pct(worst.n / all.lines)} of the file.` : '',
      !how.sure ? 'The dates in this file can be read in two ways. They were read with the day first. Change it above if that is wrong.' : '',
      unread[0] > all.lines * 0.05 ? `${n(unread[0])} amounts could not be read. Check how amounts are written.` : unread[1] > all.lines * 0.05 ? `${n(unread[1])} dates could not be read. Check how dates are written.` : '',
    ],
    'A line counts once, even if several tests point at it. Only the four strong tests count here. A line on this list is a question, and never a proof.',
  );
  $('#where').innerHTML = where.length > 1 ? `<h3 style="margin-bottom:16px">Where are they?</h3><div class="stack">${where.map((w) => `<div class="minibar"><span>${esc(w.entity)}</span><i style="width:${Math.max(0.5, (w.hits / where[0].hits) * 100)}%;--c:var(--ask)"></i><b>${n(w.hits)}</b></div>`).join('')}</div><p class="note" style="margin-top:14px">Lines to look at first, from the four strong tests.</p>` : '';
}

function detail() {
  const t = found.tests.find((x) => x.id === open);
  const shown = [...new Set(FIELDS.map(([id]) => map[id]).filter(Boolean))];
  const right = new Set([map.amount]);
  $('#one').innerHTML = `<h2>${esc(t.question)}</h2><div class="says" id="one-says"></div>
    ${t.digits && digits(t).sum >= 500 ? `<div class="stack">${digits(t).seen.map((v, i) => `<div class="minibar"><span>begins with ${i + 1}</span><i style="width:${v * 250}%;--c:${v - EXPECTED[i] > 0.03 ? 'var(--ask)' : 'var(--stop)'}"></i><b>${pct(v)}, usually ${pct(EXPECTED[i])}</b></div>`).join('')}</div>` : ''}
    ${t.lines ? `<div class="scroll" tabindex="0"><table class="bars"><caption>${t.lines > t.rows.length ? `The ${t.rows.length} largest of ${n(t.lines)} lines` : many(t.lines, 'line')}</caption><thead><tr><th class="r">Line</th>${shown.map((c) => `<th${right.has(c) ? ' class="r"' : ''}>${esc(c)}</th>`).join('')}<th>Why</th></tr></thead><tbody>${t.rows.map((r) => `<tr><td class="r">${n(r.line)}</td>${shown.map((c) => `<td class="${right.has(c) ? 'r' : 'nb'}">${esc(r[c] ?? '')}</td>`).join('')}<td style="min-width:260px">${esc(r.because)}</td></tr>`).join('')}</tbody></table></div>` : ''}
    <div class="case"><dl class="facts words"><div><dt>The rule</dt><dd>${esc(t.rule)}</dd></div><div><dt>What it cannot see</dt><dd>${esc(t.limit)}</dd></div><div><dt>What to ask for</dt><dd>${esc(t.ask_for)}</dd></div><div><dt>Auditors call it</dt><dd>${esc(t.auditors_call_it)}</dd></div></dl></div>
    <details><summary>Read the SQL</summary><pre tabindex="0"><code>${esc(t.sql.split('\n').filter((l) => !/^-- [a-z ]+: /.test(l)).join('\n').trim())}</code></pre></details>`;
  says($('#one-says'), ...meaning(t));
}

function planted() {
  const box = $('#planted');
  box.hidden = !file.sample;
  if (!file.sample) return;
  const any = new Set(found.tests.filter((t) => t.strength !== 'hint').flatMap((t) => t.every ?? []));
  const list = Object.entries(setup.planted).map(([id, lines]) => {
    const t = found.tests.find((x) => x.id === id);
    const hits = t ? new Set(t.every ?? []) : any;
    const got = lines.filter((l) => hits.has(l)).length;
    return { name: t?.name ?? HARD[id], hard: !t, all: lines.length, got, other: t ? hits.size - got : 0 };
  });
  const [all, got] = [list.reduce((a, x) => a + x.all, 0), list.reduce((a, x) => a + x.got, 0)];
  says($('#planted-says'), `${n(got)} of ${n(all)} planted problems were found.`, [
    `The last three kinds are hard on purpose. No test here was made for them, and ${n(list.filter((x) => x.hard).reduce((a, x) => a + x.all - x.got, 0))} of ${n(list.filter((x) => x.hard).reduce((a, x) => a + x.all, 0))} such lines stay hidden. Knowing the limits is part of the result.`,
    `The tests also point at ${n(list.reduce((a, x) => a + x.other, 0))} lines that are fine. That is the price of looking at everything, and the reason why a person decides.`,
  ], 'A program wrote this file and kept a list of the lines that it had spoiled. The page compares that list with what the tests found.');
  $('#planted tbody').innerHTML = list.map((x) => `<tr><td>${esc(x.name)}</td><td class="r">${n(x.all)}</td><td class="r">${n(x.got)}</td><td class="r">${n(x.other)}</td></tr>`).join('');
}

function show() {
  found.top = Object.fromEntries(found.tests.filter((t) => t.rows?.length && map.amount).map((t) => [t.id, Number(String(t.rows[0][map.amount] ?? '').replace(how.amounts === '1.234,56' ? /\./g : /,/g, '').replace(',', '.').replace(/[^\d.]/g, '')) || 0]));
  total();
  $('#list').innerHTML = Object.entries(WORDS)
    .map(([k, [name, colour]]) => `<li><h4 class="tag ${colour}">${name}</h4></li>${found.tests.filter((t) => t.strength === k).map((t) => `<li><button type="button" data-open="${t.id}"${t.id === open ? ' aria-current="true"' : ''}><span>${esc(t.name)}</span><b class="num">${t.missing ? 'not possible' : t.id === 'first_digits' ? '' : n(t.lines)}</b></button></li>`).join('')}`)
    .join('');
  $('#pick-test').innerHTML = found.tests.map((t) => `<option value="${t.id}"${t.id === open ? ' selected' : ''}>${esc(t.name)}${t.missing ? '' : `: ${n(t.lines)}`}</option>`).join('');
  detail();
  planted();
}

function go(id) {
  open = id;
  $$('[data-open]').forEach((b) => b.toggleAttribute('aria-current', b.dataset.open === id));
  $('#pick-test').value = id;
  detail();
  if ($('#one').getBoundingClientRect().top < 0) $('#one').scrollIntoView({ block: 'start' });
}

/* ---------------------------------------------------------------- take it with you */

function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
const cell = (v) => {
  const t = String(v ?? '');
  return `"${(/^[=+\-@\t]/.test(t) && !/^-?[\d.,]+$/.test(t) ? `'${t}` : t).replaceAll('"', '""')}"`;
};

async function lines() {
  const why = new Map();
  for (const t of found.tests) if (t.strength !== 'hint') for (const l of t.every ?? []) why.set(l, [...(why.get(l) ?? []), t.name]);
  const con = await (await engine()).connect();
  const all = rows(await con.query(`select * from (select row_number() over () as "file line", * from raw) where "file line" in (${[...why.keys(), 0].join(',')})`));
  await con.close();
  download('lines-to-look-at.csv', '\ufeff' + [['line', ...file.columns, 'tests'], ...all.map((r) => [r['file line'], ...file.columns.map((c) => r[c]), why.get(r['file line']).join('; ')])].map((r) => r.map(cell).join(',')).join('\r\n'), 'text/csv');
}

const sql = () => download('twelve-tests.sql', `-- The twelve tests of the page "Your own file", ready for this file. They run in DuckDB.\n-- First: create table raw as select * from read_csv('your-file.csv', all_varchar = true);\n\n${prepare().replace(/^--.*\n/gm, '')}\n${setup.tests.map((t) => t.sql.trim() + ';').join('\n\n')}\n`, 'text/plain');

/* ---------------------------------------------------------------- start */

json('/data/your-file.json').then((data) => {
  setup = data;
  const drop = $('#drop');
  $('#file').addEventListener('change', (e) => e.target.files[0] && take({ file: e.target.files[0] }));
  for (const k of ['dragenter', 'dragover']) drop.addEventListener(k, (e) => (e.preventDefault(), drop.classList.add('over')));
  for (const k of ['dragleave', 'drop']) drop.addEventListener(k, (e) => (e.preventDefault(), drop.classList.remove('over')));
  drop.addEventListener('drop', (e) => e.dataTransfer.files[0] && take({ file: e.dataTransfer.files[0] }));
  $('#sample').addEventListener('click', async () => take({ text: await (await fetch('/sample/invented-payments.csv')).text(), name: 'invented-payments.csv' }, true));
  $('#use-cells').addEventListener('click', () => ($('#cells').value.trim() ? take({ text: $('#cells').value, name: 'Your cells' }) : $('#cells').focus()));
  $('#list').addEventListener('click', (e) => e.target.closest('[data-open]') && go(e.target.closest('[data-open]').dataset.open));
  $('#pick-test').addEventListener('change', (e) => go(e.target.value));
  $('#get-lines').addEventListener('click', lines);
  $('#get-sql').addEventListener('click', sql);
});
