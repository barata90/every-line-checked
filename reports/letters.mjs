// Fifty draft letters in one Word file, one page each. The text is the same as on the review desk.
//   python -m reports.files        (calls this file; needs node with docx, see reports/package.json)
import { createRequire } from 'node:module';
import fs from 'node:fs';
import { good, letter } from '../site/src/lib/letter.js';
import { exact, n, usd } from '../site/src/lib/say.js';

const { AlignmentType, BorderStyle, Document, Footer, HeadingLevel, Packer, PageNumber, Paragraph, ShadingType, Table, TableCell, TableRow, TextRun, WidthType } = createRequire(import.meta.url)('docx');
const [, , from, to] = process.argv;
const list = JSON.parse(fs.readFileSync(from, 'utf8'));
const [INK, SOFT, BAR] = ['0D3324', '4D665A', 'E6F3EA'];
const p = (text, o = {}) => new Paragraph({ spacing: { after: 160, line: 290 }, ...o, children: [new TextRun({ text, font: 'Arial', size: 22, color: '1D3A2E', ...o.run })] });
const written = list.filter(good).length;

const widths = [800, 1800, 1600, 1100, 1900, 1826];
const cell = (text, i, head, bar) => new TableCell({ width: { size: widths[i], type: WidthType.DXA }, margins: { top: 60, bottom: 60, left: 100, right: 100 }, shading: head || bar ? { type: ShadingType.CLEAR, color: 'auto', fill: head ? INK : BAR } : undefined, children: [new Paragraph({ alignment: i === 0 || i === 4 ? AlignmentType.RIGHT : AlignmentType.LEFT, children: [new TextRun({ text, font: 'Arial', size: 18, bold: head, color: head ? 'FFFFFF' : INK })] })] });
const none = { style: BorderStyle.NONE, size: 0, color: 'auto' };
const overview = new Table({
  columnWidths: widths, width: { size: widths.reduce((a, b) => a + b), type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none },
  rows: [['No.', 'Request', 'To', 'Year', 'Amount', 'First draft'], ...list.map((r) => [String(r.rank), r.request, r.sender === 'S' ? r.supplier : r.customer, String(r.year), usd(r.open_money), good(r) ? 'language model' : 'standard text'])].map((row, k) => new TableRow({ tableHeader: k === 0, cantSplit: true, children: row.map((t, i) => cell(t, i, k === 0, k % 2 === 1)) })),
});

const body = [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun('Fifty draft letters')] }),
  p('One letter for each request on the short list. They ask a question. They do not say that something is wrong.', { run: { size: 26, color: INK } }),
  new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun('Before you send a letter')] }),
  ...['Read it, change it, and sign it with your own name. Nothing here was sent.', 'Put the real names in. Suppliers, customers and requests carry codes, because a question is not a judgement.', 'If one supplier has several requests, put them into one letter.'].map((t) => p(t, { numbering: { reference: 'steps', level: 0 }, spacing: { after: 80, line: 290 } })),
  new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun('How the drafts were made')] }),
  p(`A small language model wrote ${written} of them. A program compared every number with the records, and a second AI read each draft. For the other ${list.length - written} the wording was not good enough, so they carry a standard text.`),
  p('The review desk shows the records behind each letter: every-line-checked.vercel.app/review'),
  new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun('All letters in this file')] }),
  overview,
  ...list.flatMap((r) => [
    new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(`${r.rank}. Question about funding request ${r.request}`)] }),
    p(`To: ${r.sender === 'S' ? `supplier ${r.supplier}` : `customer ${r.customer}`}`, { spacing: { after: 40 } }),
    p('From: [your name and office]', { spacing: { after: 40 } }),
    p('Date: [date]', { spacing: { after: 320 } }),
    ...letter(r).split('\n\n').map((t) => p(t)),
    p('This is a question. We have not made up our mind. If you see it differently, please tell us.', { spacing: { before: 120, after: 320, line: 290 } }),
    p('[Your name]'),
    p(`For the file: ${n(r.open_lines)} repeated ${r.open_lines === 1 ? 'line' : 'lines'}, ${exact(r.open_money)}. ${r.ask}`, { spacing: { before: 400 }, border: { top: { style: BorderStyle.SINGLE, size: 6, color: 'BCD6C5', space: 8 } }, run: { size: 18, color: SOFT } }),
  ]),
];

const style = (size, before, after) => ({ run: { font: 'Arial', size, bold: true, color: INK }, paragraph: { spacing: { before, after }, keepNext: true } });
const doc = new Document({
  creator: 'Amrin Barata', title: 'Every Line Checked: fifty draft letters', description: 'First drafts of letters with a question. A person reads, changes and signs each one.',
  styles: { default: { document: { run: { font: 'Arial', size: 22 } }, title: style(52, 0, 200), heading1: style(30, 0, 280), heading2: style(26, 320, 120) } },
  numbering: { config: [{ reference: 'steps', levels: [{ level: 0, format: 'decimal', text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 460, hanging: 460 } }, run: { font: 'Arial', color: INK, bold: true } } }] }] },
  sections: [{ properties: { page: { margin: { top: 1300, bottom: 1200, left: 1440, right: 1440 } } }, footers: { default: new Footer({ children: [new Paragraph({ children: [new TextRun({ children: ['Draft. Not sent. Page ', PageNumber.CURRENT], font: 'Arial', size: 16, color: SOFT })] })] }) }, children: body }],
});
fs.writeFileSync(to, await Packer.toBuffer(doc));
console.log(`${list.length} letters, ${written} by the model`);
