// Vehicle dynamics: 6-DOF body on four sprung wheels, load-sensitive tyres with a real slip curve, gearbox, aero. SI units, fixed 240 Hz.
import { Vector3 as V, Quaternion } from '../vendor/three.module.min.js';
import { clamp, lerp, smooth, EDGE } from './track.js';

export const H = 1 / 240;
export const R = .384, CG = .44;                                                            // wheel radius, height of the centre of mass
const M = 1380, G = 9.81, CZ = -.07, IX = 1900, IY = 2150, IZ = 620;   // mass, gravity, CG offset, pitch/yaw/roll inertia
const WH = [[.98, 1.485], [-.98, 1.485], [.98, -1.314], [-.98, -1.314]];                  // left +x, nose +z (model space)
const GEARS = [3.15, 2.25, 1.72, 1.38, 1.13, .94, .8], FINAL = 4.25, IDLE = 1100, REDLINE = 8600;
const torque = r => 760 * Math.max(0, 1 - ((r - 6000) / 6400) ** 2);                      // Nm, flat-ish V8 curve
const curve = s => Math.sin(1.42 * Math.atan(1.99 * s));                                  // grip vs normalised slip: peaks at 1, falls to ~79 % when sliding
export const AXLES = (WH[0][1] + WH[2][1]) / 2 - CZ;                                        // where the middle between the axles sits, ahead of the centre of mass
// Every car drives the same; only its bodywork differs. half, mid: a box for car against car, and how far its middle sits ahead of the centre of mass.
// side: the outline seen from above, for the barriers: half width, distance along. feet: from the wheel of the physics to the one you see, left and ahead.
const SHAPE = { half: [1.12, 2.2], mid: .28, side: [[1.13, -1.72], [1.13, .1], [1.13, 2.08], [.84, -1.93], [.66, 2.49]], feet: WH.map(() => [0, 0]), cam: [.83, 1.29] };
export function shapeOf(k, bodies) {                          // k: entry of cars.json; bodies: its points, x y z in a row, z from the middle between the axles
  const wide = k.width / 2 + .03, cut = [[54, 1], [66, 1], [54, -1], [66, -1]].map(([d, e]) => [Math.cos(d / 57.3), Math.sin(d / 57.3) * e, -9]); let z0 = 9, z1 = -9, w = 0;       // cut: how far the body reaches towards each corner
  for (const p of bodies) for (let i = 0; i < p.length; i += 3) {
    if (p[i + 1] > .78) continue; const x = Math.min(wide, Math.abs(p[i])), z = p[i + 2]; z0 = Math.min(z0, z); z1 = Math.max(z1, z); w = Math.max(w, x);            // mirrors and wings are higher and do not count
    for (const c of cut) c[2] = Math.max(c[2], x * c[0] + z * c[1]);
  }
  // Driver's POV camera [up, forward] from the centre of mass: placed back from the nose, high enough to keep every triangle outside the near plane at full FOV.
  const cz = z1 - 1.2; let cy = .55;
  for (const p of bodies) for (let i = 0; i < p.length; i += 3) { const dz = p[i + 2] - cz; if (Math.abs(p[i]) < .85 && dz >= -.1 && dz <= .32) cy = Math.max(cy, p[i + 1] - CG + Math.max(.05, dz) * 1.14 + .055); }
  // Straight lines laid round the body; a rounded nose passes them by 4 cm at most. The flank runs at full width up to the nose corner: were the middle a little wider, a touch would turn the car into the barrier.
  const side = [[w, AXLES]]; for (const [[a, b, far], [c, d, reach], end] of [[cut[0], cut[1], z1], [cut[2], cut[3], z0]]) side.push([w, (far - w * a) / b + AXLES], [(reach - end * d) / c, end + AXLES]);
  return { half: [w, (z1 - z0) / 2], mid: (z0 + z1) / 2 + AXLES, side, feet: WH.map(([x, z], i) => [Math.sign(x) * k[i < 2 ? 'front' : 'rear'].x - x, AXLES + (i < 2 ? .5 : -.5) * k.wheelbase - z + CZ]), cam: [cy, cz + AXLES] };
}

const f = new V, r = new V, u = new V, n = new V, P = new V, F = new V, TQ = new V, vp = new V, wf = new V, wr = new V, a = new V, b = new V, q = new Quaternion;
const g = {};

export class Car {
  constructor(track, name = '') {
    this.T = track; this.name = name; this.p = new V; this.q = new Quaternion; this.v = new V; this.w = new V;
    this.wheels = WH.map(() => ({ comp: 0, comp0: 0, load: 0, spin: 0, angle: 0, slip: 0, x: 0, y: 0, z: 0, on: false, rough: false }));
    this.in = { steer: 0, gas: 0, brake: 0, hand: false, nitro: false }; this.power = 1; this.nitro = 40; this.hits = []; this.shape = SHAPE;
    this.reset(0, 0);
  }
  reset(s, d, speed = 0) {
    this.parked = false; this.halt = this.over = 0;
    const T = this.T, i = Math.floor(((s / T.ds) % T.n + T.n) % T.n);
    T.point(s, d, this.p); this.idx = i; this.q.setFromAxisAngle(a.set(0, 1, 0), Math.atan2(T.tx[i], T.tz[i])); this.p.y += CG;
    this.v.set(T.tx[i], 0, T.tz[i]).multiplyScalar(speed); this.w.set(0, 0, 0);
    Object.assign(this, { s, d, steer: 0, gear: 0, rpm: IDLE, shift: 0, air: 0, drift: 0, beta: 0, kmh: speed * 3.6, fwd: speed, stuck: 0, boost: 0, up: 1, spinning: 0 });
    for (const w of this.wheels) { w.comp = w.comp0 = .07; w.slip = 0; }
  }
  impulse(j, at) {                                            // j: impulse vector, at: world point
    this.v.addScaledVector(j, 1 / M); a.subVectors(at, this.p).cross(j); this.spin(a);
  }
  spin(t) {                                                   // angular impulse through the body's own inertia
    q.copy(this.q).invert(); t.applyQuaternion(q); t.x /= IX; t.y /= IY; t.z /= IZ; this.w.add(t.applyQuaternion(this.q));
  }
  step() {
    const { T, in: I, wheels: W, v, w } = this, h = H;
    f.set(0, 0, 1).applyQuaternion(this.q); u.set(0, 1, 0).applyQuaternion(this.q); r.set(-1, 0, 0).applyQuaternion(this.q);
    const vf = v.dot(f), vr = v.dot(r), sp = v.length(); this.fwd = vf; this.kmh = Math.abs(vf) * 3.6; this.up = u.y;
    this.beta = sp > 4 ? Math.atan2(vr, Math.abs(vf)) : 0;
    F.set(0, -M * G, 0); TQ.set(0, 0, 0);

    // Steering: the lock you can use shrinks with speed; sliding steers the wheels toward the direction of travel, as a driver would.
    const lock = clamp(2.8 * 17 / Math.max(vf * vf, 30) + .06, 0, .56);
    this.steer += clamp(I.steer * lock - this.steer, -h * 2.6, h * 2.6);
    const delta = clamp(this.steer + (sp > 8 ? clamp(this.beta * .85, -.5, .5) : 0), -.62, .62);

    // Drift: handbrake, or a stab of the brake while turning, unsettles the rear until you straighten up.
    if ((I.hand || (I.brake > .5 && Math.abs(I.steer) > .5 && I.gas > .3)) && vf > 13 && Math.abs(this.steer) > .015) this.drift = .5;
    else if (this.drift && Math.abs(this.beta) > .12 && I.gas > .2 && I.steer * this.beta <= .02) this.drift = .5;
    else this.drift = Math.max(0, this.drift - h);

    // Gearbox and engine
    const wheelRpm = Math.abs(vf) / R * 60 / (2 * Math.PI), rev = vf < 1 && I.brake > 0 && !I.gas, top = GEARS.length - 1;
    this.shift = Math.max(0, this.shift - h);
    let rpm = wheelRpm * GEARS[this.gear] * FINAL;
    if (!this.shift) {
      if (rpm > REDLINE - 250 && this.gear < top) { this.gear++; this.shift = .09; }
      else if (this.gear && wheelRpm * GEARS[this.gear - 1] * FINAL < REDLINE * (I.gas ? .74 : .6)) { this.gear--; this.shift = .05; }
    }
    rpm = Math.max(rpm, IDLE + I.gas * 3600 * (1 - smooth(2, 16, vf)));
    this.rpm += (Math.min(rpm, REDLINE) - this.rpm) * Math.min(1, h * 26);
    const boosting = I.nitro && this.nitro > 0 && vf > 5; this.boost += ((boosting ? 1 : 0) - this.boost) * h * 7;
    if (boosting) this.nitro = Math.max(0, this.nitro - h * 17);
    let drive = this.shift ? 0 : I.gas * torque(this.rpm) * GEARS[this.gear] * FINAL / R * .9 * this.power + this.boost * 6800;
    if (rev) drive = vf > -9 ? -5200 * I.brake : 0;
    const braking = rev ? 0 : I.brake;

    // Suspension: compression along the ground normal, spring + damper + anti-roll bar + bump stop
    let ground = 0, rough = 0;
    for (let i = 0; i < 4; i++) {
      const k = W[i]; P.copy(this.p).addScaledVector(r, -WH[i][0]).addScaledVector(f, WH[i][1] - CZ);
      T.ground(P.x, P.z, this.idx, g); if (i === 0) this.idx = g.i;
      const cos = Math.max(.35, u.x * g.nx + u.y * g.ny + u.z * g.nz), dist = (P.y - g.h) * g.ny / cos;
      k.comp0 = k.comp; k.comp = Math.max(0, .07 + CG - dist); k.on = k.comp > 0; k.dist = dist; k.rough = g.rough; k.nx = g.nx; k.ny = g.ny; k.nz = g.nz; k.h = g.h;
      if (k.on) ground++; if (k.rough) rough++;
    }
    for (let i = 0; i < 4; i++) {
      const k = W[i]; k.slip = 0; k.load = 0;
      const free = vf / R; if (!k.on) { k.spin += ((I.gas ? Math.max(free, 90) : free) - k.spin) * h * 3; k.angle += k.spin * h; continue; }
      n.set(k.nx, k.ny, k.nz); P.copy(this.p).addScaledVector(r, -WH[i][0]).addScaledVector(f, WH[i][1] - CZ).addScaledVector(u, -k.dist);
      vp.subVectors(P, this.p); vp.crossVectors(w, vp).add(v);
      const vn = vp.dot(n), rate = i < 2 ? 46000 : 52000, over = Math.max(0, k.comp - .15);
      let N = rate * k.comp - 4600 * vn * (vn > 0 ? 2 : 1) + 24000 * (k.comp - W[i ^ 1].comp) + over * (vn < 0 ? 240000 : 30000) - (over && vn < 0 ? 7000 * vn : 0)   /* bump stop: soaks up a landing, gives little back */;
      N = clamp(N, 0, 42000); k.load = N; F.addScaledVector(n, N); a.subVectors(P, this.p); TQ.add(b.copy(n).multiplyScalar(N).cross(a).negate());

      // Tyre: lateral force from slip angle, longitudinal from drive and brakes, shared through a friction ellipse
      const c = i < 2 ? Math.cos(delta) : 1, sn = i < 2 ? Math.sin(delta) : 0;
      wf.copy(f).multiplyScalar(c).addScaledVector(r, sn); wf.addScaledVector(n, -wf.dot(n)).normalize(); wr.crossVectors(wf, n);
      const vl = vp.dot(wf), vs = vp.dot(wr), rear = i > 1, sliding = this.drift > 0;
      let mu = (k.rough ? .85 : 1.62) - N * 1.6e-5; if (rear && sliding) mu *= .8;
      const D = Math.max(1, mu * N), alpha = Math.atan2(vs, Math.abs(vl) + .6) / (rear ? .125 : .135);
      let Fx = drive * (rear ? .325 : .175) - Math.sign(vl) * Math.min(1, Math.abs(vl)) * (braking * (rear ? 3900 : 6300) + 45 + (k.rough ? 420 : 0) + (I.gas || rev ? 0 : 160));
      if (rear && I.hand) Fx = -Math.sign(vl) * Math.min(1, Math.abs(vl)) * .4 * D;
      const lim = D * (sliding ? .8 : .94), spun = Math.abs(Fx) > lim; if (spun) Fx = Math.sign(Fx) * lim * .93;
      let Fy = -curve(Math.abs(alpha)) * Math.sign(alpha) * D * Math.sqrt(1 - Math.min(.86, (Fx / D) ** 2));
      const stop = Math.abs(vs) * M / 4 / h * .35; Fy = clamp(Fy, -stop, stop);                                    // never push past rest, so a parked car stays still
      F.addScaledVector(wf, Fx).addScaledVector(wr, Fy);
      a.subVectors(P, this.p).addScaledVector(u, .1); TQ.add(b.copy(wf).multiplyScalar(Fx).addScaledVector(wr, Fy).cross(a).negate());   // +.1: anti-dive / roll-centre height
      k.slip = clamp(Math.max(Math.abs(alpha) - 1.1, spun && !rev ? .7 : 0) * Math.min(1, sp / 6), 0, 3); const [sx, sz] = this.shape.feet[i]; P.addScaledVector(r, -sx).addScaledVector(f, sz); k.h += f.y * sz - r.y * sx; k.x = P.x; k.y = P.y; k.z = P.z;
      const roll = rear && I.hand ? 0 : vl / R + (spun && drive * Fx > 0 ? 22 : 0); k.spin += (roll - k.spin) * Math.min(1, h * 40); k.angle += k.spin * h;
    }
    this.onGround = ground; this.rough = rough;

    // Aero
    F.addScaledVector(v, -.53 * sp); if (ground) F.addScaledVector(u, -1.75 * vf * vf);
    if (ground > 2) {                                         // stability control: damps yaw in grip driving, holds a slide at a sane angle in a drift
      const yaw = w.dot(u);
      if (this.drift) {
        const dir = Math.sign(this.beta) || -Math.sign(this.steer), want = -Math.sign(I.steer || -dir) * (.3 + .22 * Math.abs(I.steer)) * smooth(10, 26, vf);
        TQ.addScaledVector(u, IY * clamp((want - this.beta) * 5.2 - (yaw + vf * T.kappa[this.idx]) * 1.6, -5, 5)); F.addScaledVector(f, M * 3.4 * I.gas * Math.min(1, Math.abs(this.beta) * 3));
      } else TQ.addScaledVector(u, -IY * clamp(yaw + vf * Math.tan(this.steer) / 2.8 / (1 + vf * vf / 2600), -.8, .8) * 3 * smooth(4, 14, sp));
    }
    if (!ground || u.y < .8) {                                // airborne, or rolling over: settle level. Clipping a ramp with one side must not end on the roof
      const lean = Math.min(1, Math.max(0, .97 - u.y) * 6); a.crossVectors(u, b.set(0, 1, 0)).multiplyScalar(IX * (2.2 + 16 * lean)); if (u.y < -.9) a.addScaledVector(f, IX * 8); TQ.add(a); TQ.addScaledVector(w, -IX * (1.3 + 4.5 * lean));
    }
    if (!ground) {                                            // nose along the flight path
      this.air += h; b.copy(v).normalize(); a.crossVectors(f, b).multiplyScalar(IX * 1.5); TQ.add(a);
    } else this.air = 0;

    v.addScaledVector(F, h / M); this.spin(TQ.multiplyScalar(h)); w.multiplyScalar(1 - h * .12); if (w.lengthSq() > 64) w.setLength(8);
    this.p.addScaledVector(v, h);
    const wl = w.length(); if (wl > 1e-6) { q.setFromAxisAngle(a.copy(w).divideScalar(wl), wl * h); this.q.premultiply(q).normalize(); }
    this.contain();
    const s0 = this.s; T.ground(this.p.x, this.p.z, this.idx, g); this.s = g.s; this.d = g.d; this.advance = ((g.s - s0) + T.len * 1.5) % T.len - T.len / 2;
    this.stuck = (sp < 2.5 && I.gas > .4) || u.y < .35 ? this.stuck + h : 0;
  }
  invMass(at, nn) {                                           // how easily the body gives way at a point, along nn
    a.subVectors(at, this.p).cross(nn).applyQuaternion(q.copy(this.q).invert()); return 1 / M + a.x * a.x / IX + a.y * a.y / IY + a.z * a.z / IZ;
  }
  // Bodywork against the barriers and the road
  contain() {
    const T = this.T;
    for (let i = 0; i < 8; i++) {
      P.set(i & 1 ? .98 : -.98, i & 4 ? .62 : -.27, i & 2 ? 2.15 : -2.15).applyQuaternion(this.q).add(this.p); T.ground(P.x, P.z, this.idx, g); const below = g.h - P.y;
      if (below > 0) { n.set(g.nx, g.ny, g.nz); this.hit(n, below, 0, .12, 'floor'); }
    }
    if (Math.abs(this.d) > T.halfAt(this.s) + EDGE - 3.8) for (const [x, z] of this.shape.side) for (const e of [-1, 1]) {
      P.set(x * e, 0, z).applyQuaternion(this.q).add(this.p); T.ground(P.x, P.z, this.idx, g); const out = Math.abs(g.d) - g.w - EDGE, side = Math.sign(g.d);
      if (out > 0) { const s = -side / Math.hypot(g.rx, g.bk, g.rz); n.set(g.rx * s, g.bk * s, g.rz * s); P.y = this.p.y - ((P.x - this.p.x) * g.nx + (P.z - this.p.z) * g.nz) / g.ny; this.hit(n, out, .22, .16, 'wall'); }
    }
  }
  hit(nn, depth, rest, fric, kind) {                          // impulse at P along nn, with Coulomb friction
    this.p.addScaledVector(nn, kind === 'wall' ? depth : depth * .7); vp.subVectors(P, this.p).cross(this.w).negate().add(this.v); const vn = vp.dot(nn); if (vn >= 0) return;
    const im = this.invMass(P, nn), j = -vn * (1 + rest) / im; b.copy(vp).addScaledVector(nn, -vn); const vt = b.length();
    F.copy(nn).multiplyScalar(j); if (vt > .1) F.addScaledVector(b, -Math.min(j * fric, vt * .5 / im) / vt);
    this.impulse(F, P);
    if (vn < -.8 || (kind === 'wall' && vt > 8)) this.hits.push({ x: P.x, y: P.y, z: P.z, nx: nn.x, ny: nn.y, nz: nn.z, power: -vn, slide: vt, kind });
  }
}

// Car against car: oriented boxes seen from above, separated along the axis of least overlap
const ax = [new V, new V, new V, new V], D2 = new V;
export function collide(A, B) {
  D2.subVectors(B.p, A.p); if (Math.abs(D2.y) > 1.15 || D2.x * D2.x + D2.z * D2.z > 36) return 0; const a0 = A.shape, b0 = B.shape;
  ax[0].set(-1, 0, 0).applyQuaternion(A.q); ax[1].set(0, 0, 1).applyQuaternion(A.q); ax[2].set(-1, 0, 0).applyQuaternion(B.q); ax[3].set(0, 0, 1).applyQuaternion(B.q); D2.addScaledVector(ax[3], b0.mid).addScaledVector(ax[1], -a0.mid);
  let min = 9, nn = null;
  for (const c of ax) {
    c.y = 0; c.normalize(); let ext = 0; for (let k = 0; k < 4; k++) ext += Math.abs(c.x * ax[k].x + c.z * ax[k].z) * (k < 2 ? a0 : b0).half[k % 2];
    const s = D2.x * c.x + D2.z * c.z, o = ext - Math.abs(s); if (o <= 0) return 0; if (o < min) { min = o; nn = n.copy(c).multiplyScalar(s < 0 ? -1 : 1).clone(); }
  }
  const give = A.parked ? 0 : .5; A.p.addScaledVector(nn, -min * give); B.p.addScaledVector(nn, min * (1 - give));       // a parked car stands like a wall
  if (!A.parked) A.contain(); B.contain();
  let k = 0; P.set(0, 0, 0);                                  // contact point: average of the corners that are inside the other car
  for (const [C, O] of [[A, B], [B, A]]) for (let i = 0; i < 4; i++) { const { half: h, mid } = C.shape, o = O.shape;
    a.set(i & 1 ? h[0] : -h[0], 0, mid + (i & 2 ? h[1] : -h[1])).applyQuaternion(C.q).add(C.p); b.subVectors(a, O.p).applyQuaternion(q.copy(O.q).invert());
    if (Math.abs(b.x) < o.half[0] + .15 && Math.abs(b.z - o.mid) < o.half[1] + .15) { P.add(a); k++; }
  }
  if (k) P.divideScalar(k); else P.addVectors(A.p, B.p).multiplyScalar(.5);
  const at = P.clone(), va = new V().subVectors(at, A.p).cross(A.w).negate().add(A.v), vb = new V().subVectors(at, B.p).cross(B.w).negate().add(B.v), rel = vb.sub(va), vn = rel.dot(nn);
  if (vn >= 0) return 0;
  at.y = A.p.y; const im = A.parked ? 0 : A.invMass(at, nn), im2 = im + B.invMass(at, nn), j = -vn * 1.2 / im2, J = nn.clone().multiplyScalar(j), t = rel.addScaledVector(nn, -vn); t.y = 0; const vt = t.length(); if (vt > .1) J.addScaledVector(t, -Math.min(j * .22, vt * .5 / im2) / vt);
  at.y = B.p.y; B.impulse(J, at); at.y = A.p.y; if (!A.parked) A.impulse(J.negate(), at);
  A.hits.push({ x: P.x, y: P.y + .1, z: P.z, nx: 0, ny: 1, nz: 0, power: -vn, slide: vt, kind: 'car' }); return -vn;
}

// Keyboard to steering wheel: eases in more gently at speed, follows the road when the keys are up, leans away from a barrier you are about to hit.
export function keySteer(c, key, now, dt) {
  const { T, v } = c, i = (c.idx + Math.round(c.fwd * .3 / T.ds) + T.n) % T.n, sp = Math.hypot(v.x, v.z); let want = key, rate = key ? lerp(4.4, 2.3, smooth(18, 75, c.fwd)) : 6;
  if (c.fwd > 8 && !c.in.hand) {
    const side = (v.x * T.rx[i] + v.z * T.rz[i]) / sp, next = c.d + side * sp * .5, lim = T.half[i] - .6, over = Math.abs(next) - lim;
    if (!key && !c.drift) want = clamp(-side * 5, -.45, .45);
    if (over > 0) { want = clamp(want - Math.sign(next) * Math.min(1.3, over * .4), -1, 1); rate = 6; }
  }
  return now + clamp(want - now, -rate * dt, rate * dt);
}

// Rival driver: same car, same physics, only the controls are automatic.
const aim = new V;
export class Driver {
  constructor(car, skill, bias = 0) { this.c = car; this.skill = skill; this.bias = bias; this.off = 0; this.shoulder = 0; this.block = this.at = null; this.way = 0; }      // shoulder: -1 or 1 to pull off the road on that side
  update(dt, cars, pace = 1) {
    const { c } = this, T = c.T, look = 7 + c.fwd * .48; let want = this.bias, v = T.speed(c.s + c.fwd * .12) * this.skill * pace, block = null, near = 1e9, beside = false;
    for (const o of cars) {                                   // pull out to pass, or lift if there is no room
      if (o === c) continue; const gap = ((o.s - c.s) + T.len * 1.5) % T.len - T.len / 2, side = o.d - c.d;
      if ((o.halt || o.fwd < 12 && (o.in.gas < .3 || c.fwd - o.fwd > 8)) && gap > -5.5 && gap < 20 + Math.max(0, c.fwd - o.fwd) * 4) { if (gap < near) { near = gap; block = o; } continue; }          // a car that stands, or is about to
      if (Math.abs(gap) < 7 && side * this.shoulder > 0) beside = true;
      if (o.over && gap > 1 && gap < 12 && side * o.over < 0 && side * o.over > -3.8) v = Math.min(v, o.fwd - 4);                                 // let one in that has to come over
      if (gap > 0 && gap < 9 + Math.max(0, c.fwd - o.fwd) * 2.2 && Math.abs(side) < 2.5) { want += (side > 0 ? -1 : 1) * (o.d * -Math.sign(side || 1) > 3.4 ? -1 : 1) * 3; if (gap < 6.5 && Math.abs(side) < 1.8) v = Math.min(v, o.parked ? 4 : o.fwd - .5); }
      else if (Math.abs(gap) < 5.2 && Math.abs(side) < 2.7) want -= Math.sign(side || 1) * 1.6;
    }
    this.off += (clamp(want, -6, 6) - this.off) * dt * 1.6;
    let line = T.line(c.s + look) + this.off;
    for (const q of T.ramps) { const g2 = ((q.s - c.s) + T.len) % T.len; if (g2 < 90 || g2 > T.len - 20) line = Math.abs(line - q.d) < q.hw + 1.4 ? -Math.sign(q.d) * 3.6 : line; }
    let lim = T.halfAt(c.s + look) - 1.2;
    if (block) {                                              // go round it on one side and stick to that side; brake if the gap is too short, back off when touching it
      const d = block.d, side = d - c.d; if (block !== this.block) this.way = block.halt ? -block.halt : lim - Math.abs(d) < 3 ? -Math.sign(d) : Math.abs(side) > 1 ? -Math.sign(side) : -Math.sign(d || 1);
      const room = 3.8 + (near < 45 ? clamp(3.4 + side * this.way, 0, 3) : 0); line = this.way > 0 ? Math.max(line, d + room) : Math.min(line, d - room);       // aim wider still when the bend carries it back in
      for (const o of cars) { if (o === c || o === block) continue; const g = ((o.s - c.s) + T.len * 1.5) % T.len - T.len / 2, e = (o.d - c.d) * this.way; if (g > -5.5 && g < 9 && e > 0 && e < 3.6 && (line - o.d) * this.way > -2.5) { if (g > -4.8) line = o.d - this.way * 2.5; if (g > -1) v = Math.min(v, o.fwd - 3); } }      // somebody is in that gap already: fall in behind
      if (near > 0 && side * this.way > -2.6) v = near < 6.4 && block.fwd < 3 && c.fwd < 6 ? -4 : Math.min(v, Math.sqrt((block.halt ? .4 : 1) * Math.max(0, block.fwd) ** 2 + 13 * Math.max(1.5, near - 9)));
      if (!block.halt) v = Math.min(v, T.speed(c.s + c.fwd * .3) * .85);                                                       // off the usual line there is less grip to spare
    }
    if (block) this.at ??= c.d; if (this.at !== null) { this.at += clamp(line - this.at, -dt * (block?.halt ? 10 : 6), dt * (block?.halt ? 10 : 6)); if (!block && Math.abs(line - this.at) < .3) this.at = null; else line = this.at; }        // over and back without a jerk
    this.block = block; c.over = block && (line - c.d) * this.way > .3 ? this.way : 0;
    if (this.shoulder) { lim += 1.6; line = beside ? c.d : this.shoulder * lim; }
    T.point(c.s + look, clamp(line, -lim, lim), aim); aim.sub(c.p).applyQuaternion(q.copy(c.q).invert());
    const I = c.in, ang = Math.atan2(-aim.x, aim.z), lock = clamp(2.8 * 17 / Math.max(c.fwd * c.fwd, 30) + .06, 0, .56), d = Math.atan(2 * 2.8 * Math.sin(ang) / Math.max(4, Math.hypot(aim.x, aim.z)));
    I.steer = v < 0 ? 0 : clamp((d * 1.25 + c.beta * -.5) / lock, -1, 1); if (c.fwd > 0 && c.v.x * T.tx[c.idx] + c.v.z * T.tz[c.idx] < 0) v = Math.min(v, 8); const e = v - c.fwd;     // going the wrong way: slow enough to turn round
    I.gas = e > 0 ? clamp(.3 + e * .5, 0, 1) : 0; I.brake = e < -1 ? clamp(-e * .22, 0, 1) : 0; I.hand = false;
    I.nitro = e > 9 && Math.abs(ang) < .06 && c.nitro > (I.nitro ? 2 : 55);
    c.nitro = Math.min(100, c.nitro + dt * 4);
  }
}
