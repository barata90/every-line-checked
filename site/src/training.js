import { $, $$, esc, keep, many, n, says } from './lib/say.js';
import { engine, rows } from './lib/engine.js';

const KEY = 'every-line-checked/training';
const done = new Set(keep.get(KEY, []));

/* ---------------------------------------------------------------- lessons with decisions */

const LESSONS = {
  words: {
    id: 1,
    items: [
      { text: '“Invoice 4471 was paid on 3 May and again on 9 June. Please send us both papers.”', choices: ['Question', 'Finding', 'Neither'], right: 0, why: 'It says what the records show and asks for the papers. Nobody is blamed.' },
      { text: '“Both papers are the same invoice. The finance team agreed on 14 June and has asked for the money back.”', choices: ['Question', 'Finding', 'Neither'], right: 1, why: 'The papers were read, the other side was heard, and the effect is known. Now it is a finding.' },
      { text: '“User 17 broke the rules on 22 invoices.”', choices: ['Question', 'Finding', 'Neither'], right: 2, why: 'This is an accusation without evidence. The account may be shared, or the rule may have an exception. Write what the records show, and ask.' },
    ],
  },
  complete: {
    id: 2,
    items: [
      { text: 'The publisher says that the table has 1,056,433 lines. The file on your computer has 561,406. Do you start testing?', choices: ['Yes, half a million lines are enough', 'No, first get the rest'], right: 1, why: 'A test on half a file finds half of the problems, and nobody knows which half. The count of the publisher was the only sign that something was missing.' },
      { text: 'Now the number of lines is right, but the sum is 4 million lower than the publisher says. What is the most likely reason?', choices: ['Somebody stole 4 million', 'Some amounts could not be read as numbers', 'The publisher is wrong'], right: 1, why: 'Look for amounts with a comma, a space or a currency sign. Compare the count and the sum before every test, because each of them catches another mistake.' },
    ],
  },
  judge: {
    id: 3,
    items: [
      { text: 'Your manager sees the first number and wants to write that the reviewers did bad work in 2025. What do you say?', choices: ['Agree, the number is low', 'Ask to use the second number', 'Leave both numbers out'], right: 1, why: 'Many repeated lines are fine: two equal services, or a bill for several months. The reviewer was right to pay them. The second number leaves them out, and it still shows a weak year. Report it with that reason.' },
    ],
  },
  wrong: {
    id: 5,
    items: [
      { text: 'On the invented list, “just below the approval limit” points at 45 lines, and 22 of them are real. “Same invoice twice” points at 14, and all 14 are real. Where do you start?', choices: ['With the 45 lines, because it is the longer list', 'With the 14 lines'], right: 1, why: 'Every hour on the short list pays. On the long list half of the questions would be needless, and people stop answering.' },
      { text: 'Your test found all 14 planted copies. Can you write that there are no other double payments?', choices: ['Yes', 'No'], right: 1, why: 'The list also holds five copies with another amount, and this test cannot see them. Write what the test looked for, and what it cannot see.' },
    ],
  },
  ai: {
    id: 6,
    items: [
      { text: 'You paste supplier names and bank accounts into a free chat service, because it finds duplicates quickly.', choices: ['Fine', 'Not allowed'], right: 1, why: 'Confidential data leaves the company, and nobody can call it back. Use a tool that was approved for this data.' },
      { text: 'An approved model on your own computer drafts a letter. You compare every number with the records and change two sentences before it goes out.', choices: ['Fine', 'Not allowed'], right: 0, why: 'The data stays, the numbers are checked, and a person is responsible for the text.' },
      { text: 'The model writes that an invoice “is probably fraud”. You copy that into the report, with the name of the model as the source.', choices: ['Fine', 'Not allowed'], right: 1, why: 'A model cannot be a source for a fact. It has seen no papers and heard nobody. The evidence must stand on its own.' },
    ],
  },
};

function lesson(box, { id, items }) {
  const given = [];
  const draw = () => {
    box.innerHTML = items
      .map((q, i) => {
        if (i > given.length) return '';
        const g = given[i];
        return `<div class="one-question"><p class="statement">${esc(q.text)}</p>${g === undefined ? `<div class="row">${q.choices.map((c, k) => `<button type="button" data-q="${i}" data-k="${k}">${esc(c)}</button>`).join('')}</div>` : `<div class="says"><p class="main-point">${g === q.right ? 'Right.' : `Not quite. The better answer is “${esc(q.choices[q.right])}”.`}</p><p>${esc(q.why)}</p></div>`}</div>`;
      })
      .join('');
    $$('[data-q]', box).forEach((b) =>
      b.addEventListener('click', () => {
        given[b.dataset.q] = Number(b.dataset.k);
        if (given.filter((g) => g !== undefined).length === items.length) finish(id);
        draw();
      }),
    );
  };
  draw();
}

/* ---------------------------------------------------------------- lesson 4: SQL on the invented list */

const TASKS = [
  { task: 'Show all lines with an amount above 9,500 and below 10,000.', start: 'select *\nfrom payments\nwhere amount > 9500', way: 'select *\nfrom payments\nwhere amount > 9500\n  and amount < 10000', learn: 'With “where” you keep only the lines that you want to see. “and” adds a second condition. These lines stand just below an approval limit of 10,000.' },
  { task: 'Count the lines of each country.', start: 'select country, count(*)\nfrom payments', way: 'select country, count(*)\nfrom payments\ngroup by country', learn: 'With “group by” you get one line for each country instead of one line for each payment. That is how most summaries begin.' },
  { task: 'Find each invoice number that a supplier used more than once with the same amount.', start: 'select supplier, invoice_number, amount, count(*)\nfrom payments\ngroup by supplier, invoice_number, amount', way: 'select supplier, invoice_number, amount, count(*)\nfrom payments\ngroup by supplier, invoice_number, amount\nhaving count(*) > 1', learn: 'With “having” you filter the groups. This is a complete audit test in five lines, and it finds the 14 copies that were planted in the list.' },
];
let [at, ready] = [0, null];

function table() {
  ready ??= (async () => {
    const db = await engine();
    const con = await db.connect();
    await db.registerFileText('payments.csv', await (await fetch('/sample/invented-payments.csv')).text());
    await con.query(`create or replace table payments as select "Country" as country, "Supplier" as supplier, "Invoice number" as invoice_number, try_strptime("Invoice date", '%d/%m/%Y')::date::varchar as invoice_date, try_cast("Amount" as decimal(18, 2)) as amount, "Entered by" as entered_by, "Approved by" as approved_by, "Kind of cost" as kind_of_cost from read_csv('payments.csv', all_varchar = true, header = true)`);
    return con;
  })().catch((e) => {
    ready = null;
    throw e;
  });
  return ready;
}

const plain = (r) => Object.values(r).map((v) => String(v ?? '')).join('|');

async function run() {
  const [button, out, text] = [$('#sql-run'), $('#sql-out'), $('#sql-says')];
  const t = TASKS[at];
  button.disabled = true;
  text.hidden = false;
  says(text, 'Working', ['The first time, the database has to be loaded.']);
  try {
    const con = await table();
    const mine = $('#sql').value.trim().replace(/;\s*$/, '');
    if (!/^(select|with|from)\b/i.test(mine)) throw new Error('Start with the word select.');
    const got = rows(await con.query(mine));
    const want = rows(await con.query(t.way));
    const same = got.length === want.length && [...got].map(plain).sort().join('\n') === [...want].map(plain).sort().join('\n');
    const near = got.length === want.length;
    says(text, same ? 'That is it.' : near ? `The number of lines is right (${n(got.length)}), but the columns differ.` : `It works and gives ${many(got.length, 'line')}. The task has ${n(want.length)}.`, [same ? t.learn : near ? 'Any choice of columns is fine in real work. To finish this lesson, show the same columns as at the start.' : 'Read your text aloud: does it say everything that the task asks for?']);
    if (same) {
      t.done = true;
      steps();
      if (TASKS.every((x) => x.done)) finish(4);
    }
    const cols = Object.keys(got[0] ?? {});
    out.innerHTML = got.length ? `<div class="scroll"><table class="bars"><caption>${got.length > 8 ? `The first 8 of ${n(got.length)} lines` : many(got.length, 'line')}</caption><thead><tr>${cols.map((c) => `<th>${esc(c.replace('count_star()', 'count'))}</th>`).join('')}</tr></thead><tbody>${got.slice(0, 8).map((r) => `<tr>${cols.map((c) => `<td class="nb">${esc(typeof r[c] === 'number' ? n(r[c]) : (r[c] ?? ''))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : '';
  } catch (e) {
    says(text, 'The database did not understand this.', [e.message.split('\n')[0].replace(/^\w+ Error: /, ''), 'Look for a missing comma, a missing quote or a name that is written in another way.']);
    out.innerHTML = '';
  }
  button.disabled = false;
}

function steps() {
  $('#sql-steps').innerHTML = TASKS.map((t, i) => `<button type="button" aria-label="Task ${i + 1}"${i === at ? ' aria-current="step"' : ''} class="${t.done ? 'right' : ''}">${i + 1}</button>`).join('');
  $$('#sql-steps button').forEach((b, i) => b.addEventListener('click', () => ((at = i), task())));
}
function task() {
  steps();
  $('#sql-task').innerHTML = `<p class="main-point">${esc(TASKS[at].task)}</p>`;
  $('#sql').value = TASKS[at].start;
  $('#sql-says').hidden = true;
  $('#sql-out').innerHTML = '';
}

/* ---------------------------------------------------------------- progress */

function finish(id) {
  done.add(id);
  keep.set(KEY, [...done]);
  progress();
}
function progress() {
  const open = [1, 2, 3, 4, 5, 6].filter((i) => !done.has(i));
  says($('#progress'), !done.size ? 'Six lessons, about ten minutes each. Start with the first one.' : open.length ? `${done.size} of 6 lessons are done. Next: lesson ${open[0]}.` : 'All six lessons are done.', [!done.size ? 'What you finish is remembered on this device only.' : open.length ? '' : 'Now try the review desk with five real requests, and write one line about each decision.']);
}

$$('[data-quiz]').forEach((b) => lesson(b, LESSONS[b.dataset.quiz]));
$('#sql-run').addEventListener('click', run);
$('#sql-hint').addEventListener('click', () => ($('#sql').value = TASKS[at].way));
$('#sql').addEventListener('keydown', (e) => (e.metaKey || e.ctrlKey) && e.key === 'Enter' && run());
$('#sql').addEventListener('focus', () => engine().catch(() => {}), { once: true });
$('#print').addEventListener('click', () => {
  document.body.classList.add('only-eight');
  print();
  document.body.classList.remove('only-eight');
});
task();
progress();
