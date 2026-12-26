// node test/timing.mjs : sectors, laps, gaps, delta and the place chart, with two cars at known speeds
import assert from 'node:assert/strict'; import { Timing, fmt } from '../js/timing.js';
const run = (record, va = 50, vb = 40) => { const T = new Timing(4000, [1000, 2500]), a = { fwd: va, prog: -10 }, b = { fwd: vb, prog: -5 }, cars = [a, b], ev = []; T.record = record; T.reset(cars, 2); let clock = 0, gap = 0, delta = null;
  while (!b.time) { clock += 1 / 240; for (const c of cars) { c.prog += c.fwd / 240; const e = T.step(c, clock); if (e) { ev.push([c, e]); if (c === a && e.record) T.record = e.record; } } if (!gap && b.prog >= 2000) gap = T.gap(a, b, clock); if (delta === null && a.prog > 6000) delta = T.delta(a, clock); } return { T, a, b, ev, gap, delta, cars }; };
const near = (x, y, e = .02) => assert(Math.abs(x - y) < e, `${x} is not ${y}`), { T, a, b, ev, gap, delta, cars } = run(null);
near(a.done[0], 80.2); near(a.done[1], 80); near(a.time, 160.2); near(b.time, 200.125); assert.equal(ev.length, 12); near(a.sec[1], 30); near(b.sec[2], 37.5);
near(gap, 2005 / 40 - 2010 / 50); near(T.gap(a, b, 0), b.time - a.time); near(delta, -.2); near(T.record.lap, 80); assert.equal(T.fast.car, a);
assert.equal(T.grade(a, 1, a.sec[1]), 'best'); assert.equal(T.grade(b, 1, b.sec[1] + 9), 'slow'); assert.equal(T.order(cars)[0], a);
const h = T.history(cars); assert.equal(h[0].at(-1)[1], 1); assert.equal(h[1].at(-1)[1], 2); assert.equal(h[1][0][1], 1, 'the car that started ahead led at the line');
near(run(T.record, 45).delta, 6000 / 45 + .222 - 4000 / 45 - .222 - 40, .3); assert.equal(fmt(83.4567), '1:23.457'); assert.equal(fmt(5, 1), '0:05.0'); { const T = new Timing(4010, [1000, 2500]), P = [-10, -10, -40].map(prog => ({ fwd: 50, prog })); T.reset(P, 1); let clock = 0, push = .3; while (P.some(c => !c.time)) { clock += 1 / 240; P.forEach((c, i) => { c.prog += c.fwd / 240; if (i === 1 && c.prog > 4004) { c.prog += push; push = 0; } T.step(c, clock); }); }      // side by side at every post, a nose ahead on the line
  assert(P[1].time < P[0].time && P[0].time - P[1].time < .02); const q = T.history(P); assert.deepEqual(q.map(r => r.at(-1)[1]), [2, 1, 3], 'the chart ends with the result'); assert.deepEqual(q.map(r => r[0][1]).sort(), [1, 2, 3], 'no place is given twice'); }
console.log('ok   sectors, laps, gaps, delta, places');
