// The sheet with every invoice line. One dot holds one to six neighbouring lines, depending on the screen.
// This file only calculates and paints, so it can run in a background thread or, in an old browser, on the page itself.

const RGB = { pale: [214, 235, 221], pale2: [246, 251, 248], ink: [13, 51, 36], stop: [8, 107, 71], known: [74, 143, 208], blind: [191, 130, 16], ask: [222, 42, 120] };
export const HEX = ['#cfe6d7', '#086b47', '#4a8fd0', '#bf8210', '#de2a78'];

/** Four bits per line: three for the result, one that says whether a new invoice starts here. */
export const at = (packed, i) => (packed[i >> 1] >> ((i & 1) << 2)) & 7;
export const starts = (packed, i) => (packed[i >> 1] >> (((i & 1) << 2) + 3)) & 1;
/** A fixed pseudo-random number per invoice, so that the print looks the same on every visit. */
const grain = (i) => {
  let h = Math.imul(i ^ 0x9e3779b9, 0x85ebca6b);
  h ^= h >>> 13;
  return ((Math.imul(h, 0xc2b2ae35) >>> 24) & 255) / 255;
};

/** One dot holds a × b neighbouring lines: a side by side, b below each other. Takes the largest picture that fits. */
export function layout(lines, width, most) {
  let best = null;
  for (let a = 1; a < 16; a++)
    for (const b of [a, a + 1]) {
      const per = width * a;
      const height = Math.ceil(Math.ceil(lines / per) / b);
      if (height <= most && (!best || height > best.height)) best = { a, b, per, width, height, lines };
    }
  return best;
}
export const lineAt = (L, x, y) => y * L.b * L.per + x * L.a;
export const placeOf = (L, line) => ({ x: Math.floor((line % L.per) / L.a), y: Math.floor(line / L.per / L.b) });

const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/** Two pictures: `raw` is the sheet before anything is checked, `done` shows the result of every line. */
export function paint(packed, L, yearOf) {
  const { a, b, per, width, height, lines } = L;
  const raw = new Uint8ClampedArray(width * height * 4);
  const done = new Uint8ClampedArray(width * height * 4);
  const found = new Uint32Array(height * 2); // refused and open, per row of dots
  // All lines of one invoice share a tone, so an invoice with many lines shows as a dash.
  const tone = new Uint8Array(lines);
  for (let i = 0, t = 0; i < lines; i++) {
    if (starts(packed, i)) t = grain(i) * 255;
    tone[i] = t;
  }
  for (let y = 0; y < height; y++) {
    const band = yearOf(Math.min(lines - 1, y * b * per)) % 2 ? RGB.pale : RGB.pale2;
    for (let x = 0; x < width; x++) {
      let [seen, refused, top, dark] = [0, 0, 0, 0];
      for (let j = 0; j < b; j++) {
        const start = (y * b + j) * per + x * a;
        for (let i = start; i < start + a && i < lines; i++) {
          const c = at(packed, i);
          seen++;
          dark += tone[i];
          if (c === 1) refused++;
          if (c > top) top = c;
          if (c === 1) found[y * 2]++;
          else if (c === 4) found[y * 2 + 1]++;
        }
      }
      if (!seen) continue;
      const p = (y * width + x) * 4;
      const g = dark / seen / 255;
      const before = mix(band, RGB.ink, 0.05 + 0.6 * g ** 2.2);
      const after = top > 1 ? [RGB.known, RGB.blind, RGB.ask][top - 2] : mix(mix(band, RGB.ink, 0.05 * g), RGB.stop, refused ? 0.42 + 0.58 * (refused / seen) : 0);
      for (let c = 0; c < 3; c++) {
        raw[p + c] = before[c];
        done[p + c] = after[c];
      }
      raw[p + 3] = done[p + 3] = 255;
    }
  }
  return { raw, done, found };
}

/** Open questions are few, so each gets a mark that the eye can find. */
export function marks(ctx, L, open, size) {
  ctx.fillStyle = HEX[4];
  for (const line of open) {
    const { x, y } = placeOf(L, line);
    ctx.fillRect(x - size / 2, y - size / 2, size, size);
  }
}

export function ring(ctx, L, line, kind, r) {
  const { x, y } = placeOf(L, line);
  ctx.beginPath();
  ctx.arc(Math.min(L.width - r - 2, Math.max(r + 2, x)), Math.min(L.height - r - 2, Math.max(r + 2, y)), r, 0, Math.PI * 2);
  ctx.fillStyle = HEX[kind];
  ctx.fill();
  ctx.lineWidth = r * 0.32;
  ctx.strokeStyle = '#0d3324';
  ctx.stroke();
}

/** `times` samples of `size` lines each. Returns how many open questions every sample met. */
export function samples(packed, lines, size, times, random = Math.random) {
  const met = new Uint16Array(times);
  for (let t = 0; t < times; t++) for (let i = 0; i < size; i++) if (at(packed, Math.floor(random() * lines)) === 4) met[t]++;
  return met;
}

export class Sheet {
  constructor(canvas, packed, days, open, tell) {
    Object.assign(this, { canvas, packed, days, open, tell, state: 'raw', picked: [], run: 0 });
    this.lines = days.lines;
    this.ctx = canvas.getContext('2d');
    this.years = [];
    let last = '';
    days.days.forEach((d, i) => {
      if (d.slice(0, 4) !== last) this.years.push([Number((last = d.slice(0, 4))), days.first[i] - 1]);
    });
  }
  yearOf = (line) => {
    let y = this.years[0][0];
    for (const [year, first] of this.years) if (first <= line) y = year;
    return y;
  };
  size(width, most, dpr) {
    this.dpr = dpr;
    this.L = layout(this.lines, width, most);
    this.canvas.width = width;
    this.canvas.height = this.L.height;
    const p = paint(this.packed, this.L, this.yearOf);
    this.found = p.found;
    const make = (data) => {
      const c = typeof OffscreenCanvas === 'undefined' ? Object.assign(document.createElement('canvas'), { width, height: this.L.height }) : new OffscreenCanvas(width, this.L.height);
      c.getContext('2d').putImageData(new ImageData(data, width, this.L.height), 0, 0);
      return c;
    };
    this.raw = make(p.raw);
    this.done = make(p.done);
    marks(this.done.getContext('2d'), this.L, this.open.lines.map((l) => l - 1), Math.max(3, Math.round(2.4 * dpr)));
    this.tell({ kind: 'size', layout: this.L, years: this.years });
    this.draw();
  }
  draw(upTo) {
    const { ctx, L } = this;
    ctx.clearRect(0, 0, L.width, L.height);
    ctx.drawImage(this.state === 'done' && upTo === undefined ? this.done : this.raw, 0, 0);
    if (upTo !== undefined) {
      if (upTo > 0) ctx.drawImage(this.done, 0, 0, L.width, upTo, 0, 0, L.width, upTo);
      ctx.fillStyle = '#0d3324';
      ctx.fillRect(0, upTo, L.width, Math.max(1, Math.round(this.dpr * 1.5)));
    }
    if (this.state === 'sample') for (const [line, kind] of this.picked) ring(ctx, L, line, kind, 6.5 * this.dpr);
  }
  sample(size) {
    this.run++;
    this.picked = Array.from({ length: size }, () => Math.floor(Math.random() * this.lines)).map((l) => [l, at(this.packed, l)]);
    this.state = 'sample';
    this.draw();
    const count = [0, 0, 0, 0, 0];
    for (const [, k] of this.picked) count[k]++;
    this.tell({ kind: 'sample', size, count });
  }
  thousand(size, times) {
    const met = samples(this.packed, this.lines, size, times);
    const spread = [0, 0, 0, 0];
    for (const m of met) spread[Math.min(3, m)]++;
    this.tell({ kind: 'thousand', size, times, spread });
  }
  check(quick) {
    const run = ++this.run;
    const { L } = this;
    const money = new Float64Array(L.height);
    this.open.lines.forEach((l, i) => (money[placeOf(L, l - 1).y] += this.open.cents[i] / 100));
    const sum = { refused: 0, open: 0, money: 0, row: 0 };
    const count = (to) => {
      for (; sum.row < to; sum.row++) {
        sum.refused += this.found[sum.row * 2];
        sum.open += this.found[sum.row * 2 + 1];
        sum.money += money[sum.row];
      }
    };
    const end = () => {
      count(L.height);
      this.state = 'done';
      this.draw();
      this.tell({ kind: 'done', line: this.lines, refused: sum.refused, open: sum.open, money: sum.money });
    };
    if (quick) return end();
    const began = performance.now();
    const next = globalThis.requestAnimationFrame ?? ((f) => setTimeout(() => f(performance.now()), 16));
    let told = 0;
    const step = (now) => {
      if (run !== this.run) return;
      const t = Math.min(1, (now - began) / 2600);
      const row = Math.floor(L.height * t);
      if (t >= 1) return end();
      count(row);
      this.draw(row);
      if (now - told > 70) {
        told = now;
        this.tell({ kind: 'going', line: Math.min(this.lines, row * L.b * L.per), refused: sum.refused, open: sum.open, money: sum.money });
      }
      next(step);
    };
    next(step);
  }
  clear() {
    this.run++;
    this.state = 'raw';
    this.draw();
    this.tell({ kind: 'clear' });
  }
}
