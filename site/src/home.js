import { $, $$, calm, day, days, esc, exact, fewest, json, many, month, n, onResize, pct, says, usd, width } from './lib/say.js';
import { at, HEX, lineAt, Sheet } from './lib/paper.js';

const NAMES = ['no question', 'refused or reduced by the reviewer', 'repeated, a record explains it', 'repeated, cannot be checked', 'a question to ask'];

/* ---------------------------------------------------------------- the sheet with every line */

async function wall() {
  const [box, text, lens] = [$('#sheet'), $('#wall-says'), $('#lens')];
  const canvas = $('canvas', box);
  const buttons = $$('[data-do]');
  let packed, dates, open;
  try {
    const [file, d, o] = await Promise.all([fetch('/lines/dots.bin'), json('/lines/days.json'), json('/lines/open.json')]);
    packed = new Uint8Array(await new Response(file.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    [dates, open] = [d, o];
  } catch {
    $('.wait', box).innerHTML = '<img src="/img/sheet.webp" alt="The sheet with every invoice line after the check" width="1600" height="700">';
    return says(text, box.dataset.result, ['This browser is too old to draw all the lines, so this is a picture of the result.']);
  }
  const total = dates.lines;
  const [p1] = [dates.count[4] / total];
  const cents = [...open.cents].sort((a, b) => b - a);
  let [L, state, drawn, met, going] = [null, 'raw', 0, 0, false];
  const asked = new Map(open.lines.map((l, i) => [l - 1, open.cents[i] / 100]));

  const hear = (m) => {
    if (m.kind === 'size') {
      L = m.layout;
      canvas.style.aspectRatio = `${L.width} / ${L.height}`;
      $('.wait', box)?.remove();
      const top = (first) => Math.floor(first / L.per / L.b) / scale();
      // A year gets a label only if its band is tall enough. So the few lines before 2017 do not name the big band below them.
      $('.years', box).innerHTML = m.years
        .map(([year, first], i) => (top(m.years[i + 1]?.[1] ?? total) - top(first) < 21 ? '' : `<span style="top:${top(first).toFixed(1)}px">${year}</span>`))
        .join('');
      if (state === 'raw') first();
    } else if (m.kind === 'sample') {
      [state, drawn, met] = ['sample', drawn + 1, met + m.count[4]];
      const found = m.count[4];
      says(
        text,
        found ? `This sample met ${many(found, 'open question')}.` : `These ${m.size} lines show no open question.`,
        [
          `${m.count[1] ? `The official reviewer had refused or reduced ${m.count[1]} of them. ` : ''}${found ? `That happens in about 1 of ${Math.round(1 / (1 - (1 - p1) ** m.size))} samples.` : 'A report on this sample would say that all is well.'}`,
          drawn > 1 ? `You have now read ${n(drawn * m.size)} of ${n(total)} lines and met ${many(met, 'open question')}. There are ${n(dates.count[4])}.` : '',
        ],
        'The browser picks 25 of the 3,258,830 lines by chance, looks up what is known about each, and counts. Every click is a new draw.',
      );
    } else if (m.kind === 'thousand') {
      const need = Math.ceil(Math.log(0.05) / Math.log(1 - p1));
      const [none, once, more] = [m.spread[0], m.spread[1], m.spread[2] + m.spread[3]];
      says(text, `${n(none)} of ${n(m.times)} samples met no open question.`, [
        `${n(once)} met one, and ${more ? `${n(more)} met two or more` : 'none met two'}. To be 95% sure of meeting at least one, a sample needs ${n(need)} lines. It would still show only about ${Math.round(need * p1)} of the ${n(dates.count[4])} questions.`,
      ], `The browser just drew ${n(m.times)} samples of ${m.size} lines each. The size of ${n(need)} comes from the share of open questions, ${(p1 * 100).toFixed(3)}%: the chance to miss them all falls below 5% there.`);
    } else if (m.kind === 'going') {
      says(text, `${n(m.line)} lines read. ${many(m.open, 'open question')} so far.`, [`${usd(m.money)} in question. The reviewer had refused or reduced ${n(m.refused)} of these lines.`]);
    } else if (m.kind === 'done') {
      [state, going] = ['done', false];
      const few = fewest(cents, 0.8);
      says(
        text,
        `${n(m.open)} lines need a question: ${usd(m.money)}.`,
        [
          `They were paid although an equal line had already been paid, and no record explains why. ${n(few.k)} of these lines hold ${pct(few.share)} of the money.`,
          `The reviewer had already refused or reduced ${n(m.refused)} lines. The control works most of the time. These are the lines that it missed or could not see.`,
        ],
        'All numbers are counted from the lines that you see, not typed in. The pink marks are drawn larger than one line, otherwise you could not find them.',
      );
      $('#wall-key').hidden = false;
    } else if (m.kind === 'clear') {
      state = 'raw';
      first();
    }
    for (const b of buttons) if (b.dataset.do === 'check') b.disabled = going;
  };
  const first = () => says(text, `${n(total)} lines, and nothing has been checked yet.`, ['Time runs from top to bottom, from 2007 to December 2026. Move over the sheet to see single lines, or start with a button.']);

  const dpr = () => Math.min(2, window.devicePixelRatio || 1);
  const scale = () => L.width / canvas.clientWidth;
  let send;
  const real = canvas;
  if (window.Worker && real.transferControlToOffscreen) {
    const worker = new Worker('/js/paper-worker.js', { type: 'module' });
    worker.onmessage = ({ data }) => hear(data);
    const off = real.transferControlToOffscreen();
    worker.postMessage({ do: 'start', canvas: off, packed, days: dates, open }, [off]);
    send = (m) => worker.postMessage(m);
  } else {
    const sheet = new Sheet(real, packed, dates, open, hear);
    send = (m) => setTimeout(() => (m.do === 'size' ? sheet.size(m.width, m.most, m.dpr) : m.do === 'sample' ? sheet.sample(m.size) : m.do === 'thousand' ? sheet.thousand(m.size, m.times) : m.do === 'check' ? sheet.check(m.quick) : sheet.clear()), 0);
  }
  let width = 0;
  const fit = () => {
    const w = Math.round(canvas.clientWidth * dpr());
    if (!w || Math.abs(w - width) < 8) return;
    width = w;
    send({ do: 'size', width, most: Math.round(Math.max(300, Math.min(620, innerHeight * 0.54)) * dpr()), dpr: dpr() });
  };
  new ResizeObserver(() => {
    clearTimeout(fit.wait);
    fit.wait = setTimeout(fit, width ? 160 : 0);
  }).observe(canvas);

  for (const b of buttons)
    b.addEventListener('click', () => {
      if (b.dataset.do === 'sample') send({ do: 'sample', size: 25 });
      if (b.dataset.do === 'thousand') send({ do: 'thousand', size: 25, times: 1000 });
      if (b.dataset.do === 'check') {
        going = true;
        send({ do: 'check', quick: calm() });
      }
      if (b.dataset.do === 'clear') {
        $('#wall-key').hidden = true;
        send({ do: 'clear' });
      }
      text.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' });
    });

  // The lens shows single lines. It has its own copy of the numbers, so it never waits for the drawing.
  const lc = $('canvas', lens).getContext('2d');
  const [cols, rows, cell] = [28, 14, 18];
  lc.canvas.width = cols * cell;
  lc.canvas.height = rows * cell;
  const dateOf = (line) => {
    let [a, b] = [0, dates.first.length - 1];
    while (a < b) {
      const m = (a + b + 1) >> 1;
      if (dates.first[m] - 1 <= line) a = m;
      else b = m - 1;
    }
    return dates.days[a];
  };
  const look = (e) => {
    if (!L) return;
    const b = canvas.getBoundingClientRect();
    const [x, y] = [Math.floor(((e.clientX - b.left) / b.width) * L.width), Math.floor(((e.clientY - b.top) / b.height) * L.height)];
    if (x < 0 || y < 0 || x >= L.width || y >= L.height) return (lens.hidden = true);
    let middle = lineAt(L, x, y);
    lc.clearRect(0, 0, lc.canvas.width, lc.canvas.height);
    let near = null;
    for (let r = 0; r < rows; r++)
      for (let c = 0; c < cols; c++) {
        const line = middle + (r - (rows >> 1)) * L.per + c - (cols >> 1);
        if (line < 0 || line >= total) continue;
        const k = at(packed, line);
        lc.fillStyle = state === 'done' ? HEX[k] : '#7fa08f';
        lc.fillRect(c * cell + 2, r * cell + 2, cell - 4, cell - 4);
        if (state === 'done' && k === 4) {
          const far = Math.hypot(r - rows / 2, c - cols / 2);
          if (!near || far < near[0]) near = [far, line, r, c];
        }
      }
    const line = near && near[0] < 5 ? near[1] : Math.min(middle, total - 1);
    const [mr, mc] = near && near[0] < 5 ? [near[2], near[3]] : [rows >> 1, cols >> 1];
    lc.lineWidth = 3;
    lc.strokeStyle = '#0d3324';
    lc.strokeRect(mc * cell, mr * cell, cell, cell);
    const k = at(packed, line);
    $('p', lens).innerHTML = `<b>Line ${n(line + 1)}</b>, received ${day(dateOf(line))}.<br>${state === 'done' ? esc(NAMES[k][0].toUpperCase() + NAMES[k].slice(1)) + (k === 4 ? `: ${exact(asked.get(line))}` : '') : 'Not checked yet'}.`;
    lens.hidden = false;
    const [lw, lh] = [252, 205];
    lens.style.left = `${Math.max(0, Math.min(b.width - lw, e.clientX - b.left + (e.clientX - b.left > b.width - lw - 40 ? -lw - 18 : 22)))}px`;
    lens.style.top = `${Math.max(4, Math.min(b.height - lh + 60, e.clientY - b.top - 60))}px`;
  };
  let queued = null;
  const later = (e) => {
    if (queued) return (queued = e);
    queued = e;
    requestAnimationFrame(() => {
      look(queued);
      queued = null;
    });
  };
  canvas.addEventListener('pointermove', later);
  canvas.addEventListener('pointerdown', later);
  canvas.addEventListener('pointerleave', (e) => e.pointerType === 'mouse' && (lens.hidden = true));
}

/* ---------------------------------------------------------------- the rules that clear a repeated line */

function rules(data) {
  const [text, minutes] = [$('#rules-says'), $('#minutes')];
  const boxes = $$('#rules input');
  const left = (on) => data.masks.reduce(([a, b], [m, unknown, lines, money]) => (m & on || unknown ? [a, b] : [a + lines, b + money]), [0, 0]);
  const work = (lines) => (lines * Number(minutes.value)) / 60 / 8;
  const draw = () => {
    const on = boxes.reduce((a, b, i) => (b.checked ? a | (1 << i) : a), 0);
    const [lines, money] = left(on);
    const [allLines] = left(0);
    boxes.forEach((b, i) => {
      const [with_] = left(on | (1 << i));
      const [without] = left(on & ~(1 << i));
      b.closest('label').querySelector('output').textContent = `${n(without - with_)} lines`;
    });
    $('#rules-lines').textContent = n(lines);
    $('#rules-money').textContent = `lines to ask about, worth ${usd(money)}`;
    $('#minutes-now').textContent = `${minutes.value} minutes`;
    const saved = allLines - lines;
    says(
      text,
      on === 0 ? 'Without any rule, most questions would be needless.' : on === 31 ? `The five rules take away ${pct(saved / allLines)} of the questions.` : `You would ask about ${n(lines - left(31)[0])} lines that a record already explains.`,
      [
        `At ${minutes.value} minutes for each line, this list is ${n(Math.max(work(lines)))} working days for one person. ${on ? `Without any rule it would be ${n(work(allLines))}.` : ''}`,
        on === 31 ? `Fifty funding requests hold ${pct(data.top50)} of the money that is left, so the first list is even shorter.` : 'Each needless question costs the time of two teams, and their trust in the next one.',
      ],
      'A line can be explained by several rules at once. The browser adds up the lines for every combination of the five switches. The working days are lines × minutes ÷ 60 ÷ 8.',
    );
  };
  boxes.forEach((b) => b.addEventListener('change', draw));
  minutes.addEventListener('input', draw);
  draw();
}

/* ---------------------------------------------------------------- five real cases */

const CASES = {
  'same month': {
    title: 'The same month, twice',
    right: 'ask',
    facts: (c) => [['The agreement', `${exact(c.per_month)} a month, for 12 months`], ['First payment', `${exact(c.asked)} for ${month(c.day)}, received ${day(c.earlier_received)}`], ['Second payment', `${exact(c.paid)} for ${month(c.day)}, received ${day(c.received)}`], ['On the same invoice?', 'No, on two invoices']],
    main: 'Ask. June was paid two times, and the agreement covers one.',
    why: (c) => `There may be a good reason. The request was paid 12 times in total, but one of its 12 months has no payment at all. Perhaps the second bill was meant for that month and carries the wrong date. That is why the letter asks and does not accuse. The amount in question is ${exact(c.paid)}.`,
  },
  'two services': {
    title: 'Two equal lines in December',
    right: 'leave',
    facts: (c) => [['The agreement', `${exact(c.per_month)} a month, for 12 months`], ['First payment', `${exact(c.asked)} for ${month(c.day)}, received ${day(c.earlier_received)}`], ['Second payment', `${exact(c.paid)} for ${month(c.day)}, received ${day(c.received)}`], ['On the same invoice?', 'No, on two invoices']],
    main: 'Leave it. The agreement pays for two equal services.',
    why: (c) => `Two times ${exact(c.asked)} is ${exact(c.asked * 2)}, exactly the agreed cost of one month. This looks like the first case, and only the agreement tells them apart. A test without the agreement would send a needless question.`,
  },
  'came back': {
    title: 'A whole year, paid again four years later',
    right: 'leave',
    facts: (c) => [['The agreement', `${exact(c.agreed)} for the whole year`], ['First payment', `${exact(c.asked)}, received ${day(c.earlier_received)}`], ['Second payment', `${exact(c.paid)}, received ${day(c.received)}`], ['Second system', `The approval file says that ${exact(c.agreed)} was paid in total`]],
    main: 'Leave it. The money has already come back.',
    why: (c) => `The invoice file shows two payments. The approval file, a second system, counts only one. The difference is ${exact(c.came_back)}, exactly the second payment. Comparing two systems saves this question.`,
  },
  'one invoice': {
    title: 'The same amount again and again on one invoice',
    right: 'leave',
    facts: (c) => [['The agreement', `${exact(c.per_month)} a month`], ['The invoice', `Several equal lines of ${exact(c.asked)} for ${month(c.day)}`], ['Paid for the month', exact(c.paid_for_period)], ['On the same invoice?', 'Yes']],
    main: 'Leave it. One invoice lists several equal services.',
    why: (c) => `A person who types a bill twice makes two invoices. Equal lines on one invoice are usually equal services, here ${Math.round(c.paid_for_period / c.asked)} for ${exact(c.asked)} each. The total stays below the agreed ${exact(c.per_month)}.`,
  },
  network: {
    title: 'A large network with many equal sites',
    right: 'ask',
    facts: (c) => [['The agreement', `${exact(c.per_month)} a month`], ['The invoices', `${n(c.times)} equal lines of ${exact(c.asked)} for ${month(c.day)}, on many invoices`], ['Paid for the month', exact(c.paid_for_period)], ['Arrived', `The repeated ones all on ${day(c.received)}`]],
    main: 'Ask. The month was paid far above the agreement.',
    why: (c, d) => `Equal lines are normal here, because many sites cost the same. But ${exact(c.paid_for_period)} was paid for a month that should cost ${exact(c.per_month)}, and the repeated lines all came on one day. The repeated lines of this request add up to ${usd(d.largest)}, and ${usd(d.largest_above)} of that lies above the agreed months.`,
  },
};

function cases(data) {
  const [box, steps, end] = [$('#case'), $('#case-steps'), $('#case-end')];
  const order = ['same month', 'two services', 'came back', 'one invoice', 'network'];
  const answers = [];
  let now = 0;
  const show = () => {
    const c = data.cases.find((x) => x.name === order[now]);
    const k = CASES[order[now]];
    const given = answers[now];
    steps.innerHTML = order.map((_, i) => `<button type="button" aria-label="Case ${i + 1}"${i === now ? ' aria-current="step"' : ''} class="${answers[i] ? (answers[i] === CASES[order[i]].right ? 'right' : 'missed') : ''}">${i + 1}</button>`).join('');
    $$('button', steps).forEach((b, i) => b.addEventListener('click', () => ((now = i), show())));
    box.innerHTML = `<h3>${esc(k.title)}</h3><dl class="facts">${k.facts(c).map(([a, b]) => `<div><dt>${esc(a)}</dt><dd>${esc(b)}</dd></div>`).join('')}</dl>
      ${given ? '<div class="says" aria-live="polite"></div>' : ''}
      <div class="row">${given ? (now < order.length - 1 ? '<button type="button" class="main" data-next>Next case</button>' : '<button type="button" data-again>Start again</button>') : '<button type="button" data-a="ask">Ask about it</button><button type="button" data-a="leave">Leave it</button>'}</div>`;
    if (given) says($('.says', box), k.main, [`${given === k.right ? 'You decided the same.' : `You chose to ${given === 'ask' ? 'ask about it' : 'leave it'}.`} ${k.why(c, data)}`]);
    $$('[data-a]', box).forEach((b) =>
      b.addEventListener('click', () => {
        answers[now] = b.dataset.a;
        show();
        $('.says', box)?.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' });
      }),
    );
    $('[data-next]', box)?.addEventListener('click', () => (now++, show()));
    $('[data-again]', box)?.addEventListener('click', () => ((answers.length = 0), (now = 0), show()));
    const done = order.filter((_, i) => answers[i]);
    end.hidden = done.length < order.length;
    if (!end.hidden) {
      const right = order.filter((o, i) => answers[i] === CASES[o].right).length;
      const needless = order.filter((o, i) => answers[i] === 'ask' && CASES[o].right === 'leave').length;
      const missed = order.filter((o, i) => answers[i] === 'leave' && CASES[o].right === 'ask').length;
      says(end, right === 5 ? 'All five decided like the records.' : `You decided ${right} of 5 like the records.`, [
        [needless ? `${many(needless, 'letter')} would have been needless.` : '', missed ? `${many(missed, 'question')} would have been lost.` : '', 'The test makes the same decisions with the same rules, on every line, and it writes down which rule it used.'].filter(Boolean).join(' '),
      ]);
    }
  };
  show();
}

/* ---------------------------------------------------------------- how much could be lost? */

function exposure({ exposure: { levels, patterns, back } }) {
  const [text, body] = [$('#levels-says'), $('#patterns tbody')];
  const by = (id) => levels.find((x) => x.id === id);
  const date = patterns.find((p) => p.above_month && p.pattern.startsWith('Another month'));
  const count = patterns.reduce((s, p) => s + p.requests, 0);
  const draw = () => {
    const id = $('#levels input:checked').value;
    const [now, high] = [by(id), by('repeated')];
    const three = now.biggest_pair / now.money;
    says(
      text,
      id === 'above_year' ? `${usd(now.money)}. Almost no request was paid above its whole year.` : `${usd(now.money)}, ${id === 'repeated' ? 'if every repeated line turns out to be a mistake.' : 'if only the part above the agreed month is a mistake.'}`,
      [
        id === 'above_year' ? 'The yearly limit of the fund works. But it does not see a month that was billed two times while another month was never billed.' : three > 0.1 ? `The three requests of one supplier hold ${pct(three)} of this. ${three > 0.5 ? 'Their bills would tell more than all the others together.' : 'No other bills would tell as much.'}` : '',
        `In ${n(date.requests)} of ${n(count)} requests a month was paid two times and another month was never paid. The second line may only carry a wrong date, so the first question there is: which month is it for?`,
      ],
      `${now.note} The range goes from ${usd(by('above_year').money)} to ${usd(high.money)}. Only the invoices can make it smaller. ${usd(back)} of the same kind has already been paid back, so the test does find real mistakes.`,
    );
    body.innerHTML = patterns.map((p) => `<tr><td><b>${esc(p.pattern)}</b><br>${esc(p.ask)}</td><td class="r">${n(p.requests)} requests</td><td class="r">${usd(p[id])}</td></tr>`).join('');
  };
  $$('#levels input').forEach((b) => b.addEventListener('change', draw));
  draw();
}

/* ---------------------------------------------------------------- is the control getting worse? */

let mode = 'all';
function trend(data) {
  const [box, text] = [$('#trend'), $('#trend-says')];
  const w = width(box, 760);
  const [h, l, r, t, b] = [w < 520 ? 300 : 380, 46, 20, 30, 34];
  const rows = data.trend.map((y) => ({ year: y.y, all: y.stopped / y.n, fair: y.unexplained_stopped / y.unexplained, n: { all: y.n, fair: y.unexplained }, s: { all: y.stopped, fair: y.unexplained_stopped } }));
  const x = (i) => l + (i * (w - l - r)) / (rows.length - 1);
  const y = (v) => t + (1 - (v - 0.4) / 0.6) * (h - t - b);
  const each = (w - l - r) / (rows.length - 1) < 44 ? 2 : 1;
  const path = (k) => rows.map((d, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(d[k]).toFixed(1)}`).join('');
  box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-labelledby="trend-says">${[0.4, 0.6, 0.8, 1].map((v) => `<path d="M${l} ${y(v)}H${w - r}" stroke="#bcd6c5"/><text x="${l - 10}" y="${y(v) + 5}" text-anchor="end">${v * 100}%</text>`).join('')}${rows.map((d, i) => (i % each ? '' : `<text x="${x(i)}" y="${h - 8}" text-anchor="middle">${d.year}</text>`)).join('')}
    <path class="ghost" fill="none" stroke="#a9d3b9" stroke-width="3"/><path class="line" fill="none" stroke-width="4" stroke-linejoin="round"/>${rows.map((_, i) => `<g class="pt" data-i="${i}"><rect x="${x(i) - 30}" y="${t}" width="60" height="${h - t - b}" fill="transparent"/><circle r="6.5" stroke="#fff" stroke-width="2.5"/><text text-anchor="middle" font-weight="700" style="fill:#0d3324"></text></g>`).join('')}</svg><div class="tip" hidden></div>`;
  const tip = $('.tip', box);
  const current = rows.map((d) => d.all);
  let run = 0;
  /** Where a number has room: under a low point, over a high one, and beside the line on a slope. */
  const beside = (i) => {
    const [before, here, after] = [rows[i - 1], rows[i], rows[i + 1]].map((d) => d?.[mode]);
    const [up, down] = [(before ?? here) - here, (after ?? here) - here];
    if (up > 0.02 && down > 0.02) return [0, 29];
    if (i === 0) return [20, -15]; // the axis has its own numbers on the left
    return [up - down > 0.06 ? 16 : down - up > 0.06 ? -16 : 0, -15];
  };
  const place = () => {
    $('.line', box).setAttribute('d', current.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(''));
    $$('.pt', box).forEach((g, i) => {
      $('circle', g).setAttribute('cx', x(i));
      $('circle', g).setAttribute('cy', y(current[i]));
      const [dx, dy] = beside(i);
      $('text', g).setAttribute('x', Math.min(w - 16, x(i) + dx));
      $('text', g).setAttribute('y', y(current[i]) + dy);
      $('text', g).textContent = i % each && i !== rows.length - 1 ? '' : pct(rows[i][mode]);
    });
  };
  const go = (next) => {
    mode = next;
    const mine = ++run;
    const [from, to, began] = [[...current], rows.map((d) => d[mode]), performance.now()];
    const color = mode === 'all' ? '#4a8fd0' : '#086b47';
    $('.line', box).setAttribute('stroke', color);
    $$('circle', box).forEach((c) => c.setAttribute('fill', color));
    $('.ghost', box).setAttribute('d', path(mode === 'all' ? 'fair' : 'all'));
    $('.ghost', box).style.opacity = mode === 'all' ? 0 : 1;
    const step = (now) => {
      if (mine !== run) return;
      const q = calm() ? 1 : Math.min(1, (now - began) / 520);
      const e = 1 - (1 - q) ** 3;
      from.forEach((v, i) => (current[i] = v + (to[i] - v) * e));
      place();
      if (q < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
    $$('[data-trend]').forEach((bt) => bt.classList.toggle('main', bt.dataset.trend === mode));
    const [a, z] = [rows[0], rows[rows.length - 1]];
    const low = [...rows].sort((p, q) => p[mode] - q[mode]);
    const sum = (k) => rows.reduce((s, d) => s + d.s[k], 0) / rows.reduce((s, d) => s + d.n[k], 0);
    if (mode === 'all') says(text, `It looks as if the review got worse: ${pct(a.all)} in ${a.year}, ${pct((low[0]).all)} in ${low[0].year}.`, ['But this picture counts every repeated line, also the ones that are fine: two equal services, or a bill for several months. Take them out before you judge anybody.'], 'For each year: repeated lines that the reviewer stopped, divided by all repeated lines that arrived.');
    else says(text, `The review stops ${pct(sum('fair'))} of the repeats that no record explains.`, [`${low[0].year} and ${low[1].year} are the weak years, with ${pct(low[0].fair)} and ${pct(low[1].fair)}. In ${z.year} it is back at ${pct(z.fair)}. The grey line is the first picture. It would have blamed the wrong years for the wrong reason.`], 'For each year: stopped repeats that no record explains, divided by all repeats that no record explains. The rules were applied to stopped lines too, as if they had been paid.');
  };
  $$('.pt', box).forEach((g, i) => {
    const show = () => {
      const d = rows[i];
      tip.innerHTML = `<b>${d.year}</b><br>${n(d.s[mode])} of ${n(d.n[mode])} repeated lines stopped`;
      tip.hidden = false;
      const k = box.clientWidth / w;
      tip.style.left = `${Math.min(box.clientWidth - tip.offsetWidth, Math.max(0, x(i) * k - tip.offsetWidth / 2))}px`;
      tip.style.top = `${y(d[mode]) * k + 16}px`;
    };
    g.addEventListener('pointerenter', show);
    g.addEventListener('pointerleave', () => (tip.hidden = true));
  });
  $$('[data-trend]').forEach((bt) => (bt.onclick = () => go(bt.dataset.trend)));
  go(mode);
}

wall();
json('/data/home.json').then((data) => {
  rules(data);
  cases(data);
  exposure(data);
  trend(data);
  onResize(() => trend(data));
});
