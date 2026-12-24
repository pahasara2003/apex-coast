import * as THREE from '../vendor/three.module.min.js';
import { buildTrack, clamp, lerp, smooth, EDGE } from './track.js';
import { Car, Driver, collide, keySteer, H } from './physics.js';
import { buildWorld } from './world.js';
import { U, tune } from './light.js';
import { loadCars } from './car.js';
import { Post, Glass, Bars, Smoke, Sparks, Skids } from './fx.js';
import { Sound } from './audio.js';
import { Governor } from './governor.js';
import { Timing } from './timing.js';
import { buildHud, PLACES } from './hud.js';

const $ = i => document.getElementById(i), V3 = THREE.Vector3, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const PAINTS = [['Signal red', '#a80c0c', '#ee3b30'], ['Lagoon', '#03606e', '#1fb3c4'], ['Tangerine', '#cc3a02', '#ff7a2e'], ['Salt white', '#d9dcdc', '#cfd5da'], ['Deep blue', '#07204f', '#3f74dd'], ['Acid lime', '#7d9a05', '#b4d62a']];     // name, paint, and the brighter tone that stands for it on screen
const RIVALS = [['Vela', '#c9cdd0', '#e6ebf0'], ['Marrow', '#0d1013', '#7b8596'], ['Isidro', '#d08a00', '#f5ae1b'], ['Quill', '#0b3f8f', '#4f94ff'], ['Tamsin', '#4c0f52', '#d071dc']];

const TIMES = { day: 'Day', golden: 'Golden hour', night: 'Night' }; let time = 'day'; try { time = TIMES[localStorage.time] ? localStorage.time : time; } catch { }
let laps = 1; try { laps = clamp(+localStorage.laps || 1, 1, 3); } catch { }
const T = buildTrack(), renderer = new THREE.WebGLRenderer({ canvas: $('c'), antialias: false, powerPreference: 'high-performance', stencil: false });
renderer.debug.checkShaderErrors = location.hash === '#debug';                 // asking for errors forces shaders to compile one by one
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
const scene = Object.assign(new THREE.Scene(), { matrixWorldAutoUpdate: false }), cam = new THREE.PerspectiveCamera(60, 1, .25, 9000), sound = new Sound();

// ---- race state ----
const me = new Car(T, 'You'), rivals = RIVALS.map(([n]) => new Car(T, n)), cars = [me, ...rivals], drivers = cars.map((c, i) => new Driver(c, i ? [0, 1.0, .985, .97, .95, .93][i] : .96, i ? [0, 0, .6, -.6, 1, -1][i] : 0));
const info = cars.map((c, i) => ({ name: c.name, code: c.name.slice(0, 3).toUpperCase(), tone: i ? RIVALS[i - 1][2] : PAINTS[0][2], grid: i || 6 }));
const timing = new Timing(T.len, [PLACES[1][1], PLACES[2][1]]); try { const q = JSON.parse(localStorage.record); if (q.lap > 0 && q.sec.length === 3 && q.tr.length === Math.floor(T.len / 20) + 1) timing.record = q; } catch { }
let board, state = 'load', clock = 0, wall = 0, count = 0, lit = 0, lamp = 0, view = 0, auto = false, wrong = 0, shake = 0, drifted = 0, order = cars, models = [], world, post, smoke, sparks, skids, tails;
function grid() {
  cars.forEach((c, i) => { const slot = i ? i - 1 : 5; c.reset(T.startS - 7 - slot * 8.5, slot % 2 ? 2.9 : -2.9); c.prog = c.s - T.startS; c.nitro = i ? 30 : 45; c.hits.length = 0; c.touched = -9; c.in = { steer: 0, gas: 0, brake: 0, hand: false, nitro: false }; drivers[i].off = 0; });
  drivers[0].bias = 0; timing.reset(cars, laps); clock = 0; wrong = 0; drifted = 0; order = timing.order(cars); $('warn').hidden = true; board.reset();
}
const show = id => { for (const i of ['menu', 'end', 'pause']) $(i).hidden = i !== id; $('hud').hidden = !!id; };
const say = (t, kind) => board.say(t, kind);
const park = () => { grid(); me.reset(2724, -1.5); };                                                          // the menu shows the car standing in the cliff gallery
function start() { grid(); show(null); state = 'count'; count = 3.9 + Math.random() * .9; lit = 0; board.lights(0); $('hint').hidden = false; camT = null; sound.start(); document.activeElement?.blur(); }
const menu = () => { park(); board.lights(-1); board.menu(); sound.ac?.suspend(); state = 'menu'; show('menu'); $('go').focus(); };
function finish() {
  state = 'done'; left = 20; drivers[0].bias = 2.4; order = timing.order(cars); const place = order.indexOf(me) + 1, other = order[place === 1 ? 1 : 0]; $('title').textContent = place === 1 ? 'You won' : `You finished ${['', '', 'second', 'third', 'fourth', 'fifth', 'last'][place]}`;
  $('sub').textContent = place === 1 ? `${timing.gap(me, other, clock).toFixed(3)} s ahead of ${other.name}` : `${(me.time - other.time).toFixed(3)} s behind ${other.name}`; show('end'); board.results(order, clock); $('again').focus();
}

// ---- input ----
const keys = new Set, MAP = { ArrowUp: 'KeyW', ArrowDown: 'KeyS', ArrowLeft: 'KeyA', ArrowRight: 'KeyD', ShiftRight: 'ShiftLeft' }; let steer = 0;
addEventListener('keydown', e => {
  const k = MAP[e.code] || e.code, racing = state === 'race' || state === 'count'; if (racing && ['Space', 'KeyW', 'KeyS', 'KeyA', 'KeyD'].includes(k)) e.preventDefault(); if (e.repeat) return; keys.add(k);
  if (k === 'KeyC' && racing) view = (view + 1) % 3; if (k === 'KeyT' && racing) board.toggle(); if (k === 'KeyM') { sound.mute(!sound.muted); say(sound.muted ? 'Sound off' : 'Sound on'); } if (k === 'KeyR' && state === 'race') respawn(me);
  if ((k === 'KeyP' || k === 'Escape')) state === 'race' ? pause() : state === 'pause' && resume();
});
addEventListener('keyup', e => keys.delete(MAP[e.code] || e.code)); addEventListener('blur', () => { keys.clear(); if (state === 'race' && !auto) pause(); });
const pause = () => { state = 'pause'; $('where').textContent = `P${order.indexOf(me) + 1} of ${cars.length}, lap ${me.lap + 1} of ${laps}, ${$('togo').textContent}`; show('pause'); sound.ac?.suspend(); $('resume').focus(); }, resume = () => { state = 'race'; show(null); sound.ac?.resume(); document.activeElement?.blur(); };
const respawn = c => { c.reset(c.s, clamp(c.d, -4, 4), 14); if (c === me) camT = null; };
function read(dt) {
  const I = me.in; if (auto) return; const want = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
  I.steer = steer = keySteer(me, want, steer, dt); I.gas = keys.has('KeyW') ? 1 : 0; I.brake = keys.has('KeyS') ? 1 : 0; I.hand = keys.has('Space'); I.nitro = keys.has('ShiftLeft');
}

// ---- simulation tick, fixed 240 Hz ----
let acc = 0, slow = 0, left = 0;                                                                              // left: seconds until the results give way to the menu
function tick() {
  if (state === 'count') { for (const c of cars) { c.in.brake = 0; c.in.steer = 0; c.in.nitro = false; c.in.hand = true; c.rpm = lerp(c.rpm, 1100 + (c === me ? (keys.has('KeyW') ? 6400 : 0) : 3600 + 2600 * Math.sin(wall * 5 + c.d)), .03); } return; }
  clock += H; const ai = (slow = (slow + 1) % 4) === 0;
  for (let i = 0; i < cars.length; i++) {
    const c = cars[i]; if (ai && (i || auto || state === 'done')) { const gap = me.prog - c.prog, k = i && state === 'race' ? clamp(gap / 700, -.09, .08) : 0; drivers[i].update(H * 4, cars, 1 + k); c.power = 1 + clamp(gap / 900, -.12, .12) * (i ? 1 : 0); if (c.time) { c.in.nitro = false; } }
    if (state === 'done') {                                                                                     // over the line: pull over, brake hard and stay there; whoever is right behind brakes too, then goes round
      const I = c.in, gap = me.prog - c.prog, close = c.fwd - me.fwd, go = c.fwd > 1.5, ease = Math.min(1, (20 - left) / 1.1), near = i && c.fwd > 5 && gap > 0 && gap < 11 + close * 1.2 && Math.abs(c.d - me.d) < 2.6;
      if (!i || near) c.v.multiplyScalar(Math.max(0, 1 - (.22 + 7 / Math.max(1, c.v.length())) * (near && close > 0 && gap < 14 ? 2.2 : 1) * ease * H)); if (i && Math.abs(gap) < 16) c.w.y *= 1 - 5 * H;
      if (!i || near && gap < 8 + close) { I.gas = 0; I.nitro = false; I.brake = go ? ease : 0; I.hand = !i && !go; if (!i && !go) c.parked = true; }
    }
    c.step(); c.prog += c.advance; const e = timing.step(c, clock);
    if (e?.lap) {
      if (c === me && e.record && !auto) { timing.record = e.record; try { localStorage.record = JSON.stringify(e.record); } catch { } }
      if (c === me && c.time) finish(); else if (e.fastest && laps > 1 && state === 'race') say(`Fastest lap, ${c.name}`, 'best'); else if (c === me) say(c.lap === laps - 1 ? 'Final lap' : `Lap ${c.lap + 1}`);
    }
    if (c.stuck > 1.7) respawn(c);
  }
  for (let i = 0; i < cars.length; i++) for (let j = i + 1; j < cars.length; j++) { const p = collide(cars[i], cars[j]); if (p > .6 && i === 0) { cars[j].touched = p > 3 ? clock : cars[j].touched; cars[j].v0 = cars[j].fwd; cars[j].near = clock; } }
}

// ---- rewards: nitro is earned by driving well ----
const seen = new Map;
function reward(dt) {
  if (state !== 'race') return; const add = n => me.nitro = Math.min(100, me.nitro + n); add(dt * 1.6);
  if (me.drift && Math.abs(me.beta) > .17 && me.fwd > 12) { drifted += me.v.length() * dt; add(dt * 15 * Math.min(1.5, Math.abs(me.beta) * 2.4)); } else if (drifted) { if (drifted > 35) say(`Drift ${Math.round(drifted)} m`); drifted = 0; }
  if (me.air > .15) { add(dt * 14); seen.set('air', me.air); } else if (seen.get('air')) { const a = seen.get('air'); seen.delete('air'); if (a > .6) say(`Air ${a.toFixed(1)} s`); }
  for (const c of rivals) {
    const gap = me.p.distanceTo(c.p), ahead = c.prog - me.prog, was = seen.get(c); if (ahead > 6 && ahead < 26 && Math.abs(c.d - me.d) < 1.4 && me.fwd > 35) add(dt * 7);
    if (was > 0 && ahead <= 0 && gap < 3.6 && me.fwd - c.fwd > 4 && !(clock - c.near < 1)) { add(12); say('Close pass', 'good'); } seen.set(c, ahead);
    if (clock - c.touched < 2.6 && (Math.abs(c.beta) > .75 || c.fwd < c.v0 * .5)) { c.touched = -9; add(30); say(`${c.name} taken out`, 'good'); }
  }
  const back = me.v.x * T.tx[me.idx] + me.v.z * T.tz[me.idx]; wrong = back < -3 ? wrong + dt : 0; $('warn').hidden = wrong < 1;
}
function effects(dt) {
  cars.forEach((c, i) => {
    for (const h of c.hits) {
      const loud = i === 0 || h.kind === 'car' ? 1 : 12 / (12 + me.p.distanceTo(c.p)); if (h.power > 1.2 && loud > .3) { sound.burst(h.kind === 'floor' ? 220 : 900, Math.min(.9, h.power * .07) * loud, .28); if (i === 0) shake = Math.max(shake, Math.min(1, h.power * .09)); }
      if (h.kind !== 'floor' ? h.slide > 6 || h.power > 2 : h.slide > 25) for (let k = 0; k < Math.min(12, 2 + h.power * 1.5); k++) sparks.emit(h.x, h.y, h.z, c.v.x * .5 + h.nx * 3 + (Math.random() - .5) * 6, 1 + Math.random() * 4, c.v.z * .5 + h.nz * 3 + (Math.random() - .5) * 6);
    } c.hits.length = 0; const far = c.p.distanceTo(cam.position) > 130; if (far) return;
    c.wheels.forEach((w, k) => { skids.mark(i * 4 + k, w, c.v.x, c.v.z); const sp = Math.hypot(c.v.x, c.v.z); if (!w.on || k < 2 && !w.rough) return;
      if (w.rough && sp > 10 && Math.random() < dt * 26) smoke.emit(w.x, w.y + .15, w.z, c.v.x * .3, 1.1, c.v.z * .3, .5, 1.1, .26, .42, .35, .26);
      else if (w.slip > .35) for (let n = 0; n < 2; n++) if (Math.random() < dt * 60 * Math.min(1, w.slip)) { const j = Math.random() * dt; smoke.emit(w.x - c.v.x * j + (Math.random() - .5) * .3, w.y + .2, w.z - c.v.z * j, c.v.x * .62 + (Math.random() - .5) * 2, .8 + Math.random() * 1.2, c.v.z * .62 + (Math.random() - .5) * 2, .75, 1.1 + Math.random() * .8, .42 * Math.min(1, w.slip), .8, .81, .83); } });
  }); smoke.update(dt); sparks.update(dt);
}

// ---- camera ----
let camT = null, fov = 60, swing = 0; const dir = new V3, look = new V3, f = new V3, tmp = new V3, G = {};
function camera(dt) {
  f.set(0, 0, 1).applyQuaternion(me.q); const v = Math.max(0, me.fwd);
  if (state === 'load' || state === 'menu') { swing += dt * (calm ? 0 : .1); const wide = cam.aspect > 1.2, a = Math.atan2(f.x, f.z) + .49 + Math.sin(swing) * .09; tmp.set(Math.sin(a), 0, Math.cos(a)); cam.position.copy(me.p).addScaledVector(tmp, wide ? 11 : 14); cam.position.y += .42 + .1 * Math.sin(swing * .7); look.copy(me.p); if (wide) look.addScaledVector(new V3(tmp.z, 0, -tmp.x), -1.5); look.y += wide ? .12 : -.6; cam.up.set(0, 1, 0); cam.lookAt(look); fov = 27; }
  else if (state === 'done') { swing += dt * .22; cam.position.copy(me.p).add(tmp.set(Math.sin(swing) * 8, 2.1, Math.cos(swing) * 8)); look.copy(me.p); if (cam.aspect > 1.2) look.addScaledVector(new V3(Math.cos(swing), 0, -Math.sin(swing)), -2.6); cam.lookAt(look); fov = 50; }
  else {
    tmp.copy(f).setY(f.y * .5); if (v > 6) tmp.addScaledVector(dir.copy(me.v).setY(me.v.y * .35).normalize(), .9); tmp.normalize(); if (!camT) camT = { d: tmp.clone(), b: 0, r: 0 }; camT.d.lerp(tmp, 1 - Math.exp(-dt * 7.5)).normalize(); camT.b += (me.boost - camT.b) * (1 - Math.exp(-dt * 3));
    const back = [5.5, 7.8, 0][view], up = [1.45, 2.3, .68][view], n = smooth(10, 95, v);
    if (view === 2) { cam.position.copy(me.p).addScaledVector(f, 1.25); cam.position.addScaledVector(tmp.set(0, 1, 0).applyQuaternion(me.q), up); look.copy(cam.position).addScaledVector(f, 10); look.y -= .3; cam.up.copy(tmp).lerp(new V3(0, 1, 0), .5); }
    else { cam.position.copy(me.p).addScaledVector(camT.d, -(back + n * .5 + camT.b * .9)); cam.position.y += up; look.copy(me.p).addScaledVector(camT.d, 7).addScaledVector(f, 2); look.y += .62; T.ground(cam.position.x, cam.position.z, me.idx, G); cam.position.y = Math.max(cam.position.y, G.h + .55); const lim = G.w + EDGE - .5; if (Math.abs(G.d) > lim) { const k = (Math.abs(G.d) - lim) * -Math.sign(G.d); cam.position.x += T.rx[G.i] * k; cam.position.z += T.rz[G.i] * k; } camT.r += (clamp(me.w.y * .035, -.05, .05) - camT.r) * (1 - Math.exp(-dt * 5)); cam.up.set(Math.sin(camT.r) * camT.d.z, 1, -Math.sin(camT.r) * camT.d.x); }
    if (!calm) { const a = shake * .09 + n * n * .010 + camT.b * .012 + (me.rough ? .02 * Math.min(1, v / 20) : 0), t = wall * 34; cam.position.x += Math.sin(t * 1.3) * a; cam.position.y += Math.sin(t * 1.9 + 1) * a; cam.position.z += Math.sin(t * 1.1 + 2) * a; } shake *= Math.exp(-dt * 6);
    cam.lookAt(look); const want = [57, 55, 68][view] + n * 17 + camT.b * 9; fov += (want - fov) * (1 - Math.exp(-dt * 4));
  }
  if (Math.abs(cam.fov - fov) > .01) { cam.fov = fov; cam.updateProjectionMatrix(); }
}

// ---- HUD ----
const choices = (box, name, list, now, pick) => $(box).append(...list.map(([value, text, color]) => { const l = document.createElement('label'), r = Object.assign(document.createElement('input'), { type: 'radio', name, value, checked: value === now }), s = document.createElement('span'); if (color) { s.style.setProperty('--c', color); l.title = r.ariaLabel = text; } else s.textContent = text; l.append(r, s); r.onchange = () => { pick(value); try { localStorage[name] = value; } catch { } }; return l; }));
function setup() {
  let paint = PAINTS[0][1]; try { paint = PAINTS.find(p => p[1] === localStorage.paint)?.[1] || paint; } catch { } const tone = c => { const p = PAINTS.find(p => p[1] === c); $('paintname').textContent = p[0]; return info[0].tone = p[2]; }; tone(paint); board = buildHud(T, timing, cars, info);
  choices('paintlist', 'paint', PAINTS.map(p => [p[1], p[0], p[1]]), paint, c => { models[0]?.paint(c); board.tone(tone(c)); });
  choices('times', 'time', Object.entries(TIMES), time, k => world && pickTime(k)); choices('laps', 'laps', [['1', '1 lap'], ['2', '2 laps'], ['3', '3 laps']], String(laps), n => { laps = +n; });
}
function hud() {
  order = timing.order(cars); board.update(order, clock, state); if (state === 'done') { board.results(order, clock); $('back').textContent = `Main menu in ${Math.max(1, Math.ceil(left))} s`; } if (state === 'race' && clock > .8) board.lights(-1); if (clock > 5) $('hint').hidden = true;
}

// ---- frame loop with a resolution governor for laptops ----
let last = 0, hudIn = 0, still = 0, cap = Math.min(devicePixelRatio, 1.5); const gov = new Governor();
function resize() { const w = innerWidth, h = innerHeight; renderer.setPixelRatio(1); renderer.setSize(Math.round(w * cap), Math.round(h * cap), false); rescale(); cam.aspect = w / h; cam.updateProjectionMatrix(); }
function rescale() { const k = cap * gov.scale, h = Math.round(innerHeight * k); post?.size(Math.round(innerWidth * k), h); if (smoke) smoke.m.uniforms.h.value = h * .9; }
addEventListener('resize', () => { resize(); still = 0; });
function frame(now) {
  requestAnimationFrame(frame); const raw = (now - last) / 1000; last = now; const dt = clamp(raw, .001, .05); if (state === 'load') return; still = state === 'pause' ? still + dt : 0; if (still > .5) return; step(dt); draw(dt);                     // paused: the picture stands, so stop drawing it
  if (gov.tick(raw)) rescale();
}
function step(dt) {
  if (state === 'pause') return; wall += dt; read(dt); if (state === 'done' && (left -= dt) <= 0) menu();
  if (state === 'count') {                                                                                      // five red lights, a pause of random length, then out
    const t0 = count; count -= dt; const n = clamp(Math.floor((lit + (t0 - count)) / .65), 0, 5); lit += t0 - count; board.lights(n); if (n > lamp) sound.beep(520, .18); lamp = n; if (count <= 0) { state = 'race'; lamp = 0; board.lights(0); sound.beep(1040, .6); for (const c of cars) c.in.hand = false; }
  }
  if (state !== 'menu') { acc += dt; while (acc >= H) { acc -= H; tick(); } reward(dt); effects(dt); }
  cars.forEach((c, i) => models[i].sync(c, wall)); if (state !== 'menu' && (hudIn -= dt) <= 0) { hudIn = .066; hud(); } const near = rivals.reduce((a, c) => c.p.distanceToSquared(me.p) < a.p.distanceToSquared(me.p) ? c : a); tmp.subVectors(near.p, me.p).applyQuaternion(me.q.clone().invert()); if (state !== 'menu') sound.update(me, near, near.p.distanceTo(me.p), -tmp.x / 8);
}
// Headlights: the player's beam is worked out inside every material, from these four uniforms
const beamAt = new V3, quat = new THREE.Quaternion;
function headlight() {                                                                                          // in the menu the same beam is a studio lamp above the car, so the paint can be judged
  const D = U.uHD.value, R = U.uHR.value, P = U.uHP.value, lamp = state === 'menu'; U.uHI.value = lamp ? { day: 4.5, golden: 3, night: 5 }[world.light.name] : world.light.beam; scene.environmentIntensity = world.light.up * (lamp && world.light.name === 'night' ? 5 : 1); lamp ? U.uHC.value.set(1, .97, .88) : U.uHC.value.set(.60, .83, 1.22);
  if (lamp) { P.copy(cam.position).lerp(me.p, .45); P.y += 4.2; D.copy(me.p).sub(P).normalize(); R.set(D.z, 0, -D.x).normalize(); } else { D.set(0, -.035, 1).normalize().applyQuaternion(me.q); R.set(1, 0, 0).applyQuaternion(me.q); P.copy(me.p).add(beamAt.set(0, .28, 2.4).applyQuaternion(me.q)); }
  U.uHU.value.crossVectors(D, R);
}
const REAR = [[-.74, .74, .29, -1.86, .03], [-.62, -.36, .52, -1.6, .03], [.36, .62, .52, -1.6, .03]], endA = new V3(), endB = new V3(), back = new V3();                                       // light bar and the two lamps above it: from x, to x, height, along, half thickness
function rearLights() { rivals.forEach((c, i) => { const m = models[i + 1], l = m.brake.emissiveIntensity * 1.6; back.set(0, 0, -1).applyQuaternion(c.q); REAR.forEach(([x0, x1, y, z, r], j) => tails.set(i * 3 + j, endA.set(x0, y, z).applyQuaternion(c.q).add(c.p), endB.set(x1, y, z).applyQuaternion(c.q).add(c.p), r, [l, l * .035, l * .015], 0, back, 0, 22)); }); }
function draw(dt) { camera(dt); headlight(); post.fin.uniforms.lens.value = state === 'menu' ? cam.position.distanceTo(me.p) + 2.2 : 0; if (state !== 'menu') board.gauge(post.glass.u, dt, clock); world.update(wall, cam); scene.updateMatrixWorld(); rearLights(); post.render(scene, cam, models.map(m => m.root), dt, !calm && state !== 'menu'); }

async function pickTime(name) { time = name; await world.setTime(name); if (time !== name) return; for (const m of models) m.root.visible = false; world.bake(); for (const m of models) m.root.visible = true; post.gain(world.light.gain); for (const m of models) m.night(U.uHI.value); try { localStorage.time = name; } catch { } }
async function boot() {
  setup(); park(); board.menu(); requestAnimationFrame(frame); const lap = document.querySelector('#trace .lap'), set = (p, text = 'Loading the course') => { const n = Math.round(p * 96); $('pct').textContent = n + '%'; $('step').textContent = text; lap.setAttribute('stroke-dasharray', `${n} 100`); }; set(0);
  const [w, make] = await Promise.all([buildWorld(scene, renderer, T, time, set), loadCars()]); world = w; const mine = document.querySelector('#paintlist input:checked').value;
  models = cars.map((c, i) => make({ color: i ? RIVALS[i - 1][1] : mine, lod: i > 0, wing: i === 0 || i % 2 === 0 })); for (const m of models) scene.add(m.root, m.blob);
  smoke = new Smoke(scene); sparks = new Sparks(scene); skids = new Skids(scene); tails = new Bars(scene, rivals.length * 3); post = new Post(renderer, cars.length); post.glass = new Glass(); await pickTime(time); resize(); cars.forEach((c, i) => models[i].sync(c, 0)); camera(.016); world.update(0, cam);
  set(1, 'Preparing graphics'); renderer.setRenderTarget(post.main); const ready = renderer.compileAsync(scene, cam); renderer.setRenderTarget(null); await ready; state = 'menu'; draw(.016); renderer.getContext().finish();        // take the first-frame hitch now, not on the Start click
  const b = $('go'); b.disabled = false; $('menu').inert = false; b.focus(); $('load').classList.add('gone'); setTimeout(() => $('load').hidden = true, 900); b.onclick = $('again').onclick = start; $('restart').onclick = start; $('back').onclick = $('quit').onclick = menu; $('resume').onclick = resume; $('keysbtn').onclick = () => { const h = $('keylist').hidden = !$('keylist').hidden; $('keysbtn').ariaExpanded = String(!h); };
}
boot().catch(e => { console.error(e); window.stuck(e.message || 'a game file did not load'); });

// Handle for the automated checks in test/
window.saltline = { cars, T, scene, U, get world() { return world; }, get models() { return models; }, get post() { return post; }, cam, renderer, start, get state() { return state; }, get scale() { return gov.scale; }, get avg() { return gov.avg; }, set auto(v) { auto = v; }, set view(v) { view = v; }, step, draw,
  jump(s) { cars.forEach((c, i) => { c.reset(s - i * 11, i % 2 ? 2.5 : -2, T.speed(s) * .8); c.prog = s - i * 11 - T.startS; }); timing.reset(cars, laps); clock = 5; state = 'race'; count = 0; board.lights(-1); $('hint').hidden = true; show(null); camT = null; }, timing, hud, set laps(n) { laps = n; }, setTime: n => pickTime(n), freeze() { last = 0; requestAnimationFrame = () => 0; } };
