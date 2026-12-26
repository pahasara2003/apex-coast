// node test/physics.mjs : the car must behave like a car
import assert from 'node:assert/strict'; import fs from 'node:fs';
import { buildTrack, HW, EDGE } from '../js/track.js';
const WALL = HW + EDGE;
import { Car, Driver, collide, keySteer, shapeOf, AXLES, CG, H } from '../js/physics.js';
const T = buildTrack(), only = process.argv[2], ok = (n, f) => { if (only && !n.includes(only)) return; console.log('ok  ', n, '->', f() ?? ''); };
const run = (c, s, f) => { for (let t = 0; t < s; t += H) { f?.(t); c.step(); assert(Number.isFinite(c.p.x + c.v.x + c.w.x + c.q.x), 'NaN'); } };
const hold = c => { const k = c.idx; c.in.steer = 0; };

ok('parked car stays put', () => { const c = new Car(T); c.reset(T.startS, 2); const x = c.p.clone(); run(c, 4); assert(c.p.distanceTo(x) < .25, c.p.distanceTo(x)); assert(c.v.length() < .05); return `${(c.p.distanceTo(x) * 100).toFixed(1)} cm, comp ${c.wheels.map(w => w.comp.toFixed(3))}`; });
ok('acceleration and top speed', () => {
  const c = new Car(T), D = new Driver(c, 9); c.reset(T.startS - 300, 0); let t100 = 0, t200 = 0, top = 0; const g = [];
  run(c, 14, t => { D.update(H, []); c.in.gas = 1; c.in.brake = 0; c.in.nitro = false; if (!t100 && c.kmh >= 100) t100 = t; if (!t200 && c.kmh >= 200) t200 = t; if (c.s < 900 || c.s > 4000) top = Math.max(top, c.kmh); });
  assert(t100 > 2 && t100 < 4, '0-100 ' + t100); assert(t200 > 5 && t200 < 11, '0-200 ' + t200); return `0-100 ${t100.toFixed(2)} s, 0-200 ${t200.toFixed(2)} s, reached ${top | 0} km/h`;
});
ok('braking', () => { const c = new Car(T); c.reset(T.startS, 0, 55.5); const s = c.p.clone(); let t = 0; while (c.fwd > .5 && t < 12) { c.in.brake = 1; c.step(); t += H; } const d = c.p.distanceTo(s); assert(d > 80 && d < 160, d); return `200-0 in ${d | 0} m, ${t.toFixed(1)} s`; });
ok('clean AI lap', () => {
  const c = new Car(T), D = new Driver(c, .97); c.reset(T.startS, 0, 40); let dist = 0, t = 0, walls = 0, up = 1, alat = 0, air = 0;
  while (dist < T.len && t < T.len / 25) { D.update(H, []); c.step(); dist += c.advance; t += H; walls += c.hits.filter(h => h.kind === 'wall').length; c.hits.length = 0; up = Math.min(up, c.up); alat = Math.max(alat, Math.abs(c.fwd * c.w.y)); }
  assert(dist >= T.len, `lap not finished, at ${c.s | 0} m`); assert(up > .8); assert(walls < 400, 'wall contacts ' + walls); return `${t.toFixed(1)} s, wall contact frames ${walls}, peak ${(alat / 9.81).toFixed(2)} g`;
});
ok('ramp jump lands on its wheels', () => {
  const o = []; for (const r of T.ramps) for (const v of [30, 55, 80]) { const c = new Car(T); c.reset(r.s - 25, r.d, v); let air = 0, up = 1; run(c, 4.5, () => { c.in.gas = .6; air = Math.max(air, c.air); up = Math.min(up, c.up); }); assert(c.up > .85, `ends upright ${c.up}`); assert(up > .6, `min up ${up}`); o.push(`${v * 3.6 | 0} km/h: ${air.toFixed(2)} s`); } return o.join(', ');
});
ok('drift holds an angle and keeps speed', () => {
  const c = new Car(T); let s = 0; while (Math.abs(T.kappa[s]) < .009) s++; c.reset(s * T.ds - 20, 0, 46); const dir = Math.sign(T.kappa[s]); let b = 0, bmax = 0, k = 0;
  run(c, 3, t => { c.in.gas = 1; c.in.hand = t < .35; c.in.steer = dir * .8; if (t > .8) { b += Math.abs(c.beta); k++; } bmax = Math.max(bmax, Math.abs(c.beta)); });
  assert(b / k > .15, 'mean angle ' + b / k); assert(bmax < 1.15, 'spun ' + bmax); assert(c.fwd > 18, 'speed ' + c.fwd); return `mean ${(b / k * 57.3).toFixed(0)} deg, max ${(bmax * 57.3).toFixed(0)} deg, exit ${c.kmh | 0} km/h`;
});
ok('random inputs never escape or explode', () => {
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, cars = Array.from({ length: 6 }, (_, i) => { const c = new Car(T); c.reset(i * 700, 0, 30); return c; }); let mx = 0, resets = 0;
  for (let t = 0; t < 30; t += H) for (const c of cars) { if (rnd() < .01) Object.assign(c.in, { steer: rnd() * 2 - 1, gas: rnd(), brake: rnd() > .8 ? 1 : 0, hand: rnd() > .85, nitro: rnd() > .5 }); c.step(); c.hits.length = 0; if (c.stuck > 1.6) { c.reset(c.s, 0); resets++; } mx = Math.max(mx, Math.abs(c.d)); assert(c.v.length() < 160 && Number.isFinite(c.p.y)); }
  assert(mx < WALL + 1, mx); return `max |d| ${mx.toFixed(2)} of ${WALL}, resets ${resets}`;
});
ok('six-car pack finishes a lap', () => {
  const cars = Array.from({ length: 6 }, (_, i) => { const c = new Car(T); c.reset(T.startS - i * 9, i % 2 ? 2.6 : -2.6); c.dist = 0; return c; }), D = cars.map((c, i) => new Driver(c, .98 - i * .015)); let t = 0, bumps = 0, resets = 0;
  while (t < T.len / 30 && cars.some(c => c.dist < T.len)) { cars.forEach((c, i) => { D[i].update(H, cars); c.step(); c.dist += c.advance; c.hits.length = 0; if (c.stuck > 2) { c.reset(c.s, 0); resets++; } if (c.dist >= T.len && !c.t) c.t = t; }); for (let i = 0; i < 6; i++) for (let j = i + 1; j < 6; j++) if (collide(cars[i], cars[j]) > 1) bumps++; t += H; }
  assert(cars.every(c => c.t), 'unfinished: ' + cars.map(c => c.dist | 0)); return `laps ${cars.map(c => c.t.toFixed(1))}, bumps ${bumps}, resets ${resets}`;
});
ok('five cars at race speed go round one that stands on the road', () => {
  let hits = 0, slowest = 1e9, n = 0, late = 0;
  for (const s of [500, 1500, 3300, 4300, 5600, 7000, 8000]) for (const d of [-4, 0, 3]) { const stop = new Car(T); stop.reset(s, d); stop.in = { steer: 0, gas: 0, brake: 1, hand: true, nitro: false }; const pack = [0, 1, 2, 3, 4].map(i => { const c = new Car(T); c.reset((s - 260 - i * 11 + T.len) % T.len, i % 2 ? 2.4 : -2.4, 45); return c; }), all = [stop, ...pack], D = pack.map((c, i) => new Driver(c, 1 - i * .015)); n++;
    for (let t = 0; t < 14; t += H) { D.forEach(x => x.update(H, all)); for (const c of all) c.step(); for (let i = 0; i < 6; i++) for (let j = i + 1; j < 6; j++) if (collide(all[i], all[j]) > .6 && !i) hits++; for (const c of pack) slowest = Math.min(slowest, c.fwd); }
    late += pack.filter(c => ((c.s - s) + T.len * 1.5) % T.len - T.len / 2 < 20).length; }
  assert(hits < 9 && slowest > 10 && late === 0, `${hits} knocks, ${late} cars held up in ${n} places, slowest ${(slowest * 3.6).toFixed(0)} km/h`); return `${n} places, ${hits} frames of touching, slowest ${(slowest * 3.6).toFixed(0)} km/h`;
});
ok('playable on a keyboard: a person tapping keys', () => {        // on/off keys, decisions only 6 times a second
  const o = []; for (const skill of [.85, .97]) {
    const c = new Car(T), D = new Driver(c, skill); c.reset(T.startS, 0, 30); let st = 0, t = 0, dist = 0, hit = new Set, resets = 0, k = 0, key = 0, gas = 1, brake = 0;
    while (dist < T.len && t < T.len / 25) {
      if (k++ % 40 === 0) { D.update(.16, []); const s = c.in.steer; key = Math.abs(s) < .16 || (Math.abs(st) > Math.abs(s) + .12 && st * s > 0) ? 0 : Math.sign(s); gas = c.in.gas > .25 ? 1 : 0; brake = c.in.brake > .3 ? 1 : 0; }
      Object.assign(c.in, { gas, brake, nitro: false, hand: false }); if (k % 4 === 0) st = keySteer(c, key, st, H * 4); c.in.steer = st; c.step(); dist += c.advance; t += H; for (const h of c.hits) if (h.kind === 'wall' && h.power > 2) hit.add(Math.round(c.s / 60)); c.hits.length = 0; if (c.stuck > 1.7) { c.reset(c.s, 0, 14); resets++; }
    } assert(dist >= T.len, 'unfinished'); assert.equal(resets, 0); assert(hit.size <= 2, 'hard wall hits ' + hit.size); o.push(`${t.toFixed(1)} s with ${hit.size} knocks`); } return o.join(', ');
});
ok('keys up: the car follows the road', () => { const c = new Car(T); c.reset(T.startS, 2, 35); let st = 0, m = 0, k = 0; run(c, 25, () => { c.in.gas = c.fwd < 35 ? .7 : 0; if (k++ % 4 === 0) st = keySteer(c, 0, st, H * 4); c.in.steer = st; for (const h of c.hits) m = Math.max(m, h.kind === 'wall' ? h.power : 0); c.hits.length = 0; }); assert(m < 3, 'hit wall at ' + m); return `25 s hands-off at ${c.kmh | 0} km/h, hardest touch ${m.toFixed(1)} m/s`; });
ok('clipping a ramp with one side does not end on the roof', () => {
  let worst = 1; for (const r of T.ramps) for (const v of [40, 60, 78]) for (const e of [-1, 1]) { const c = new Car(T); c.reset(r.s - 8, r.d + e * r.hw, v); run(c, 3, () => { c.in.gas = .5; }); worst = Math.min(worst, c.up); assert(c.up > .8, `ramp ${r.s | 0} at ${v} m/s ends at ${c.up.toFixed(2)}`); } return `worst upright ${worst.toFixed(2)}`;
});
ok('the bodywork stays on the road side of every barrier', () => {
  const body = [[1.13, -1.7], [1.13, 0], [1.13, 2.05], [.84, -1.9], [.65, 2.47]], P = new (new Car(T).p.constructor)(), g = {}; let worst = 0;
  for (const s of [700, 1200, 2720, 4200, 6100, 8300]) for (const e of [-1, 1]) for (const [turn, v] of [[.12, 60], [.5, 45], [.9, 35], [1.5, 22]]) { const c = new Car(T); c.reset(s, e * (T.halfAt(s) - 1), v); const q = c.q.clone().setFromAxisAngle(P.clone().set(0, 1, 0), -e * turn); c.q.premultiply(q); c.v.applyQuaternion(q); c.in.gas = 1;
    run(c, 1.2, t => { if (t) for (const [x, z] of body) for (const k of [-1, 1]) { P.set(x * k, 0, z).applyQuaternion(c.q).add(c.p); T.ground(P.x, P.z, c.idx, g); worst = Math.max(worst, Math.abs(g.d) - g.w - EDGE); } }); }
  assert(worst < .04, `${(worst * 100).toFixed(1)} cm into the wall`); return `deepest ${(worst * 100).toFixed(1)} cm`;
});
ok('hitting a banked corner barrier does not launch the car', () => {
  const V = new Car(T).p.constructor, Q = new Car(T).q.constructor, P = new V(), g = {}; let top = 0, up = 1, pinch = 0;
  for (const [s, e] of [[1110, -1], [3780, -1], [4110, 1], [4230, 1], [6630, 1]]) {
    const c = new Car(T); c.reset(s, e * (T.halfAt(s) - 1.2), 55); T.ground(c.p.x, c.p.z, c.idx, g); const u = new V(g.nx, g.ny, g.nz);
    c.q.premultiply(new Q().setFromUnitVectors(new V(0, 1, 0), u)).premultiply(new Q().setFromAxisAngle(u, -e * 1.1)); c.v.set(0, 0, 1).applyQuaternion(c.q).multiplyScalar(55); c.p.y = g.h + CG; c.in.gas = 1; c.in.steer = e * .9;
    run(c, 1.2, () => { T.ground(c.p.x, c.p.z, c.idx, g); top = Math.max(top, c.p.y - g.h); up = Math.min(up, c.up); });
  }
  const a = new Car(T), b = new Car(T); a.reset(4230, T.halfAt(4230) + EDGE - 1.15, 40); b.reset(4230, T.halfAt(4230) + EDGE - 3.2, 40); const q = new Q().setFromAxisAngle(new V(0, 1, 0), -.35); b.q.premultiply(q); b.v.applyQuaternion(q); a.in.gas = b.in.gas = 1; b.in.steer = 1;
  for (let t = 0; t < 1; t += H) { a.step(); b.step(); collide(a, b); for (const [x, z] of a.shape.side) for (const k of [-1, 1]) { P.set(x * k, 0, z).applyQuaternion(a.q).add(a.p); T.ground(P.x, P.z, a.idx, g); pinch = Math.max(pinch, Math.abs(g.d) - g.w - EDGE); } }
  assert(top < .7 && up > .95, `peak ${(top).toFixed(2)} m, min up ${up.toFixed(3)}`); assert(pinch < .04, `pinched ${(pinch * 100).toFixed(1)} cm past wall`);
  return `peak ${(top * 100).toFixed(0)} cm above road, min up ${up.toFixed(3)}, pinch ${(pinch * 100).toFixed(1)} cm`;
});
// The light bodies as the game loads them: x y z in metres from the middle between the axles
const dir = new URL('../assets/cars/', import.meta.url), points = id => { const b = fs.readFileSync(new URL(id + '_lo.glb', dir)), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), node = j.nodes.find(q => q.name === 'body_lo'); return j.meshes[node.mesh].primitives.map(p => { const a = j.accessors[p.attributes.POSITION], v = j.bufferViews[a.bufferView], out = []; assert.equal(a.componentType, 5122); for (let i = 0; i < a.count; i++) for (let k = 0; k < 3; k++) out.push(b.readInt16LE(28 + n + v.byteOffset + (a.byteOffset || 0) + i * v.byteStride + k * 2) / 32767 * node.scale[k] + node.translation[k]); return out; }); };
for (const k of JSON.parse(fs.readFileSync(new URL('cars.json', dir)))) ok(`bodywork of ${k.id}`, () => {
  const all = points(k.id), S = shapeOf(k, all), low = []; for (const p of all) for (let i = 0; i < p.length; i += 3) if (p[i + 1] < .78 && Math.abs(p[i]) < k.width / 2 + .03) low.push([p[i], p[i + 2] + AXLES]);
  assert(Math.abs(S.half[0] * 2 - k.width) < .12, `width ${S.half[0] * 2}`); assert(Math.abs(S.half[1] * 2 - k.length) < .25, `length ${S.half[1] * 2}`); let worst = 0, spare = 0; for (let d = 0; d < 360; d += 2) { const x = Math.cos(d / 57.3), z = Math.sin(d / 57.3), far = l => l.reduce((m, [a, b]) => Math.max(m, Math.abs(a * x) + b * z), -9); worst = Math.max(worst, far(low) - far(S.side)); spare = Math.max(spare, far(S.side) - far(low)); } assert(worst < .05 && spare < .16, `${(worst * 100).toFixed(1)} cm of the body outside the outline, ${(spare * 100).toFixed(1)} cm of air inside`);
  let clear = 9; for (const p of all) for (let i = 0; i < p.length; i += 3) { const dz = p[i + 2] + AXLES - S.cam[1]; if (Math.abs(p[i]) < .8 && dz >= -.1 && dz <= .3) clear = Math.min(clear, S.cam[0] - (p[i + 1] - CG + Math.max(0, dz) * 1.1)); } assert(clear > .04, `POV camera too close to body (${(clear * 100).toFixed(1)} cm)`);
  for (const [gap, hit] of [[.02, false], [-.02, true]]) { const a = new Car(T), b = new Car(T); a.shape = S; a.reset(400, 0, 30); b.reset(400, a.shape.half[0] + b.shape.half[0] + gap, 30); const x = b.p.clone(); collide(a, b); assert.equal(b.p.distanceTo(x) > 0, hit, 'touches where the paint is'); }
  const c = new Car(T); c.shape = S; c.reset(T.startS, 0, 20); run(c, .5); const w = c.wheels, at = (i, j) => Math.hypot(w[i].x - w[j].x, w[i].y - w[j].y, w[i].z - w[j].z); assert(Math.abs(at(0, 1) - 2 * k.front.x) < .02 && Math.abs(at(2, 3) - 2 * k.rear.x) < .02, 'tyre marks as far apart as the tyres'); assert(Math.abs(at(0, 2) - Math.hypot(k.wheelbase, k.front.x - k.rear.x)) < .03, 'and as far as the axles');
  return `box ${(S.half[0] * 2).toFixed(2)} x ${(S.half[1] * 2).toFixed(2)} m, outline at most ${(spare * 100).toFixed(0)} cm outside the body`;
});
