// Words for numbers. Every sentence that the pages write by themselves goes through here.
const f0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const f1 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const n = (v) => f0.format(v);
export const one = (v) => f1.format(v);
export const usd = (v, sign = 'US$') => (Math.abs(v) >= 1e9 ? `${sign}${f1.format(v / 1e9)} billion` : Math.abs(v) >= 1e6 ? `${sign}${f1.format(v / 1e6)} million` : `${sign}${f0.format(v)}`);
export const exact = (v, sign = 'US$') => sign + new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v);
export const pct = (v, d = 0) => (v > 0 && v < 0.01 && d === 0 ? 'less than 1%' : v < 1 && v > 0.995 && d === 0 ? 'almost all' : `${(v * 100).toFixed(d)}%`);
export const many = (v, word, words = `${word}s`) => `${n(v)} ${v === 1 ? word : words}`;
export const days = (d) => (d < 60 ? many(Math.round(d), 'day') : d < 700 ? `${Math.round(d / 30.4)} months` : `${f1.format(d / 365.25)} years`);
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const day = (iso) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
export const month = (iso) => `${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;

/** The smallest number of items that together hold the share `goal` of the total. The list must be sorted, largest first. */
export function fewest(sorted, goal) {
  const total = sorted.reduce((a, b) => a + b, 0);
  let [k, sum] = [0, 0];
  while (k < sorted.length && sum < goal * total) sum += sorted[k++];
  return { k, share: total ? sum / total : 0, total };
}

const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
export { esc };

/** Writes a block: the main point first, then the reasons, then (closed) how the text was made. */
export function says(box, main, why = [], how = '') {
  const open = box.querySelector('details')?.open;
  box.innerHTML = `<p class="main-point">${esc(main)}</p>${why.filter(Boolean).map((w) => `<p>${esc(w)}</p>`).join('')}${how ? `<details${open ? ' open' : ''}><summary>How this text is made</summary><p class="small">${esc(how)}</p></details>` : ''}`;
}

export const $ = (q, from = document) => from.querySelector(q);
export const $$ = (q, from = document) => [...from.querySelectorAll(q)];
export const json = (url) => fetch(url).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${url}: ${r.status}`))));
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Reads and writes notes on this device only. A private window may refuse, and then nothing is kept. */
export const keep = {
  get(k, other) {
    try {
      return JSON.parse(localStorage.getItem(k)) ?? other;
    } catch {
      return other;
    }
  },
  set(k, v) {
    try {
      localStorage.setItem(k, JSON.stringify(v));
      return true;
    } catch {
      return false;
    }
  },
};

/** Charts are drawn in real pixels, so that their text is as large on a phone as on a desk. */
export const width = (box, most = 860) => Math.max(300, Math.min(most, box.clientWidth || most));
export function onResize(draw) {
  let [last, wait] = [innerWidth, 0];
  addEventListener('resize', () => {
    if (innerWidth === last) return;
    last = innerWidth;
    clearTimeout(wait);
    wait = setTimeout(draw, 160);
  });
}

/** Round steps for an axis from zero to `top`: at most four of them. */
export function ticks(top) {
  const raw = top / 4;
  const unit = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * unit).find((k) => k >= raw);
  const out = [];
  for (let v = step; v <= top * 1.0001; v += step) out.push(v);
  return out;
}
export const short = (v) => (v >= 1e6 ? `${Number((v / 1e6).toFixed(2))}M` : v >= 1e3 ? `${Number((v / 1e3).toFixed(1))}k` : `${Number(v.toFixed(1))}`);
