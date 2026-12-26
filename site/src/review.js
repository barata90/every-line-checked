import { $, $$, calm, day, esc, exact, json, keep, many, month, n, onResize, pct, says, short, ticks, usd, width } from './lib/say.js';

const KEY = 'every-line-checked/review';
const CHOICES = { ask: ['Ask the question', 'ask'], leave: ['Leave it', 'stop'], data: ['More data first', 'blind'] };
const SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const box = $('#request');
let [list, now, decided] = [[], 0, keep.get(KEY, {})];

/* ---------------------------------------------------------------- what the records say about one request */

/** The twelve months of the funding year, July to June, and any other month with a payment. */
function calendar(r) {
  const paid = new Map(r.months.map(([m, a, b]) => [m, [a, b]]));
  const all = new Set(paid.keys());
  if (r.rhythm === 'monthly') for (let i = 0; i < 12; i++) all.add(`${r.year + (i > 5 ? 1 : 0)}-${String(((6 + i) % 12) + 1).padStart(2, '0')}`);
  return [...all].sort().map((m) => ({ m, paid: paid.get(m)?.[0] ?? 0, again: paid.get(m)?.[1] ?? 0 }));
}

const times = (k, m) => (Math.abs(k - Math.round(k)) < 0.03 && k < 13 ? `${month(m.m)} was paid ${Math.round(k) === 2 ? 'twice' : `${Math.round(k)} times`}.` : `${usd(m.paid)} was paid for ${month(m.m)}, ${k.toFixed(1)} times the agreed cost.`);

function meaning(r, months) {
  const worst = months.filter((m) => m.again).sort((a, b) => b.paid - a.paid)[0] ?? months[0];
  const empty = months.filter((m) => m.paid <= 0);
  const range = r.above_year > 1 ? `Above the agreed year: ${usd(r.above_year)}.` : 'The year as a whole stays within the agreement.';
  const money = `${usd(r.open_money)} was paid on ${many(r.open_lines, 'repeated line')}. ${r.per_month ? `Above the agreed cost of the month: ${usd(r.above_month)}. ` : ''}${range}`;
  const main = {
    'More was paid than agreed for the whole year': `${usd(r.paid - r.agreed)} more was paid than agreed for the whole year.`,
    'Another month was never paid': `${times(worst.paid / r.per_month, worst)} ${empty.length === 1 ? `${month(empty[0].m)} was never paid.` : `${n(empty.length)} other months were never paid.`}`,
    'The month is above the agreement, the year is not': `${usd(worst.paid)} was paid for ${month(worst.m)}. The agreement covers ${usd(r.per_month * ({ quarterly: 3, 'semi-annually': 6, annually: 12 }[r.rhythm] ?? 1))}.`,
    'The bill is not for a month': `${many(r.open_lines, 'equal line')} for ${usd(r.open_money)}. The bill is not monthly, so there is no monthly cost to compare with.`,
  }[r.pattern];
  return [main, [money, r.ask], 'The first sentence comes from the kind of question, which a fixed rule finds by comparing the month and the year with the agreement. The rule stands in sql/30_exposure.sql.'];
}

const good = (r) => r.draft?.passed && r.draft.read.verdict === 'fine';

/** The letter: the draft of the model if it passed all checks and the reading, or a fixed text. One sentence can be added by rule. */
function letter(r, months) {
  const empty = months.filter((m) => m.paid <= 0);
  const extra = r.pattern === 'Another month was never paid' ? `The records show no payment for ${empty.length === 1 ? month(empty[0].m) : many(empty.length, 'month')} of the agreed year. Please tell us which month each of these lines is for.` : '';
  const ask = (t) => (r.sender === 'S' ? t.replace("the supplier's bill", 'your bill') : t);
  const text = good(r) ? [r.draft.text.seen, r.draft.text.why, ask(r.draft.text.ask)] : [`Funding request ${r.request}, funding year ${r.year}. ${r.facts}`, 'Each service should be paid once, and the records do not show why these lines were paid again.', 'Please send us both invoices and your bill for that month.'];
  return [...text, extra].filter(Boolean).join('\n\n');
}

/* ---------------------------------------------------------------- the months */

function chart(r, months) {
  const w = width(box, 900);
  const [h, l, t, b] = [w < 560 ? 250 : 300, 52, 14, 46];
  const line = r.rhythm === 'monthly' && r.per_month ? r.per_month : 0;
  const top = Math.max(line, ...months.map((m) => m.paid)) * 1.04 || 1;
  const step = (w - l) / months.length;
  const bar = Math.min(46, step * 0.66);
  const each = step < 34 ? 2 : 1; // on a phone only every second month gets its name
  const y = (v) => t + (1 - Math.max(0, v) / top) * (h - t - b);
  const round = (v, x, wide, up) => (up ? `M${x} ${y(v[0])}V${y(v[1]) + 4}q0 -4 4 -4h${wide - 8}q4 0 4 4V${y(v[0])}z` : `M${x} ${y(v[0])}V${y(v[1])}h${wide}V${y(v[0])}z`);
  const cols = months
    .map((m, i) => {
      const x = l + i * step + (step - bar) / 2;
      const once = Math.max(0, m.paid - m.again);
      const [yy, mm] = m.m.split('-');
      const name = `${i % each ? '' : `<text x="${x + bar / 2}" y="${h - 24}" text-anchor="middle">${SHORT[mm - 1]}</text>`}${i === 0 || mm === '01' ? `<text x="${x + bar / 2}" y="${h - 5}" text-anchor="middle" font-weight="700">${yy}</text>` : ''}`;
      const gap = 2;
      const parts = m.paid > 0 ? `${once > 0 ? `<path d="${round([0, once], x, bar, !m.again)}" fill="#086b47"/>` : ''}${m.again ? `<path d="${round([once, m.paid], x, bar, true)}" fill="#de2a78" transform="translate(0 ${once > 0 ? -gap : 0})"/>` : ''}` : `<text x="${x + bar / 2}" y="${y(0) - 8}" text-anchor="middle" style="font-size:14px;fill:#7d5306">none</text>`;
      return `<g data-i="${i}"><rect x="${l + i * step}" y="${t}" width="${step}" height="${h - t - b}" fill="transparent"/>${parts}${name}</g>`;
    })
    .join('');
  return `<figure><div class="chart"><svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Paid by month. The same numbers stand in the table below.">${ticks(top).map((v) => `<path d="M${l} ${y(v)}H${w}" stroke="#bcd6c5"/><text x="${l - 9}" y="${y(v) + 5}" text-anchor="end">${short(v)}</text>`).join('')}<path d="M${l} ${y(0)}H${w}" stroke="#0d3324"/>${cols}${line ? `<path d="M${l} ${y(line)}H${w}" stroke="#0d3324" stroke-width="2" stroke-dasharray="7 5"/>` : ''}</svg><div class="tip" hidden></div></div>
  <figcaption><span class="key"><span class="tag stop">paid once</span><span class="tag ask">paid again</span>${line ? `<span class="dash">agreed: ${usd(line)} a month</span>` : ''}</span></figcaption>
  <details class="small-table"><summary>The numbers behind the bars</summary><div class="scroll"><table class="bars"><thead><tr><th>Month</th><th class="r">Paid once</th><th class="r">Paid again</th><th class="r">Together</th></tr></thead><tbody>${months.map((m) => `<tr><td>${month(m.m)}</td><td class="r">${exact(m.paid - m.again)}</td><td class="r">${exact(m.again)}</td><td class="r">${exact(m.paid)}</td></tr>`).join('')}</tbody></table></div></details></figure>`;
}

function hover(r, months) {
  const [c, tip] = [$('.chart', box), $('.tip', box)];
  $$('g[data-i]', c).forEach((g) => {
    g.addEventListener('pointerenter', () => {
      const m = months[g.dataset.i];
      tip.innerHTML = `<b>${month(m.m)}</b><br>${m.paid > 0 ? `${m.paid - m.again > 0.5 ? `paid once: ${usd(m.paid - m.again)}<br>` : ''}${m.again ? `paid again: ${usd(m.again)}<br>` : ''}together: ${usd(m.paid)}` : 'no payment'}`;
      tip.hidden = false;
      const [a, z] = [g.getBoundingClientRect(), c.getBoundingClientRect()];
      tip.style.left = `${Math.max(0, Math.min(z.width - tip.offsetWidth, a.left - z.left + a.width / 2 - tip.offsetWidth / 2))}px`;
      tip.style.top = '6px';
    });
    g.addEventListener('pointerleave', () => (tip.hidden = true));
  });
}

/* ---------------------------------------------------------------- the desk */

const chosen = (r) => decided[r.request];
const shown = () => {
  const v = $('#show').value;
  return list.filter((r) => v === 'all' || (v === 'open' ? !chosen(r) : r.pattern === v));
};

function queue() {
  const rows = shown();
  $('#queue').innerHTML = rows.length
    ? rows.map((r) => `<li><button type="button" data-go="${r.rank - 1}"${r.rank - 1 === now ? ' aria-current="true"' : ''}><span class="mark ${chosen(r)?.what ?? ''}" title="${chosen(r) ? CHOICES[chosen(r).what][0] : 'Not decided'}"></span><span>${r.request}<small>${esc(r.state)}, ${r.year}</small></span><b class="num">${usd(r.open_money)}</b></button></li>`).join('')
    : '<li class="note">Nothing left in this group.</li>';
  $('#go').innerHTML = list.map((r) => `<option value="${r.rank - 1}"${r.rank - 1 === now ? ' selected' : ''}>${r.rank}. ${r.request}, ${usd(r.open_money)}${chosen(r) ? `, ${CHOICES[chosen(r).what][0].toLowerCase()}` : ''}</option>`).join('');
}

function summary() {
  const done = list.filter(chosen);
  const sum = (rows) => rows.reduce((a, r) => a + r.open_money, 0);
  const by = (k) => done.filter((r) => chosen(r).what === k);
  const [ask, leave, data] = [by('ask'), by('leave'), by('data')];
  const suppliers = new Set(ask.map((r) => r.supplier)).size;
  const total = sum(list);
  const next = list.find((r) => !chosen(r));
  const parts = [ask.length && `${many(ask.length, 'letter')} to ${many(suppliers, 'supplier')} about ${usd(sum(ask))}`, leave.length && `${many(leave.length, 'request')} to leave`, data.length && `${many(data.length, 'request')} waiting for more data`].filter(Boolean);
  const same = next && list.filter((r) => r.supplier === next.supplier && !chosen(r)).length;
  const three = [...list.reduce((a, r) => a.set(r.supplier, (a.get(r.supplier) ?? 0) + r.open_money), new Map())].sort((a, b) => b[1] - a[1])[0];
  says(
    $('#sum'),
    !done.length ? `Nothing is decided yet. The first three requests hold ${pct(sum(list.slice(0, 3)) / total)} of the money on this page.` : done.length === list.length ? `All ${n(list.length)} requests are decided.` : `${n(done.length)} of ${n(list.length)} decided. That is ${pct(sum(done) / total)} of the money.`,
    [
      parts.length ? `So far: ${parts.join(', ')}.` : `One supplier, ${three[0]}, holds ${usd(three[1])} of ${usd(total)}. Start there.`,
      next && done.length ? (same > 1 ? `The next open request belongs to supplier ${next.supplier}, which has ${same} open requests here. One letter can hold all of them.` : `The largest open request is ${next.request} with ${usd(next.open_money)}.`) : '',
      done.length === list.length ? 'Download the decisions, and give them to the person who signs the letters.' : '',
    ],
    'The text counts your decisions and adds up the amounts. It is written again after every click.',
  );
  $('#save').disabled = !done.length;
}

function decide(what) {
  const r = list[now];
  const note = $('#note').value.trim();
  if (what === 'leave' && !note) {
    $('#note-help').textContent = 'Please write one line about why you leave it. The next reader needs the reason.';
    $('#note').focus();
    return;
  }
  decided[r.request] = { what, note, letter: $('#letter').value, at: new Date().toISOString() };
  const kept = keep.set(KEY, decided);
  const next = list.find((x, i) => i > now && !chosen(x)) ?? list.find((x) => !chosen(x));
  if (next) now = next.rank - 1;
  show(true);
  if (!kept) $('#note-help').textContent = 'This browser does not keep notes, so download your decisions before you close the page.';
}

function show(move) {
  const r = list[now];
  const months = calendar(r);
  const old = chosen(r);
  const row = (a, b) => `<div><dt>${a}</dt><dd>${b}</dd></div>`;
  box.innerHTML = `<header class="req-head"><h2>${r.request}</h2><p>${esc(r.state)}, funding year ${r.year}. Supplier <span class="nb">${r.supplier}</span>, customer <span class="nb">${r.customer}</span>. Number ${r.rank} of 50.</p></header>
  <div class="says" id="means"></div>
  ${chart(r, months)}
  <div class="case"><dl class="facts">${row('Kind of service', esc(r.service ?? 'not given'))}${row('How often it is billed', esc(r.rhythm))}${row('Agreed for the year', exact(r.agreed))}${row('Paid for the year', exact(r.paid))}${row('Repeated lines', `${n(r.open_lines)} on ${many(r.invoices, 'invoice')}, ${exact(r.open_money)}`)}${row('The repeated lines arrived', r.first_received === r.last_received ? `on ${day(r.last_received)}` : `from ${day(r.first_received)} to ${day(r.last_received)}`)}${row('Stopped by the reviewer', r.stopped ? `${many(r.stopped, 'other repeat')} of this request` : 'no repeat of this request')}</dl></div>
  <div class="block"><h3><label for="letter">The letter</label></h3><p class="note" style="max-width:none">To ${r.sender === 'S' ? 'the supplier' : 'the customer'}. ${good(r) ? 'The text is a first draft of a small language model. Every number in it was compared with the records.' : `The draft of the language model was rejected when it was read: ${esc(r.draft?.read.reason ?? 'it did not pass the checks.')} So this is the standard letter.`} Change whatever you like.</p><textarea id="letter" rows="11" spellcheck="true"></textarea><button type="button" class="plain" id="restore" style="justify-self:start">Go back to the first draft</button></div>
  <div class="block"><h3>Your decision</h3><label for="note">Note for the next reader</label><input type="text" id="note" maxlength="300" placeholder="One line is enough"><p class="note asktext" id="note-help" role="status"></p>
  <div class="row">${Object.entries(CHOICES).map(([k, [name]], i) => `<button type="button" data-what="${k}" class="${old?.what === k ? 'main' : ''}">${name}<kbd>${i + 1}</kbd></button>`).join('')}</div>
  <div class="row"><button type="button" class="plain" id="prev"${now ? '' : ' disabled'}>Previous</button><button type="button" class="plain" id="next"${now < list.length - 1 ? '' : ' disabled'}>Next</button><span class="note keys">On a keyboard: 1, 2 and 3 decide, the arrow keys move.</span></div></div>`;
  says($('#means'), ...meaning(r, months));
  $('#letter').value = old?.letter ?? letter(r, months);
  $('#note').value = old?.note ?? '';
  $('#restore').addEventListener('click', () => ($('#letter').value = letter(r, months)));
  $$('[data-what]').forEach((b) => b.addEventListener('click', () => decide(b.dataset.what)));
  $('#prev').addEventListener('click', () => go(now - 1));
  $('#next').addEventListener('click', () => go(now + 1));
  hover(r, months);
  queue();
  summary();
  if (move) {
    if (box.getBoundingClientRect().top < 0) box.scrollIntoView({ block: 'start', behavior: calm() ? 'auto' : 'smooth' });
    const item = $('#queue [aria-current]');
    if (item) $('#queue').scrollTop = Math.max(0, item.offsetTop - $('#queue').offsetTop - 120);
  }
}

function go(i) {
  if (i < 0 || i >= list.length) return;
  now = i;
  history.replaceState(null, '', `#${list[i].request}`);
  show(true);
}

/** A cell that starts with = + - or @ would run as a formula in a spreadsheet, so it gets an apostrophe. */
const cell = (v) => {
  const t = String(v ?? '');
  return `"${(/^[=+\-@\t]/.test(t) && !/^-?[\d.]+$/.test(t) ? `'${t}` : t).replaceAll('"', '""')}"`;
};

function save() {
  const head = ['rank', 'request', 'supplier', 'customer', 'state', 'funding year', 'repeated lines', 'amount', 'above the agreed month', 'above the agreed year', 'kind of question', 'decision', 'note', 'decided at', 'letter'];
  const rows = list.filter(chosen).map((r) => {
    const d = chosen(r);
    return [r.rank, r.request, r.supplier, r.customer, r.state, r.year, r.open_lines, r.open_money.toFixed(2), r.above_month.toFixed(2), r.above_year.toFixed(2), r.pattern, CHOICES[d.what][0], d.note, d.at, d.what === 'ask' ? d.letter : ''];
  });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + [head, ...rows].map((r) => r.map(cell).join(',')).join('\r\n')], { type: 'text/csv' }));
  a.download = 'review-decisions.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

json('/data/review.json').then((data) => {
  list = data;
  const groups = [...new Set(list.map((r) => r.pattern))];
  $('#show').innerHTML = `<option value="all">All 50 requests</option><option value="open">Not decided yet</option>${groups.map((g) => `<option>${esc(g)}</option>`).join('')}`;
  $('#show').addEventListener('change', () => {
    const rows = shown();
    if (rows.length && !rows.some((r) => r.rank - 1 === now)) go(rows[0].rank - 1);
    else queue();
  });
  $('#queue').addEventListener('click', (e) => {
    const b = e.target.closest('[data-go]');
    if (b) go(Number(b.dataset.go));
  });
  $('#go').addEventListener('change', (e) => go(Number(e.target.value)));
  $('#save').addEventListener('click', save);
  $('#reset').addEventListener('click', () => {
    if ($('#reset').dataset.sure) {
      decided = {};
      keep.set(KEY, decided);
      delete $('#reset').dataset.sure;
      $('#reset').textContent = 'Start again';
      return go(0);
    }
    $('#reset').dataset.sure = 'yes';
    $('#reset').textContent = 'Click once more to delete all decisions';
    setTimeout(() => {
      delete $('#reset').dataset.sure;
      $('#reset').textContent = 'Start again';
    }, 4000);
  });
  addEventListener('keydown', (e) => {
    if (e.target.matches('input, textarea, select') || e.metaKey || e.ctrlKey || e.altKey) return;
    if (['1', '2', '3'].includes(e.key)) decide(Object.keys(CHOICES)[e.key - 1]);
    else if (e.key === 'ArrowRight') go(now + 1);
    else if (e.key === 'ArrowLeft') go(now - 1);
    else return;
    e.preventDefault();
  });
  onResize(() => {
    const [text, note] = [$('#letter').value, $('#note').value];
    show(false);
    [$('#letter').value, $('#note').value] = [text, note];
  });
  const at = list.findIndex((r) => `#${r.request}` === location.hash);
  now = at >= 0 ? at : Math.max(0, list.findIndex((r) => !chosen(r)));
  show(false);
});
