import { $, esc, exact, json, many, n, says } from './lib/say.js';
import { engine, rows } from './lib/engine.js';

/** Works out the fingerprint, the number of lines and the sum of one published file, and compares them with the list. */
async function run() {
  const [out, button, year] = [$('#ev-out'), $('#ev-run'), $('#ev-year').value];
  button.disabled = true;
  out.innerHTML = '<p>Loading the file</p><progress></progress>';
  try {
    const [list, files] = await Promise.all([json('/data/hashes.json'), json('/data/evidence.json')]);
    const name = `lines-${year}.parquet`;
    const r = await fetch(`/lines/${name}`, { cache: 'no-store' });
    if (!r.ok) throw new Error(`${name}: ${r.status}`);
    const buffer = await r.arrayBuffer();
    const found = [...new Uint8Array(await crypto.subtle.digest('SHA-256', buffer))].map((b) => b.toString(16).padStart(2, '0')).join('');
    out.innerHTML = '<p>Counting the lines</p><progress></progress>';
    const db = await engine();
    const con = await db.connect();
    await db.registerFileBuffer(name, new Uint8Array(buffer));
    const [got] = rows(await con.query(`select count(*) as n, sum(coalesce(paid, asked))::double / 100 as paid from read_parquet('${name}') where other_year is null`));
    await con.close();
    await db.dropFile(name);
    const want = files.find((f) => f.year === year);
    const checks = [
      ['Fingerprint (SHA-256)', `<code>${found.slice(0, 16)}…</code>`, `<code>${list[`lines/${name}`].sha256.slice(0, 16)}…</code>`, found === list[`lines/${name}`].sha256],
      ['Lines', n(got.n), n(want.lines), got.n === want.lines],
      ['Money paid', exact(got.paid), exact(want.paid), Math.abs(got.paid - want.paid) < 0.01],
    ];
    const ok = checks.every((c) => c[3]);
    out.innerHTML = `<div class="says"></div><div class="scroll" style="margin-top:18px"><table class="bars"><thead><tr><th>Check</th><th>Your browser</th><th>Published</th><th></th></tr></thead><tbody>${checks.map(([a, b, c, d]) => `<tr><td>${a}</td><td class="nb">${b}</td><td class="nb">${c}</td><td><span class="tag ${d ? 'stop' : 'ask'}">${d ? 'equal' : 'different'}</span></td></tr>`).join('')}</tbody></table></div>`;
    says($('.says', out), ok ? 'The file is the published one, to the last character.' : 'This file differs from the published one.', [ok ? `${many(got.n, 'line')} were counted on your computer.` : 'Do not use it. Load the page again, and tell me if the difference stays.']);
  } catch (e) {
    out.innerHTML = `<div class="says"><p class="main-point">The check could not run here.</p><p>${esc(e.message)}</p></div>`;
  }
  button.disabled = false;
}
$('#ev-run').addEventListener('click', run);
