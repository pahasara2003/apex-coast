// The island circuit as pure maths: road spline, banking, ramps, terrain height, racing line. No rendering, so node can test it.
import { Vector3, CatmullRomCurve3 } from '../vendor/three.module.min.js';

export const HW = 7, EDGE = 1.7;                 // usual half road width, and how far past the edge the barrier stands (m)
export const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const hash = (i, j) => { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263) | 0; h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
export function noise(x, y) {
  const i = Math.floor(x), j = Math.floor(y), u = smooth(0, 1, x - i), v = smooth(0, 1, y - j);
  return lerp(lerp(hash(i, j), hash(i + 1, j), u), lerp(hash(i, j + 1), hash(i + 1, j + 1), u), v);
}
export function fbm(x, y, oct = 5) { let a = .5, s = 0; for (let o = 0; o < oct; o++) { s += a * noise(x, y); x = x * 2.03 + 17; y = y * 2.03 + 31; a *= .5; } return s; }
export const ridged = (x, y) => { let a = .5, s = 0; for (let o = 0; o < 5; o++) { s += a * (1 - Math.abs(2 * noise(x, y) - 1)); const t = x * 1.68 - y * 1.26 + 9; y = x * 1.26 + y * 1.68 + 5; x = t; a *= .5; } return s; };      // each octave is turned, which hides the noise grid

// What the land does beside each kind of road. wall/reach: slope right beside it; far/ridge: hills and peaks further in; roll: gentle swells;
// out0..out1: where the seaward side starts falling and where it meets the water. [a, b] pairs vary along the road.
const LAND = {
  C: { wall: [9, 46], reach: [26, 13], far: 30, ridge: 330, roll: 0, out0: 0, out1: [16, 85], half: 7 },          // cliff coast
  M: { wall: [12, 48], reach: [24, 13], far: 40, ridge: 330, roll: 10, out0: 12, out1: [190, 260], half: 7 },     // mountain pass
  P: { wall: [0, 9], reach: [30, 20], far: 14, ridge: 90, roll: 16, out0: 24, out1: [280, 340], half: 7 },        // hairpins
  F: { wall: [0, 1.5], reach: [30, 30], far: 8, ridge: 26, roll: 34, out0: 250, out1: [400, 460], half: 7 },      // farmland
  H: { wall: [-1.5, 4], reach: [30, 18], far: 16, ridge: 110, roll: 12, out0: 55, out1: [120, 170], half: 11 },   // highway
  V: { wall: [1, 7], reach: [40, 30], far: 26, ridge: 150, roll: 4, out0: 13, out1: [24, 34], half: 7 } };        // harbour town

// x, z, height, land. Driven in this order; the sea side is always on the left, the island on the right.
const PTS = [[300, 690, 9, 'V'], [60, 702, 9, 'C'], [-190, 690, 10, 'C'], [-400, 640, 14, 'C'], [-560, 510, 24, 'C'], [-610, 340, 34, 'C'], [-545, 185, 42, 'C'], [-580, 30, 46, 'C'], [-705, -80, 44, 'C'],
  [-745, -245, 36, 'C'], [-650, -400, 28, 'C'], [-470, -465, 24, 'C'], [-290, -495, 22, 'C'], [-110, -560, 22, 'C'], [60, -650, 26, 'C'], [250, -675, 32, 'C'], [430, -645, 40, 'C'], [610, -600, 50, 'C'],
  [780, -630, 62, 'M'], [940, -600, 76, 'P'], [1050, -500, 88, 'P'], [1010, -395, 98, 'P'], [890, -375, 107, 'P'], [785, -330, 115, 'P'], [775, -225, 124, 'P'], [890, -165, 133, 'P'], [1050, -185, 142, 'M'], [1210, -150, 147, 'M'],
  [1370, -185, 137, 'M'], [1520, -145, 117, 'M'], [1660, -55, 95, 'M'], [1800, 20, 73, 'F'], [1955, 34, 55, 'F'], [2100, 12, 43, 'F'], [2245, -10, 36, 'F'], [2385, 42, 33, 'F'], [2450, 170, 31, 'F'], [2428, 300, 30, 'F'], [2350, 390, 28, 'F'],
  [2215, 465, 27, 'F'], [2140, 575, 25, 'F'], [2185, 705, 23, 'F'], [2120, 835, 21, 'H'], [1970, 905, 19, 'H'], [1750, 920, 18, 'H'], [1500, 890, 18, 'H'], [1250, 848, 17, 'H'], [1000, 832, 15, 'H'], [780, 822, 12, 'H'], [610, 775, 10, 'V'], [455, 715, 9, 'V']];

export function buildTrack() {
  const curve = new CatmullRomCurve3(PTS.map(p => new Vector3(p[0], p[2], p[1])), true, 'centripetal');
  curve.arcLengthDivisions = 9000;
  const len = curve.getLength(), n = Math.round(len / 2), ds = len / n;
  const F = () => new Float32Array(n), px = F(), py = F(), pz = F(), tx = F(), tz = F(), rx = F(), rz = F(), grade = F(), kappa = F(), bank = F(), half = F();
  const v = new Vector3();
  for (let i = 0; i < n; i++) { curve.getPointAt(i / n, v); px[i] = v.x; py[i] = v.y; pz[i] = v.z; }
  const blur = (a, r, k) => { for (; k--;) { const b = a.slice(); for (let i = 0; i < n; i++) { let s = 0; for (let j = -r; j <= r; j++) s += b[(i + j + n) % n]; a[i] = s / (2 * r + 1); } } };
  blur(py, 12, 2);
  for (let i = 0; i < n; i++) {
    const a = (i + n - 1) % n, b = (i + 1) % n, dx = px[b] - px[a], dz = pz[b] - pz[a], l = Math.hypot(dx, dz);
    tx[i] = dx / l; tz[i] = dz / l; rx[i] = -tz[i]; rz[i] = tx[i]; grade[i] = (py[b] - py[a]) / l;
  }
  for (let i = 0; i < n; i++) { const b = (i + 1) % n; kappa[i] = (tx[i] * tz[b] - tz[i] * tx[b]) / ds; }      // + = right-hand bend
  blur(kappa, 5, 2);
  for (let i = 0; i < n; i++) bank[i] = clamp(-kappa[i] * 9, -.11, .11);                                       // height gained per metre to the right
  blur(bank, 10, 2);

  // Which land each sample belongs to: find the control points along the curve, then ease from one to the next.
  const knots = []; { let i = 0; for (const [x, z] of PTS) { let b = i, bd = 1e18; for (let k = i; k < Math.min(n, i + 260); k++) { const q = (px[k] - x) ** 2 + (pz[k] - z) ** 2; if (q < bd) { bd = q; b = k; } } knots.push(b); i = b; } }
  const kind = new Array(n), mix = (i, f) => { const [a, b, t] = kind[i]; return lerp(f(LAND[a]), f(LAND[b]), t); };
  for (let j = 0; j < PTS.length; j++) { const a = knots[j], b = j + 1 < PTS.length ? knots[j + 1] : n; for (let i = a; i < b; i++) kind[i] = [PTS[j][3], PTS[(j + 1) % PTS.length][3], smooth(0, 1, (i - a) / (b - a))]; }
  for (let i = 0; i < n; i++) half[i] = mix(i, l => l.half);
  const T = { len, n, ds, px, py, pz, tx, tz, rx, rz, grade, kappa, bank, half };
  T.land = s => { const [a, b, t] = kind[Math.floor(((s / ds) % n + n) % n)]; return t < .5 ? a : b; };
  T.halfAt = s => half[Math.floor(((s / ds) % n + n) % n)];

  const spot = (x, z) => { let b = 0, bd = 1e18; for (let i = 0; i < n; i++) { const q = (px[i] - x) ** 2 + (pz[i] - z) ** 2; if (q < bd) { bd = q; b = i; } } return b * ds; };
  // Kicker ramps: s start, length, lateral centre, half width, height
  T.ramps = [[345, -2.7], [2110, 2.7], [spot(2075, 16), -2.7], [spot(1640, 908), 5.6], [spot(960, 830), -5.6]].map(([s, d]) => ({ s, len: 19, d, hw: 2.4, h: 1.5 }));
  T.bridge = [2131, 2414];
  T.galleries = [[2664, 2933], [spot(1130, -170), spot(1330, -180)]];
  T.startS = 132; T.overs = [spot(1590, 902), spot(1120, 838)];                                                   // two roads cross above the highway
  const inside = (s, [a, b], fade) => smooth(a - fade, a, s) * (1 - smooth(b, b + fade, s));
  T.bridgeW = s => inside(s, T.bridge, 45);
  T.galleryW = s => Math.max(...T.galleries.map(g => inside(s, g, 12)));
  const cliffW = s => Math.max(...T.galleries.map(g => inside(s, g, 60)));                                    // the hillside swells well before each portal

  const near = (i, x, z) => (x - px[i]) ** 2 + (z - pz[i]) ** 2;
  T.nearest = (x, z) => { let b = 0, bd = 1e18; for (let i = 0; i < n; i += 20) { const q = near(i, x, z); if (q < bd) { bd = q; b = i; } } return b; };

  // Road surface under (x, z). `hint` is any nearby sample index; returns height, normal, lateral offset, distance along the lap.
  T.ground = (x, z, hint, o) => {
    let i = hint, bd = near(i, x, z);
    for (; ;) {
      const a = i + 1 === n ? 0 : i + 1, b = i ? i - 1 : n - 1, da = near(a, x, z), db = near(b, x, z);
      if (da < bd && da <= db) { i = a; bd = da; } else if (db < bd) { i = b; bd = db; } else break;
    }
    const t = (x - px[i]) * tx[i] + (z - pz[i]) * tz[i], j = t >= 0 ? (i + 1) % n : (i + n - 1) % n, f = Math.min(1, Math.abs(t) / ds);
    let rX = lerp(rx[i], rx[j], f), rZ = lerp(rz[i], rz[j], f), tX = lerp(tx[i], tx[j], f), tZ = lerp(tz[i], tz[j], f); const rl = 1 / Math.hypot(rX, rZ), tl = 1 / Math.hypot(tX, tZ); rX *= rl; rZ *= rl; tX *= tl; tZ *= tl;
    const bk = lerp(bank[i], bank[j], f), gr = lerp(grade[i], grade[j], f);
    const d = (x - lerp(px[i], px[j], f)) * rX + (z - lerp(pz[i], pz[j], f)) * rZ, w = lerp(half[i], half[j], f);
    let h = lerp(py[i], py[j], f) + d * bk, g = gr; const s = (i * ds + t + len) % len, over = Math.abs(d) - w;
    if (over > 0) h -= over * .03;
    for (const r of T.ramps) {
      const u = (s - r.s) / r.len, e = r.hw + .35 - Math.abs(d - r.d);
      if (u >= 0 && u <= 1 && e > 0) {                                                                         // curved entry, then a straight kicker
        const k = Math.min(1, e / .35), p = u < .4 ? u * u / .8 : u - .2;
        h += r.h * k * p / .8; g += r.h * k * (u < .4 ? u / .4 : 1) / .8 / r.len;
      }
    }
    const m = 1 / Math.sqrt(1 + g * g + bk * bk);
    o.h = h; o.d = d; o.s = s; o.i = i; o.nx = (-g * tX - bk * rX) * m; o.ny = m; o.nz = (-g * tZ - bk * rZ) * m; o.rx = rX; o.rz = rZ; o.bk = bk; o.w = w; o.rough = over > 0;
    return o;
  };

  // Land parameters spread smoothly over the island from every stretch of road at once, on a coarse grid. Blending all of them keeps the
  // ground continuous where two stretches meet, for example between the legs of a hairpin.
  T.area = { x0: -960, z0: -1010, x1: 2870, z1: 1190 };
  const GC = 24, GX = Math.ceil((T.area.x1 - T.area.x0) / GC) + 2, GZ = Math.ceil((T.area.z1 - T.area.z0) / GC) + 2, NP = 9, field = new Float32Array(GX * GZ * NP), src = [];
  for (let i = 0; i < n; i += 10) { const s = i * ds, n0 = noise(s / 95, 3.3), n1 = smooth(.3, .75, n0), n2 = noise(s / 70, 8.1), v = ([a, b], t) => lerp(a, b, t);
    src.push([px[i], pz[i], py[i], mix(i, l => v(l.wall, n1)), mix(i, l => v(l.reach, n0)), mix(i, l => l.far), mix(i, l => l.ridge), mix(i, l => l.roll), mix(i, l => l.out0), mix(i, l => v(l.out1, n2 * n2)), mix(i, l => l === LAND.F ? 1 : 0)]); }
  for (let j = 0; j < GZ; j++) for (let i = 0; i < GX; i++) { const x = T.area.x0 + i * GC, z = T.area.z0 + j * GC, k = (j * GX + i) * NP; let W = 0; for (const q of src) { const e = (q[0] - x) ** 2 + (q[1] - z) ** 2 + 60, w = 1 / (e * e); W += w; for (let p = 0; p < NP; p++) field[k + p] += q[p + 2] * w; } for (let p = 0; p < NP; p++) field[k + p] /= W; }
  const L = new Float32Array(NP), sample = (x, z) => { const u = clamp((x - T.area.x0) / GC, 0, GX - 1.001), v = clamp((z - T.area.z0) / GC, 0, GZ - 1.001), i = u | 0, j = v | 0, a = u - i, b = v - j, k = (j * GX + i) * NP, r = GX * NP; for (let p = 0; p < NP; p++) L[p] = lerp(lerp(field[k + p], field[k + p + NP], a), lerp(field[k + p + r], field[k + p + r + NP], a), b); return L; };
  T.farm = (x, z) => sample(x, z)[8];

  // Natural ground: the sea side on the left, hills and peaks on the right, a cove under the bridge.
  const G = {};
  T.terrain = (x, z, o = {}) => {
    T.ground(x, z, T.nearest(x, z), G); const [B, wallH, reach, far, ridge, roll, out0, out1] = sample(x, z);
    const { d, s } = G, a = Math.max(0, Math.abs(d) - G.w - 3.5), bw = T.bridgeW(s), gw = cliffW(s) * (1 - smooth(40, 150, a));
    const base = lerp(G.h, B, smooth(4, 40, a)) - .35, rough = fbm(x / 38, z / 38) - .5, swell = roll ? (fbm(x / 170 + 9, z / 170, 3) - .42) * roll * smooth(4, 90, a) : 0;
    let h, ov = 0; for (const c of T.overs) { const e = Math.abs(s - c); if (e < 26) ov = Math.max(ov, 1 - smooth(6.5, 25, e)); }
    if (d > 0) {
      const wall = wallH + gw * 28;
      h = base + wall * (1 - Math.exp(-a / reach)) + rough * Math.min(14, 1.2 + wall * .5) * smooth(0, 22, a) + gw * 8 * smooth(0, 1.5, a) + swell;
      h += smooth(18, 330, a) * (far + ridge * ridged(x / 520 + 3, z / 520) ** 2.1);
      h = lerp(h, -9 + rough * 5 + a * .03, bw * (1 - smooth(70, 190, a)));
    } else {
      const t = smooth(out0, out1, a);
      h = lerp(base + swell + rough * 2 * smooth(0, 14, a), -9 - Math.min(20, a * .02), t) + rough * 17 * Math.sqrt(t * (1 - t));
      h = lerp(h, -9 + rough * 5, bw);
    }
    if (ov) h = Math.max(h, lerp(h, G.h + 7.1, ov * smooth(1, 13, a) * (1 - smooth(34, 75, a) * (d > 0 ? .4 : 1))));       // earth ramps up to the crossing
    o.h = h; o.d = d; o.s = s; o.base = base; o.a = Math.abs(d) - G.w; return o;
  };

  // Racing line: slide each knot toward the chord of its neighbours, then the fastest speed the grip allows along it.
  const K = 4, m = Math.floor(n / K), off = new Float32Array(m), X = new Float32Array(m), Z = new Float32Array(m);
  const put = i => { X[i] = px[i * K] + rx[i * K] * off[i]; Z[i] = pz[i * K] + rz[i * K] * off[i]; };
  for (let i = 0; i < m; i++) put(i);
  for (let it = 0; it < 900; it++) for (let i = 0; i < m; i++) {
    const g = it % 3 === 0 ? 5 : 1, a = (i + m - g) % m, b = (i + g) % m, lim = half[i * K] - 1.7;
    off[i] = clamp(off[i] + .5 * (((X[a] + X[b]) / 2 - X[i]) * rx[i * K] + ((Z[a] + Z[b]) / 2 - Z[i]) * rz[i * K]), -lim, lim); put(i);
  }
  const vmax = new Float32Array(m), step = i => Math.hypot(X[(i + 1) % m] - X[i], Z[(i + 1) % m] - Z[i]);
  for (let i = 0; i < m; i++) {
    const a = (i + m - 3) % m, b = (i + 3) % m, x1 = X[i] - X[a], z1 = Z[i] - Z[a], x2 = X[b] - X[i], z2 = Z[b] - Z[i];
    const k = Math.abs(Math.atan2(x1 * z2 - z1 * x2, x1 * x2 + z1 * z2)) / ((Math.hypot(x1, z1) + Math.hypot(x2, z2)) / 2);
    vmax[i] = Math.min(98, Math.sqrt(13.2 / Math.max(k - .0011, 1e-4)));                                         // .0011: downforce share of the grip
  }
  for (let r = 0; r < 2; r++) for (let i = m - 1; i >= 0; i--) { const b = (i + 1) % m; vmax[i] = Math.min(vmax[i], Math.sqrt(vmax[b] ** 2 + 2 * 11 * step(i))); }
  T.line = s => { const f = ((s / (K * ds)) % m + m) % m, i = Math.floor(f) % m, j = (i + 1) % m; return lerp(off[i], off[j], f - Math.floor(f)); };
  T.speed = s => vmax[Math.floor(((s / (K * ds)) % m + m) % m)];
  T.point = (s, d, o) => { const f = ((s / ds) % n + n) % n, i = Math.floor(f) % n, j = (i + 1) % n, t = f - Math.floor(f); return o.set(lerp(px[i] + rx[i] * d, px[j] + rx[j] * d, t), lerp(py[i] + bank[i] * d, py[j] + bank[j] * d, t), lerp(pz[i] + rz[i] * d, pz[j] + rz[j] * d, t)); };
  return T;
}
