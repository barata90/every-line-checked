import { $, $$, calm, esc, json, keep, many, n, one, says } from './lib/say.js';

const KEY = 'every-line-checked/plan';
const WORDS = ['nothing', 'a little', 'some', 'normally', 'much', 'most'];
const SCORES = [['risk', 'Risk'], ['ready', 'Ready data'], ['value', 'Value']];
let [ideas, own, opened] = [[], keep.get(KEY, {}), new Set()];
const score = (i, k) => own[i.id]?.[k] ?? i[k];

function draw() {
  const w = Object.fromEntries(SCORES.map(([k]) => [k, Number($(`#w-${k}`).value)]));
  const all = w.risk + w.ready + w.value || 1;
  const weeks = Number($('#weeks').value);
  for (const [k] of SCORES) $(`label[for=w-${k}] span`).textContent = WORDS[w[k]];
  $('label[for=weeks] span').textContent = `${weeks} weeks`;
  const list = ideas.map((i) => ({ ...i, total: SCORES.reduce((s, [k]) => s + w[k] * score(i, k), 0) / all })).sort((a, b) => b.total - a.total || a.weeks - b.weeks);
  let left = weeks;
  for (const i of list) {
    i.chosen = i.weeks <= left && i.total >= 2.5;
    if (i.chosen) left -= i.weeks;
  }
  const plan = list.filter((i) => i.chosen);
  const wait = list.filter((i) => score(i, 'risk') === 5 && score(i, 'ready') <= 2);
  const skipped = list.find((i, at) => !i.chosen && at < list.findLastIndex((x) => x.chosen));
  const bare = [...new Set(ideas.map((i) => i.area))].filter((a) => !plan.some((i) => i.area === a));
  const names = (l) => l.map((i) => `“${i.name.toLowerCase()}”`).join(', ').replace(/, ([^,]*)$/, ' and $1');
  says(
    $('#plan-says'),
    plan.length ? `In ${weeks} weeks one person can finish ${plan.length} of ${ideas.length}. Start with “${plan[0].name.toLowerCase()}”.` : 'With these choices nothing fits into the time.',
    [
      plan.length > 1 ? `Then ${names(plan.slice(1))}. ${left ? `${many(left, 'week')} stay free.` : 'No week stays free.'}` : '',
      plan.length && bare.length ? `No test in this plan looks at ${bare.map((a) => a.toLowerCase()).join(', or at ')}. That is a gap to talk about.` : '',
      wait.length ? `High risk, but no ready data: ${names(wait)}. Ask for that data now, so that the test can follow later.` : '',
      skipped ? `“${skipped.name}” scores higher than the last one in the plan, but its ${skipped.weeks} weeks do not fit.` : '',
      w.risk === 0 ? 'Risk counts nothing here. An audit plan without risk is hard to defend.' : '',
    ],
    'The score is the average of the three values, weighted with your choices. The plan takes the best ideas from the top, as long as their weeks still fit.',
  );
  const areas = [...new Set(ideas.map((i) => i.area))].map((a) => [a, plan.filter((i) => i.area === a).reduce((s, i) => s + i.weeks, 0)]);
  const most = Math.max(1, ...areas.map((a) => a[1]));
  $('#plan-areas').innerHTML = `<div class="stack">${areas.map(([a, v]) => `<div class="minibar"><span>${a}</span><i style="width:${(v / most) * 100}%;opacity:${v ? 1 : 0}"></i><b>${v ? many(v, 'week') : 'none'}</b></div>`).join('')}</div>`;

  const box = $('#ideas');
  const before = new Map($$('li', box).map((li) => [li.dataset.id, li.getBoundingClientRect().top]));
  box.innerHTML = list
    .map(
      (i, at) => `<li data-id="${i.id}" class="${i.chosen ? 'chosen' : ''}"><details${opened.has(i.id) ? ' open' : ''}><summary><span class="place">${at + 1}</span><span class="what"><b>${esc(i.name)}</b><small>${esc(i.area)}, ${many(i.weeks, 'week')}</small></span><span class="meter"><i style="width:${(i.total / 5) * 100}%"></i></span><b class="num">${one(i.total)}</b><span class="tag ${i.chosen ? 'stop' : 'fine'}">${i.chosen ? 'in the plan' : 'later'}</span></summary>
      <div class="split even"><div class="case"><dl class="facts words"><div><dt>What should be true</dt><dd>${esc(i.goal)}</dd></div><div><dt>Data it needs</dt><dd>${esc(i.data)}</dd></div><div><dt>The rule</dt><dd>${esc(i.rule)}</dd></div><div><dt>Often a false alarm</dt><dd>${esc(i.false)}</dd></div><div><dt>Who confirms it</dt><dd>${esc(i.asks)}</dd></div></dl></div>
      <div class="scores">${SCORES.map(([k, name]) => `<fieldset><legend>${name}</legend>${[1, 2, 3, 4, 5].map((v) => `<label><input type="radio" name="${i.id}-${k}" value="${v}" data-idea="${i.id}" data-score="${k}"${score(i, k) === v ? ' checked' : ''}>${v}</label>`).join('')}</fieldset>`).join('')}${i.done ? `<p><a href="${i.done}">This test is already built and tried on real data</a></p>` : ''}</div></div></details></li>`,
    )
    .join('');
  $$('details', box).forEach((d) => d.addEventListener('toggle', () => (d.open ? opened.add(d.closest('li').dataset.id) : opened.delete(d.closest('li').dataset.id))));
  $$('[data-score]', box).forEach((r) =>
    r.addEventListener('change', () => {
      (own[r.dataset.idea] ??= {})[r.dataset.score] = Number(r.value);
      keep.set(KEY, own);
      draw();
    }),
  );
  if (!calm() && before.size)
    for (const li of $$('li', box)) {
      const move = (before.get(li.dataset.id) ?? 0) - li.getBoundingClientRect().top;
      if (Math.abs(move) > 2 && Math.abs(move) < 2500) li.animate([{ transform: `translateY(${move}px)` }, { transform: 'none' }], { duration: 320, easing: 'cubic-bezier(.2,.7,.2,1)' });
    }
  draw.list = list;
}

function save() {
  const head = ['place', 'idea', 'area', 'in the plan', 'score', 'risk', 'ready data', 'value', 'weeks', 'what should be true', 'data', 'rule', 'false alarms', 'who confirms'];
  const rows = draw.list.map((i, at) => [at + 1, i.name, i.area, i.chosen ? 'yes' : 'later', i.total.toFixed(2), score(i, 'risk'), score(i, 'ready'), score(i, 'value'), i.weeks, i.goal, i.data, i.rule, i.false, i.asks]);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + [head, ...rows].map((r) => r.map((v) => `"${String(v).replaceAll('"', '""')}"`).join(',')).join('\r\n')], { type: 'text/csv' }));
  a.download = 'audit-analytics-plan.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

json('/data/plan.json').then((data) => {
  ideas = data;
  $$('.weights input').forEach((i) => i.addEventListener('input', draw));
  $('#plan-save').addEventListener('click', save);
  $('#plan-reset').addEventListener('click', () => {
    own = {};
    keep.set(KEY, own);
    for (const [id, v] of [['w-risk', 3], ['w-ready', 2], ['w-value', 2], ['weeks', 12]]) $(`#${id}`).value = v;
    draw();
  });
  draw();
});
