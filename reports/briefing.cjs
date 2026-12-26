// The briefing for the board as an editable PowerPoint: native charts, a native table and notes for the speaker.
// Do not run this file directly. `python -m reports.briefing` hands over the numbers and sets the colours of the theme.
const fs = require('fs');
const pptxgen = require('pptxgenjs');

const F = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE';
pres.theme = { headFontFace: 'Arial', bodyFontFace: 'Arial' };
pres.author = 'Amrin Barata';
pres.company = 'Amrin Barata';
pres.title = F.title;
const C = pres.SchemeColor;
const T = { ink: C.text1, soft: C.text2, paper: C.background1, bar: C.background2, green: C.accent1, blue: C.accent2, pink: C.accent3, light: C.accent5, blush: C.accent6 };

pres.defineSlideMaster({ title: 'Opening', background: { color: T.paper }, objects: [
  { placeholder: { options: { name: 'title', type: 'title', x: 0.7, y: 0.65, w: 11.6, h: 1.75, fontSize: 48, bold: true, color: T.ink, align: 'left', valign: 'top', margin: 0 }, text: 'Title' } },
  { placeholder: { options: { name: 'body', type: 'body', x: 0.7, y: 2.55, w: 10.6, h: 0.85, fontSize: 18, color: T.soft, align: 'left', valign: 'top', margin: 0 }, text: 'Subtitle' } },
] });
const frame = (title, back, ink, soft) => pres.defineSlideMaster({ title, background: { color: back }, slideNumber: { x: 12.03, y: 6.95, w: 0.6, h: 0.3, fontSize: 11, color: soft, align: 'right' }, objects: [
  { placeholder: { options: { name: 'title', type: 'title', x: 0.7, y: 0.5, w: 11.9, h: 1.2, fontSize: 36, bold: true, color: ink, align: 'left', valign: 'top', margin: 0 }, text: 'Title' } },
  { placeholder: { options: { name: 'body', type: 'body', x: 0.7, y: 6.95, w: 11, h: 0.3, fontSize: 11, color: soft, align: 'left', valign: 'middle', margin: 0 }, text: 'Source' } },
] });
frame('Finding', T.paper, T.ink, T.soft);
frame('Decision', T.ink, T.paper, T.light);

const add = (master, section, title, body, notes) => {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: 'title' });
  s.addText(body, { placeholder: 'body' });
  s.addNotes(notes);
  return s;
};
const say = (s, text, x, y, w, h, o = {}) => s.addText(text, { x, y, w, h, isTextBox: true, margin: 0, fontSize: 16, color: T.ink, valign: 'top', objectName: 'Text', ...o });
const box = (s, x, y, w, h, color, name) => s.addShape(pres.ShapeType.rect, { x, y, w, h, fill: { color }, line: { type: 'none' }, objectName: name });
const axis = { catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt', dataLabelFontFace: '+mn-lt', legendFontFace: '+mn-lt', titleFontFace: '+mn-lt', catAxisLabelFontSize: 14, valAxisLabelFontSize: 14, dataLabelFontSize: 14, legendFontSize: 14, catAxisLabelColor: T.ink, valAxisLabelColor: T.soft, dataLabelColor: T.ink, legendColor: T.ink, catGridLine: { style: 'none' } };

// 1. The answer
pres.addSection({ title: 'The answer' });
const one = add('Opening', 'The answer', F.one.title, F.one.body, F.one.notes);
one.addImage({ path: F.one.image, x: 0, y: 7.5 - F.one.height, w: 13.333, h: F.one.height, altText: F.one.alt, objectName: 'All invoice lines' });

// 2. The review
pres.addSection({ title: 'Invoices' });
const two = add('Finding', 'Invoices', F.two.title, F.two.source, F.two.notes);
two.addChart(pres.charts.LINE, F.two.series.map((x) => ({ name: x.name, labels: F.two.years, values: x.values })), {
  x: 0.5, y: 1.75, w: 7.9, h: 4.95, chartColors: [T.green, T.blue], lineSize: 3, lineDataSymbolSize: 9, valAxisMinVal: 0.4, valAxisMaxVal: 1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: '0%', valGridLine: { color: 'D5E6DB', size: 0.75 }, valAxisLineShow: false, showLegend: true, legendPos: 't', altText: F.two.alt, objectName: 'Share stopped by year', ...axis });
say(two, F.two.big, 8.9, 1.9, 3.8, 1.05, { fontSize: 60, bold: true, objectName: 'Share stopped' });
say(two, F.two.text, 8.9, 2.98, 3.75, 1.2, { objectName: 'What it means' });
box(two, 8.9, 4.4, 3.73, 1.75, T.bar, 'Weak years panel');
say(two, [{ text: F.two.weak, options: { bold: true, fontSize: 18, breakLine: true } }, { text: F.two.why }], 9.12, 4.6, 3.3, 1.4, { objectName: 'Weak years' });

// 3. The money
const three = add('Finding', 'Invoices', F.three.title, F.three.source, F.three.notes);
say(three, F.three.left, 0.7, 1.85, 5.6, 0.35, { bold: true, fontSize: 18, objectName: 'Left heading' });
three.addChart(pres.charts.BAR, [{ name: 'US$ million', labels: F.three.parts.map((x) => x.name), values: F.three.parts.map((x) => x.value) }], {
  x: 0.5, y: 2.2, w: 5.9, h: 3.2, barDir: 'bar', barGapWidthPct: 45, chartColors: [T.pink], catAxisOrientation: 'maxMin', valAxisHidden: true, valGridLine: { style: 'none' }, catAxisLineShow: false, showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0.0', valAxisMinVal: 0, valAxisMaxVal: 13, altText: F.three.partsAlt, objectName: 'Open money by group of requests', ...axis });
say(three, F.three.right, 7.0, 1.85, 5.6, 0.35, { bold: true, fontSize: 18, objectName: 'Right heading' });
three.addChart(pres.charts.BAR, [{ name: 'US$ million', labels: F.three.levels.map((x) => x.name), values: F.three.levels.map((x) => x.value) }], {
  x: 6.8, y: 2.2, w: 5.9, h: 3.2, barDir: 'bar', barGapWidthPct: 45, chartColors: [T.green], catAxisOrientation: 'maxMin', valAxisHidden: true, valGridLine: { style: 'none' }, catAxisLineShow: false, showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0.0', valAxisMinVal: 0, valAxisMaxVal: 24, altText: F.three.levelsAlt, objectName: 'Possible loss under three assumptions', ...axis });
box(three, 0.7, 5.6, 11.93, 1.1, T.bar, 'Meaning panel');
say(three, F.three.text, 0.95, 5.6, 11.45, 1.1, { valign: 'middle', objectName: 'Meaning' });

// 4. The purchases: five steps, and under them the three questions
pres.addSection({ title: 'Purchases' });
const four = add('Finding', 'Purchases', F.four.title, F.four.source, F.four.notes);
F.four.steps.forEach((name, i) => {
  const x = 0.7 + i * 2.44;
  four.addText(name, { x, y: 2.05, w: 2.17, h: 0.95, shape: pres.ShapeType.rect, fill: { color: T.paper }, line: { color: T.ink, width: 1.5 }, bold: true, fontSize: 16, color: T.ink, align: 'center', valign: 'middle', objectName: `Step ${i + 1}` });
  if (i) four.addShape(pres.ShapeType.line, { x: x - 0.27, y: 2.525, w: 0.27, h: 0, line: { color: T.green, width: 2.5, endArrowType: 'triangle' }, objectName: `Path ${i}` });
});
F.four.questions.forEach((q, i) => {
  const x = 0.7 + i * 4.08;
  box(four, x, 3.55, 3.77, 2.8, T.blush, `Question ${i + 1} panel`);
  say(four, q.name, x + 0.25, 3.78, 3.3, 0.65, { bold: true, fontSize: 18, objectName: `Question ${i + 1}` });
  say(four, q.amount, x + 0.25, 4.5, 3.3, 0.6, { bold: true, fontSize: 32, objectName: `Amount ${i + 1}` });
  say(four, q.text, x + 0.25, 5.2, 3.3, 1.0, { objectName: `Reason ${i + 1}` });
});

// 5. AI
pres.addSection({ title: 'AI' });
const five = add('Finding', 'AI', F.five.title, F.five.source, F.five.notes);
const cell = (text, o = {}) => ({ text, options: { fontSize: 16, color: T.ink, valign: 'middle', margin: [0.06, 0.15, 0.06, 0.15], border: [{ type: 'none' }, { type: 'none' }, { type: 'none' }, { type: 'none' }], ...o } });
five.addTable([
  F.five.head.map((x) => cell(x, { bold: true, color: T.paper, fill: { color: T.ink }, fontSize: 14 })),
  ...F.five.rows.map((r, i) => r.map((x, j) => cell(x, { bold: j === 0 || j === 3, fill: { color: j === 3 ? (F.five.ok[i] ? T.light : T.blush) : i % 2 ? T.paper : T.bar } }))),
], { x: 0.7, y: 1.95, w: 11.93, colW: [3.1, 1.7, 4.63, 2.5], rowH: [0.45, 1.0, 1.0, 1.0], objectName: 'Three uses of AI' });
box(five, 0.7, 5.65, 11.93, 1.05, T.bar, 'Rule panel');
say(five, F.five.text, 0.95, 5.65, 11.45, 1.05, { valign: 'middle', objectName: 'Rule' });

// 6. Decisions
pres.addSection({ title: 'Decisions' });
const six = add('Decision', 'Decisions', F.six.title, F.six.source, F.six.notes);
F.six.decisions.forEach((d, i) => {
  const x = 0.7 + i * 4.08;
  box(six, x, 1.95, 3.77, 4.25, T.paper, `Decision ${i + 1} panel`);
  say(six, d.name, x + 0.28, 2.22, 3.25, 1.3, { bold: true, fontSize: 24, objectName: `Decision ${i + 1}` });
  say(six, d.amount, x + 0.28, 3.68, 3.25, 0.55, { bold: true, fontSize: 28, color: T.green, objectName: `Size ${i + 1}` });
  say(six, [{ text: d.owner, options: { bold: true, breakLine: true } }, { text: d.text }], x + 0.28, 4.4, 3.25, 1.6, { objectName: `Owner and reason ${i + 1}` });
});

pres.writeFile({ fileName: process.argv[3] });
