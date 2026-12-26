// Reads one sheet of an Excel file (.xlsx) in the background and gives it back as text with commas. No library, no upload.
// An .xlsx file is a zip archive with XML files inside.
const utf8 = new TextDecoder();

function archive(buffer) {
  const v = new DataView(buffer);
  let end = buffer.byteLength - 22;
  while (end >= 0 && v.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error('This is not an .xlsx file. An old .xls file has to be saved again as .xlsx or CSV.');
  const files = new Map();
  let at = v.getUint32(end + 16, true);
  for (let i = v.getUint16(end + 10, true); i > 0; i--) {
    const [name, extra, note] = [v.getUint16(at + 28, true), v.getUint16(at + 30, true), v.getUint16(at + 32, true)];
    files.set(utf8.decode(new Uint8Array(buffer, at + 46, name)), { how: v.getUint16(at + 10, true), size: v.getUint32(at + 20, true), at: v.getUint32(at + 42, true) });
    at += 46 + name + extra + note;
  }
  return async (name) => {
    const f = files.get(name);
    if (!f) return '';
    const data = new Uint8Array(buffer, f.at + 30 + v.getUint16(f.at + 26, true) + v.getUint16(f.at + 28, true), f.size);
    if (f.how === 0) return utf8.decode(data);
    return new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
  };
}

const plain = (t) => t.replace(/&(?:lt|gt|quot|apos|amp|#(\d+)|#x([0-9a-f]+));/gi, (m, d, h) => (d ? String.fromCodePoint(d) : h ? String.fromCodePoint(parseInt(h, 16)) : { '&lt;': '<', '&gt;': '>', '&quot;': '"', '&apos;': "'", '&amp;': '&' }[m.toLowerCase()]));
const texts = (xml) => [...xml.replace(/<rPh[\s\S]*?<\/rPh>/g, '').matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map((m) => plain(m[1])).join('');
const attribute = (tag, name) => tag.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1];
const column = (cell) => [...cell.replace(/\d/g, '')].reduce((a, c) => a * 26 + c.charCodeAt(0) - 64, 0) - 1;

/** The cell formats that show a number as a date. */
function dates(styles) {
  const own = new Map([...styles.matchAll(/<numFmt\s[^>]*>/g)].map((m) => [attribute(m[0], 'numFmtId'), attribute(m[0], 'formatCode') ?? '']));
  const shown = (id) => (own.has(id) ? /[dmy]/i.test(own.get(id).replace(/"[^"]*"|\[[^\]]*\]|\\./g, '')) && !/^[^dy]*[hs][^dy]*$/i.test(own.get(id)) : (id >= 14 && id <= 17) || id == 22);
  return [...(styles.match(/<cellXfs[\s\S]*?<\/cellXfs>/)?.[0] ?? '').matchAll(/<xf\s[^>]*>/g)].map((m) => shown(attribute(m[0], 'numFmtId') ?? '0'));
}

onmessage = async ({ data: { buffer, sheet = 0 } }) => {
  try {
    const read = archive(buffer);
    const book = await read('xl/workbook.xml');
    const sheets = [...book.matchAll(/<sheet\s[^>]*>/g)].map((m) => ({ name: plain(attribute(m[0], 'name') ?? ''), id: attribute(m[0], 'r:id') }));
    if (!sheets.length) throw new Error('No sheet was found in this file.');
    const links = new Map([...(await read('xl/_rels/workbook.xml.rels')).matchAll(/<Relationship\s[^>]*>/g)].map((m) => [attribute(m[0], 'Id'), attribute(m[0], 'Target')]));
    const target = links.get(sheets[sheet].id) ?? 'worksheets/sheet1.xml';
    const [xml, shared, styles] = await Promise.all([read(target.startsWith('/') ? target.slice(1) : `xl/${target}`), read('xl/sharedStrings.xml'), read('xl/styles.xml')]);
    const words = [...shared.matchAll(/<si>([\s\S]*?)<\/si>|<si\/>/g)].map((m) => texts(m[1] ?? ''));
    const isDate = dates(styles);
    const start = /date1904="(?:1|true)"/.test(book) ? Date.UTC(1904, 0, 1) : Date.UTC(1899, 11, 30);
    const rows = [];
    let wide = 0;
    for (const [, row] of xml.matchAll(/<row(?:\s[^>]*)?>([\s\S]*?)<\/row>/g)) {
      const cells = [];
      let next = 0;
      for (const [, head, body = ''] of row.matchAll(/<c(\s[^>]*?)?(?:\/>|>([\s\S]*?)<\/c>)/g)) {
        const tag = head ?? '';
        const at = attribute(tag, 'r') ? column(attribute(tag, 'r')) : next;
        next = at + 1;
        const kind = attribute(tag, 't');
        const v = body.match(/<v(?:\s[^>]*)?>([\s\S]*?)<\/v>/)?.[1];
        let value = kind === 's' ? (words[v] ?? '') : kind === 'inlineStr' ? texts(body) : kind === 'e' ? '' : v === undefined ? '' : plain(v);
        if (!kind || kind === 'n') {
          if (value !== '' && isDate[attribute(tag, 's') ?? 0]) value = new Date(start + Math.floor(Number(value)) * 864e5).toISOString().slice(0, 10);
          else if (/e/i.test(value)) value = String(Number(value));
        }
        cells[at] = value;
      }
      wide = Math.max(wide, cells.length);
      if (cells.some((c) => c)) rows.push(cells);
    }
    const text = rows.map((r) => Array.from({ length: wide }, (_, i) => `"${String(r[i] ?? '').replaceAll('"', '""')}"`).join(',')).join('\n');
    postMessage({ text, sheets: sheets.map((s) => s.name) });
  } catch (e) {
    postMessage({ error: e.message });
  }
};
