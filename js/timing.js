// Race timing. Notes when each car passes a post every 20 m, so gaps, sectors and deltas are measured times and not guesses from distance.
const STEP = 20, BACK = 60;                                                                                    // BACK: the grid stands behind the start line
export const fmt = (t, d = 3) => `${Math.floor(t / 60)}:${(t % 60).toFixed(d).padStart(d + 3, '0')}`;

export class Timing {
  constructor(len, cuts) { this.len = len; this.cuts = [...cuts, len]; this.record = null; }                    // cuts: where sectors 1 and 2 end, in metres from the start line
  reset(cars, laps) {
    this.laps = laps; this.best = [Infinity, Infinity, Infinity]; this.fast = { t: Infinity, car: null };
    for (const c of cars) Object.assign(c, { tr: new Float32Array(Math.ceil((this.len * laps + BACK) / STEP) + 2), k: -1, sec: [], done: [], mark: 0, lapStart: 0, lap: 0, time: 0, best: 0, top: 0 });
  }
  // Call after every move. Returns what was just completed: { sector, t } and, at the line, { lap, fastest, record }. Cars marked far are driven in another browser, which sends its own sector times.
  step(c, clock) {
    const k = Math.min(c.tr.length - 1, Math.floor((c.prog + BACK) / STEP)); while (c.k < k) c.tr[++c.k] = clock; if (c.time) return null; c.top = Math.max(c.top, c.fwd);
    return c.far || c.prog < c.lap * this.len + this.cuts[c.sec.length % 3] ? null : this.split(c, clock);
  }
  split(c, clock) {
    const n = c.sec.length % 3, t = clock - c.mark, ev = { sector: n, t }; c.mark = clock; c.sec.push(t); this.best[n] = Math.min(this.best[n], t); if (n < 2) return ev;
    ev.lap = clock - c.lapStart; c.done.push(ev.lap); c.best = Math.min(...c.done); if (ev.lap < this.fast.t) { this.fast = { t: ev.lap, car: c }; ev.fastest = true; }
    if (!this.record || ev.lap < this.record.lap) ev.record = { lap: ev.lap, sec: c.sec.slice(-3), tr: Array.from({ length: Math.floor(this.len / STEP) + 1 }, (_, i) => +(this.at(c, c.lap * this.len + i * STEP) - c.lapStart).toFixed(3)) };
    c.lapStart = clock; if (++c.lap >= this.laps) c.time = clock; return ev;
  }
  at(c, prog) { const x = Math.max(0, (prog + BACK) / STEP), i = Math.min(Math.floor(x), c.k), j = Math.min(i + 1, c.k); return c.tr[i] + (c.tr[j] - c.tr[i]) * Math.min(1, x - i); }   // when the car was there
  gap(ahead, behind, clock) {                                                                                  // seconds the second car is behind the first
    if (behind.time) return behind.time - ahead.time; const x = Math.floor((behind.prog + BACK) / STEP);
    return ahead.k > x ? Math.max(0, clock - this.at(ahead, behind.prog)) : Math.max(0, ahead.prog - behind.prog) / Math.max(5, behind.fwd);
  }
  delta(c, clock) { const d = c.prog - c.lap * this.len, r = this.record?.tr; if (!r || d < 0 || c.time) return null; const x = Math.min(r.length - 1.001, d / STEP), i = Math.floor(x); return clock - c.lapStart - (r[i] + (r[i + 1] - r[i]) * (x - i)); }
  grade(c, n, t) { return t <= this.best[n] + 1e-6 ? 'best' : t <= Math.min(this.record?.sec[n] ?? Infinity, ...c.sec.filter((_, i) => i % 3 === n)) + 1e-6 ? 'own' : 'slow'; }                  // purple, green or yellow, as on a timing screen
  order(cars) { return [...cars].sort((a, b) => (a.time || 1e9) - (b.time || 1e9) || b.prog - a.prog); }
  // Places through the race for the chart: one row per car, [distance, place] wherever the place changes. Cars that pass a post in the same instant stand as in the running order, and the last point is the result itself
  history(cars) {
    const last = Math.floor((this.len * this.laps + BACK) / STEP), rows = cars.map(() => []), rank = new Map(this.order(cars).map((c, i) => [c, i])); for (let k = Math.ceil(BACK / STEP); k <= last; k += 2) cars.forEach((c, i) => { if (c.k < k) return; const place = 1 + cars.filter(o => o !== c && o.k >= k && (o.tr[k] < c.tr[k] || o.tr[k] === c.tr[k] && rank.get(o) < rank.get(c))).length, r = rows[i], p = r.at(-1), x = k * STEP - BACK; if (!p || p[1] !== place || k + 2 > last) { if (p && p[1] !== place) r.push([x - 2 * STEP, p[1]]); r.push([x, place]); } });
    cars.forEach((c, i) => { if (c.time && rows[i].length) rows[i].push([this.len * this.laps, rank.get(c) + 1]); }); return rows;
  }
}
