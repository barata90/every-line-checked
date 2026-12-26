// DuckDB in the browser. The database lives in a background thread, so a test on 400,000 lines never stops the page.
import * as duckdb from '@duckdb/duckdb-wasm';
import { json } from './say.js';

let started;

/** Starts the database once. `tell(share, text)` reports the progress of the download. */
export function engine(tell = () => {}) {
  started ??= (async () => {
    const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), new Worker('/duckdb/duckdb-browser-eh.worker.js'));
    await db.instantiate('/duckdb/duckdb-eh.wasm', null, (p) => tell(p.bytesTotal ? p.bytesLoaded / p.bytesTotal : 0, 'Loading the database'));
    await db.open({ path: ':memory:', query: { castBigIntToDouble: true, castDecimalToDouble: true } });
    // The part that reads Parquet files is a separate file. It is kept on this site, so nothing is fetched from elsewhere.
    const con = await db.connect();
    await con.query(`set custom_extension_repository = '${location.origin}/engine'`);
    await con.query('install parquet');
    await con.query('load parquet');
    await con.close();
    return db;
  })().catch((e) => {
    started = undefined;
    throw e;
  });
  return started;
}

async function download(url, tell) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  const size = Number(r.headers.get('content-length')) || 0;
  const [parts, reader] = [[], r.body.getReader()];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    got += value.length;
    tell(size ? Math.min(1, got / size) : 0, got);
  }
  const all = new Uint8Array(got);
  let at = 0;
  for (const p of parts) {
    all.set(p, at);
    at += p.length;
  }
  return all;
}

export const rows = (table) => table.toArray().map((r) => r.toJSON());

/** Money travels as whole cents and codes as running numbers. This turns both back into what the SQL files expect. */
const LINES = (file, year) => `create or replace table lines as select line::bigint as line, invoice, sender, supplier, customer, request, state, coalesce(other_year, ${year}) as year, rhythm, received, billed, delivered, last_day,
  (cost / 100)::decimal(18, 2) as cost, round(discount::double, 4) as discount, (asked / 100)::decimal(18, 2) as asked, (coalesce(paid, asked) / 100)::decimal(18, 2) as paid, coalesce(string_split(reasons, ' '), []) as reasons
  from read_parquet('${file}')`;
const AGREEMENTS = (file, year) => `create or replace table agreements as select request, supplier, customer, state, coalesce(other_year, ${year}) as year, (agreed / 100)::decimal(18, 2) as agreed, (per_month / 100)::decimal(18, 2) as per_month,
  months::double as months, (one_time / 100)::decimal(18, 2) as one_time, (paid / 100)::decimal(18, 2) as paid from read_parquet('${file}')`;

let loaded = null;
/** Loads one funding year and the totals. */
export async function year(y, tell = () => {}) {
  const db = await engine(tell);
  const con = await db.connect();
  if (loaded !== y) {
    loaded = null;
    const [a, b] = [`lines-${y}.parquet`, `agreements-${y}.parquet`];
    const first = await download(`/evidence/${a}`, (s) => tell(s * 0.8, `Loading the invoice lines of ${y}`));
    const second = await download(`/evidence/${b}`, (s) => tell(0.8 + s * 0.2, `Loading the agreements of ${y}`));
    await db.registerFileBuffer(a, first);
    await db.registerFileBuffer(b, second);
    tell(1, 'Preparing the tables');
    await con.query(LINES(a, y));
    await con.query(AGREEMENTS(b, y));
    for (const q of (await json('/data/setup.json'))['12_totals'].split(';')) if (q.replace(/--.*$/gm, '').trim()) await con.query(q);
    await db.dropFiles([a, b]);
    loaded = y;
  }
  return con;
}

/** Runs the text of a test file, exactly as it is kept in the repository. */
export async function script(con, sql) {
  for (const q of sql.split(/;\s*(?:\n|$)/)) if (q.replace(/--.*$/gm, '').trim()) await con.query(q);
}
