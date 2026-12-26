import * as THREE from '../vendor/three.module.min.js';
import { buildTrack, clamp, lerp, smooth, EDGE } from './track.js';
import { Car, Driver, collide, keySteer, H, CG, AXLES } from './physics.js';
import { buildWorld } from './world.js';
import { U, tune } from './light.js';
import { loadCars } from './car.js';
import { Post, Glass, Bars, Smoke, Sparks, Skids, StartLine } from './fx.js';
import { Sound } from './audio.js';
import { Governor } from './governor.js';
import { Timing, fmt } from './timing.js';
import { buildHud, PLACES } from './hud.js';
import { touch, small, filled, fill, gate, covered, watch, pads, tilting } from './touch.js';
import { Room, SEATS, tidy, roomIn, deal, rides, draw as drawCars, pack, follow, settle } from './net.js';

const $ = i => document.getElementById(i), V3 = THREE.Vector3, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const PAINTS = [['Signal red', '#a80c0c', '#ee3b30'], ['Tangerine', '#cc3a02', '#ff7a2e'], ['Racing yellow', '#e0b000', '#ffdc2e'], ['Acid lime', '#7d9a05', '#b4d62a'], ['Lagoon', '#03606e', '#1fb3c4'], ['Deep blue', '#07204f', '#3f74dd'], ['Salt white', '#d9dcdc', '#cfd5da'], ['Jet black', '#07080a', '#8b93a0']];     // name, paint, and the brighter tone that stands for it on screen
const RIVALS = [['Mike', '#c9cdd0', '#e6ebf0'], ['Mr. Fring', '#0d1013', '#7b8596'], ['Heisenberg', '#d08a00', '#f5ae1b'], ['Pinkman', '#0b3f8f', '#4f94ff'], ['Saul', '#4c0f52', '#d071dc']];

const TIMES = { day: 'Day', golden: 'Golden hour', night: 'Night' }; let time = 'golden'; try { time = TIMES[localStorage.time] ? localStorage.time : time; } catch { }
let myName = '', paint = 0; try { myName = tidy(localStorage.name); paint = Math.max(0, PAINTS.findIndex(p => p[1] === localStorage.paint)); } catch { }
let laps = 1; try { laps = clamp(+localStorage.laps || 1, 1, 3); } catch { }
const T = buildTrack(), renderer = new THREE.WebGLRenderer({ canvas: $('c'), antialias: false, powerPreference: 'high-performance', stencil: false });
renderer.debug.checkShaderErrors = location.hash === '#debug';                 // asking for errors forces shaders to compile one by one
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
const scene = Object.assign(new THREE.Scene(), { matrixWorldAutoUpdate: false }), cam = new THREE.PerspectiveCamera(60, 1, .25, 9000), sound = new Sound();

// ---- race state ----
const me = new Car(T, 'You'), rivals = RIVALS.map(([n]) => new Car(T, n)), cars = [me, ...rivals], drivers = cars.map((c, i) => new Driver(c, i ? .985 : .96, i ? [0, 0, .6, -.6, 1, -1][i] : 0));
const info = cars.map((c, i) => ({ name: c.name, tone: i ? RIVALS[i - 1][2] : PAINTS[0][2], seat: i, grid: i || 6 }));
// Seats: car 0 is always the one driven here. Alone that is seat 0; in a room everybody keeps the seat the host gave them, and a computer driver has every seat without a person.
let crest = null, garage = null, ride = 0, net = null, seats = info.map(d => d.seat), humans = new Set([0]), slots = deal([0]), race = 0, turn = 0, luck = drawCars(), at = 0;                  // at: when the lights go out, on the host's clock
const mycard = () => ({ name: myName, paint, car: ride });
function cast(people = new Map([[0, mycard()]]), seat = 0) {
  seats = [seat, ...info.keys()].filter((s, i) => !i || s !== seat); humans = new Set(people.keys()); const drive = garage && rides(people, garage.list.length, luck);
  cars.forEach((c, i) => { const s = seats[i], p = people.get(s), r = RIVALS[s - 1]; c.far = false; c.name = i ? p?.name || r[0] : myName || 'You'; Object.assign(info[i], { name: c.name, tone: p ? PAINTS[p.paint][2] : r[2], seat: s, badge: drive && garage.badge(drive[s], !i), make: drive && garage.list[drive[s]].name }); models[i]?.paint(p ? PAINTS[p.paint][1] : r[1]); models[i]?.name(i ? c.name : myName); if (drive) { c.shape = garage.shapes[drive[s]]; models[i]?.wear(drive[s]); } }); board.who();
}
const timing = new Timing(T.len, [PLACES[1][1], PLACES[2][1]]); try { const q = JSON.parse(localStorage.record); if (q.lap > 0 && q.sec.length === 3 && q.tr.length === Math.floor(T.len / 20) + 1) timing.record = q; } catch { }
let board, state = 'load', clock = 0, wall = 0, count = 0, lamp = 0, view = 0, auto = false, wrong = 0, shake = 0, drifted = 0, order = cars, models = [], world, post, smoke, sparks, skids, glow, tails;
function grid() {
  cars.forEach((c, i) => { const slot = slots[seats[i]]; info[i].grid = slot + 1; Object.assign(c, { heard: 0, bump: 0, late: 0, power: 1 }); c.reset(T.startS - 7 - slot * 8.5, slot % 2 ? 2.9 : -2.9); c.prog = c.s - T.startS; c.nitro = i ? 30 : 45; c.hits.length = 0; c.touched = -9; c.in = { steer: 0, gas: 0, brake: 0, hand: false, nitro: false }; drivers[i].off = drivers[i].shoulder = 0; drivers[i].at = null; });
  timing.reset(cars, laps); clock = 0; wrong = 0; drifted = 0; order = timing.order(cars); $('warn').hidden = true; board.reset();
}
const show = id => { for (const i of ['menu', 'end', 'pause']) $(i).hidden = i !== id; $('hud').hidden = !!id; document.body.classList.toggle('driving', !id); };
const say = (t, kind) => board.say(t, kind);
// The menu shows the car above the sea; a room shows everybody's car in front of the start gantry, people first
const LINE = [[24, -.4], [22.4, 3.6], [22.4, -4.4], [16, 1.7], [16, -2.5], [15, 5.6]], star = () => page === 'room' ? cars[seats.indexOf(0)] : me;
const park = () => {
  cast(net?.ready ? net.people : undefined, net?.seat); slots = deal([seats[0]]); grid(); if (page !== 'room') return me.reset(shot.s, shot.d);
  [...seats].sort((a, b) => humans.has(b) - humans.has(a) || a - b).forEach((s, i) => cars[seats.indexOf(s)].reset(T.startS + LINE[i][0], LINE[i][1]));
};
function start() {
  const hold = 3.9 + Math.random() * .9; if (!net) { cast(); slots = deal([0], 0, mix); luck = drawCars(); return line(hold); } if (!net.host) return;
  const m = { k: 'start', race: race + 1, at: net.time() + hold + .3, hold, laps, time, luck, people: [...net.people], slots: deal([...net.people.keys()], turn++, mix) }; net.busy = true; net.share(); net.tell(m); together(m); luck = drawCars(); settings();                     // the next race's cars, already on show in the room afterwards
}
function together(m) { race = m.race; at = m.at; laps = clamp(m.laps | 0, 1, 3); if (m.time !== time && TIMES[m.time]) pickTime(m.time); luck = m.luck; cast(new Map(m.people), net.seat); slots = m.slots; cars.forEach((c, i) => { c.far = net.host ? i > 0 && humans.has(seats[i]) : i > 0; }); line(clamp(m.hold, 1, 9)); }
let hold = 0, form = []; const mix = a => a.map(v => [Math.random(), v]).sort((x, y) => x[0] - y[0]).map(x => x[1]);      // form: who is quick today, and each driver's good and bad spells: pace, phase, seconds
const kind = c => garage.list[models[cars.indexOf(c)].worn.i];                                                 // the car a seat drives, as in cars.json
function line(seconds) { grid(); form = mix([1, .993, .986, .979, .972]).map(k => [k, Math.random() * 6.3, 19 + Math.random() * 16]); show(null); state = 'count'; count = hold = seconds; board.lights(0); $('hint').hidden = false; camT = null; sound.start(cars.map(kind)); document.activeElement?.blur(); }
const menu = () => { if (net?.host && net.busy) { net.busy = false; net.tell({ k: 'stop' }); net.share(); } else if (net && state !== 'menu') net.tell({ k: 'out' }); state = 'menu'; park(); board.lights(-1); board.menu(); sound.ac?.suspend(); show('menu'); open(net ? 'room' : 'home'); };
const over = () => !net || [...humans].every(s => cars[seats.indexOf(s)].time);                                  // the results wait for the last person, not for the computer cars
function finish() {
  state = 'done'; left = 20; rest = 0; const by = d => cars.some(c => c !== me && Math.abs(c.prog - me.prog) < 14 && (c.d - me.d) * d > 0), near = Math.sign(me.d) || 1; me.halt = drivers[0].shoulder = by(near) && !by(-near) ? -near : near;
  order = timing.order(cars); const place = order.indexOf(me) + 1, other = order[place === 1 ? 1 : 0]; $('title').textContent = place === 1 ? 'You won' : `You finished ${['', '', 'second', 'third', 'fourth', 'fifth', 'last'][place]}`;
  $('sub').textContent = place === 1 ? `${timing.gap(me, other, clock).toFixed(3)} s ahead of ${other.name}` : `${(me.time - other.time).toFixed(3)} s behind ${other.name}`; hud(); sound.beep(660, .7); sound.beep(990, .9); sound.beep(1320, 1.2);
  board.flash(place === 1 ? 'Winner' : 'Finish', [`${place}${['', 'st', 'nd', 'rd'][place] || 'th'} place`, fmt(me.time)], true);
}

// ---- input ----
const keys = new Set, MAP = { ArrowUp: 'KeyW', ArrowDown: 'KeyS', ArrowLeft: 'KeyA', ArrowRight: 'KeyD', ShiftRight: 'ShiftLeft' }; let steer = 0;
addEventListener('keydown', e => {
  if (e.code === 'KeyF' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && e.target.type !== 'text' && state !== 'load') return fill();
  if (state === 'menu') return steerMenu(e); if (net && sound.ac?.state === 'suspended' && state !== 'menu') sound.ac.resume();    // a race the host started may begin before this page was allowed to make a sound
  const k = MAP[e.code] || e.code, racing = state === 'race' || state === 'count'; if (racing && ['Space', 'KeyW', 'KeyS', 'KeyA', 'KeyD'].includes(k)) e.preventDefault(); if (e.repeat) return; keys.add(k); if (touch.on && /^(Key[WASD]|Space|ShiftLeft)$/.test(k)) byTouch(false);
  if (k === 'KeyC' && racing) view = (view + 1) % 3; if (k === 'KeyT' && racing) board.toggle(); if (k === 'KeyM') { sound.mute(!sound.muted); say(sound.muted ? 'Sound off' : 'Sound on'); } if (k === 'KeyR' && state === 'race' && !veiled()) respawn(me);
  if ((k === 'KeyP' || k === 'Escape')) state === 'race' && !veiled() ? pause() : (state === 'pause' || veiled()) && resume();
});
addEventListener('keyup', e => keys.delete(MAP[e.code] || e.code)); const away = () => { keys.clear(); if (state === 'race' && !auto && !net) pause(); }; addEventListener('blur', away); document.addEventListener('visibilitychange', () => document.hidden && away());
const byTouch = on => { if (touch.on === on) return; touch.on = on; gate(); dispatchEvent(new Event('resize')); if (models.length) roster(); };
addEventListener('pointerdown', e => { byTouch(e.pointerType === 'touch'); if (net && state !== 'menu' && sound.ac?.state === 'suspended' && !small()) sound.ac.resume(); }, true); addEventListener('pointerup', () => { if (net && state !== 'menu' && sound.ac?.state === 'suspended') sound.ac.resume(); }, true);
const veiled = () => !!net && state === 'race' && !$('pause').hidden;                                          // with friends the race goes on behind the pause menu
const pause = () => { if (!net) { state = 'pause'; sound.ac?.suspend(); } $('halt').textContent = net ? 'The race goes on' : 'Paused'; $('restart').hidden = !!net && !net.host; $('restart').textContent = net ? 'Restart for everyone' : 'Restart race'; $('quit').textContent = !net ? 'Quit to menu' : net.host ? 'End race for everyone' : 'Leave race'; $('where').textContent = `P${order.indexOf(me) + 1} of ${cars.length}, lap ${me.lap + 1} of ${laps}, ${$('togo').textContent}`; show('pause'); $('resume').focus(); }, resume = () => { state = 'race'; show(null); sound.ac?.resume(); document.activeElement?.blur(); };
const respawn = c => { c.reset(c.s, clamp(c.d, -4, 4), 14); if (c === me) camT = null; };
function read(dt) {
  const I = me.in; if (auto) return; if (veiled()) { Object.assign(I, { steer: steer = 0, gas: 0, brake: 0, hand: false, nitro: false }); return; } const want = touch.on && touch.tilt !== null ? touch.tilt : (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
  I.steer = steer = keySteer(me, want, steer, dt); I.gas = keys.has('KeyW') ? 1 : 0; I.brake = keys.has('KeyS') ? 1 : 0; I.hand = keys.has('Space'); I.nitro = keys.has('ShiftLeft');
  if (touch.on) { const held = keys.has('Pad'), turning = Math.abs(want) > .25 && me.fwd > 14; I.hand = held && turning && me.drift < .25; I.brake = held && !turning ? 1 : 0; I.gas = 1 - I.brake; }      // one pad: turning it keeps a drift going, straight on it brakes
}

// ---- simulation tick, fixed 240 Hz ----
let acc = 0, slow = 0, rest = 0, left = 20;                                                                              // left: seconds until the results give way to the menu
function tick() {
  if (state === 'count') { for (const c of cars) { c.in.brake = 0; c.in.steer = 0; c.in.nitro = false; c.in.hand = true; c.rpm = lerp(c.rpm, 1100 + (c === me ? (keys.has('KeyW') || touch.on && keys.has('ShiftLeft') ? 6400 : 0) : 3600 + 2600 * Math.sin(wall * 5 + c.d)), .03); } return; }
  clock += H; const ai = (slow = (slow + 1) % 4) === 0;
  for (let i = 0; i < cars.length; i++) {
    const c = cars[i]; if (c.far) { settle(c, H, clock); if (ai && !c.parked && clock - c.heard > .7) drivers[i].update(H * 4, cars); }                 // nothing heard for a while: keep it on the road until the next report
    else if (ai && (i || auto || state === 'done')) { const gap = [...humans].reduce((a, s) => { const g = cars[seats.indexOf(s)].prog - c.prog; return Math.abs(g) < Math.abs(a) ? g : a; }, 1e9), k = i && state === 'race' ? clamp(gap / 700, -.09, .08) : 0; if (i && form.length) { const [pace, at, wave] = form[i - 1]; drivers[i].skill = pace + .014 * Math.sin(clock / wave * 6.3 + at); } drivers[i].update(H * 4, cars, 1 + k); c.power = 1 + clamp(gap / 900, -.12, .12) * (i ? 1 : 0); if (c.time) { c.in.nitro = false; } }
    if (!i && state === 'done') {                                                                                         // over the line: onto the shoulder, brake hard and stay there; the others drive on past
      const I = c.in, go = c.fwd > 1.5, tight = clock - c.time < 2 && (Math.abs(c.d) < T.halfAt(c.s) - 1 || rivals.some(o => { const g = c.prog - o.prog; return g > -5 && g < 45 && Math.abs(o.d - c.d) < 2.9; })), ease = clamp((rest += tight ? 0 : H) / 1, 0, 1); c.v.multiplyScalar(Math.max(0, 1 - (.22 + 7 / Math.max(1, c.v.length())) * ease * H));
      I.gas = 0; I.nitro = false; I.brake = go ? ease : 0; I.hand = !go; if (!go) c.parked = true;
    }
    c.step(); c.prog += c.advance; const e = timing.step(c, clock); if (e) { net?.tell({ k: 'sector', race, seat: seats[i], t: clock, top: c.top }); passed(c, e); }
    if (c.stuck > 1.7 && !c.far) respawn(c);
  }
  for (let i = 0; i < cars.length; i++) for (let j = i + 1; j < cars.length; j++) { if (cars[i].far && cars[j].far) continue; if (!i && state === 'done') { slip(cars[j]); continue; } const p = collide(cars[i], cars[j]); if (p > .6) for (const c of [cars[i], cars[j]]) if (c.far) c.bump = clock; if (p > .6 && i === 0) { cars[j].touched = p > 3 ? clock : cars[j].touched; cars[j].v0 = cars[j].fwd; cars[j].near = clock; } }
}

// Your race is over: nobody crashes into you any more. A car that comes too close is eased sideways past yours
function slip(o) {
  const gap = ((me.s - o.s) + T.len * 1.5) % T.len - T.len / 2, e = o.d - me.d, need = 2.25 - Math.abs(e); if (o.far || Math.abs(gap) > 7 || need <= 0) return; const k = Math.min(need, 1) * 9 * H * (Math.abs(me.d) > 3 ? -Math.sign(me.d) : Math.sign(e) || 1); o.p.x += T.rx[o.idx] * k; o.p.z += T.rz[o.idx] * k; o.w.y *= 1 - 5 * H;
}
function passed(c, e) {
  if (!e?.lap) return; if (c === me && e.record && !auto) { timing.record = e.record; try { localStorage.record = JSON.stringify(e.record); } catch { } }
  if (c === me && c.time) finish(); else if (c === me) { const to = laps - c.lap, best = timing.record?.lap; sound.beep(880, .3); sound.beep(1320, .5); board.flash(`Lap ${c.lap} complete`, [fmt(e.lap), !best ? '' : e.lap <= best ? 'New best lap' : `+${(e.lap - best).toFixed(3)} s to your best`, to === 1 ? 'Final lap' : `${to} laps to go`]); }
  else { if (humans.has(seats[cars.indexOf(c)]) && c.time) c.halt = Math.sign(c.d) || 1; if (e.fastest && laps > 1 && state === 'race') say(`Fastest lap, ${c.name}`, 'best'); }
}

// ---- racing with friends ----
const live = () => state === 'race' || state === 'done';
function join(id) {
  note(''); const r = net = new Room(mycard(), {
    change() { if (net !== r) return; if (!r.host) luck = r.set.luck; if (!r.host && state === 'menu') { if (TIMES[r.set.time] && r.set.time !== time) pickTime(r.set.time); laps = clamp(r.set.laps | 0, 1, 3); } if (state === 'menu') r.ready && page === 'join' ? open('room') : (park(), roster()); if (state === 'menu' && document.activeElement === document.body) $('copy').focus(); },
    closed(why) { if (net !== r) return; net = null; note(why); for (const c of cars) c.far = false; humans = new Set([seats[0]]); if (state === 'menu') { if (page === 'room') open('home'); else park(); } else { if (!$('pause').hidden) resume(); say('Connection lost, computer drivers take over', 'bad'); if (state === 'count') count = Math.max(count, .1); } roster(); },
    start(m) { if (net === r) together(m); },
    stop() { if (net === r && state !== 'menu') menu(); },
    out(seat) { if (net !== r || state === 'menu' || !humans.delete(seat)) return; const c = cars[seats.indexOf(seat)]; if (r.host) c.far = false; if (!c.time) say(`${c.name} left, a computer drives on`); },
    sector(m) { const c = cars[seats.indexOf(m.seat)]; if (net !== r || m.race !== race || !live() || !c?.far || c.time || !(m.t > c.mark) || m.t > clock + 1) return; c.top = Math.max(c.top, clamp(m.top, 0, 150)); passed(c, timing.split(c, m.t)); },
    cars(m) { if (net !== r || m.race !== race || !live()) return; for (const p of m.cars) { const c = cars[seats.indexOf(p.seat)]; if (!c?.far || m.clock <= c.heard || m.clock < c.bump && clock - c.heard < .3) continue; c.heard = m.clock; follow(c, p, m.clock, clock); } },     // a report from before a bump knows nothing of it
    tick() { if (net !== r) return; const t = performance.now(), raw = (t - last) / 1000; if (raw > .15 && state !== 'load') { last = t; step(Math.min(raw, .25)); } if (live()) r.ship(seat => pack(race, clock, r.host ? cars.map((c, i) => [seats[i], c]).filter(([s]) => s !== seat) : [[seats[0], me]])); }
  }, garage.list.length, PAINTS.length);
  r.set = { time, laps, luck }; r.begin(id); id ? roster() : open('room');
}
function leave() { const r = net; net = null; r?.close(); if (roomIn(location.hash)) history.replaceState(null, '', location.pathname + location.search); note(''); if (state !== 'menu') menu(); }
function invited() { const id = roomIn(location.hash); if (!id) return false; open('join'); $('code').value = spaced(id); if (myName) join(id); else if (!touch.on) $('name2').focus(); return true; }    // somebody with a saved name goes straight in
const spaced = id => id.slice(0, 3) + ' ' + id.slice(3);

// ---- menu pages ----
const note = t => { $('why2').textContent = $('why3').textContent = t; };
const wide = matchMedia('(min-width:1101px)'), pc = () => wide.matches && !touch.on; let turned = 0, spin = 0, lift = 0, grip = null;      // the car stands on a turntable: angle, speed, camera height, and the pointer that holds it
const HOLD = { home: 'home', race: 'race', join: 'race', keys: 'race', garage: 'garage', room: 'room' }; let page = 'home', sure = 0;
function open(p) {
  const from = page; page = p; sure = 0; $('menu').dataset.page = p; for (const [id, on] of [['p-setup', 'race room'], ['p-join', 'join'], ['p-garage', 'garage'], ['p-keys', 'keys']]) $(id).hidden = !on.split(' ').includes(p);
  for (const t of document.querySelectorAll('.tile')) t.classList.toggle('on', t.dataset.to === (p === 'home' ? from === 'home' || from === 'keys' ? 'race' : from : p));
  const next = framed(), cut = next.s !== shot.s; shot = next; if (cut) now = { ...shot }; park(); roster();
  (p === 'home' ? document.querySelector(from === 'keys' ? '#tokeys' : `.tile[data-to=${from}]`) || document.querySelector('.tile.on') : p === 'join' ? $(touch.on ? 'esc' : 'code') : p === 'garage' ? touch.on ? $('esc') : $('carlist').querySelector(':checked') : p === 'keys' ? $('esc') : $('go').disabled ? $('copy') : $('go')).focus({ preventScroll: true });
}
const framed = () => ({ ...SHOTS[HOLD[page]], ...pc() && WIDE[HOLD[page]] });
function dock() {                                                                                               // on a computer the car and paint choice stays below the car on every page, on a phone it is part of the garage
  const on = pc(), box = on ? $('dock') : document.querySelector('#p-garage .col'); document.body.classList.toggle('pc', on); if ($('carpick').parentNode === box) return; const at = document.activeElement; on ? box.append($('carpick'), $('paintpick')) : box.firstElementChild.after($('carpick'), $('paintpick')); if (at?.name === 'car' || at?.name === 'paint') at.focus(); shot = framed();
}
function visit(to) {                                                                                            // from any page straight to any other
  if (net?.ready && /race|join/.test(to)) return; note(''); if (to === 'garage' || to === 'keys') return open(to); if (to === 'room' && net && (net.ready || net.host)) return open('room'); if (net) leave(); to === 'room' ? join() : open(to);
}
function goBack() {
  if (page === 'home') return; if (net?.ready && page !== 'room') return open('room'); if (page === 'room' && net && !sure) { sure = setTimeout(() => { sure = 0; roster(); }, 3500); return roster(); }                       // a room is not closed by one stray key
  clearTimeout(sure); if (net) leave(); note(''); open('home');
}
function steerMenu(e) {                                                                                          // arrows walk through the page, a group of choices counts as one stop
  if (e.key === 'Escape') { e.preventDefault(); return goBack(); } const at = document.activeElement, text = at?.type === 'text'; if (!text && !e.ctrlKey && !e.metaKey && /^Key[AD]$/.test(e.code)) spin = e.code === 'KeyA' ? -2.2 : 2.2; const side = /^Arrow(Left|Right)$/.test(e.key); if (!/^Arrow/.test(e.key) || side && (text || at?.type === 'radio')) return;
  const stops = [...$('menu').querySelectorAll('button:enabled, input:enabled')].filter(x => x.offsetParent && (x.type !== 'radio' || x.checked)), i = stops.indexOf(at), n = stops[i + (/Right|Down/.test(e.key) ? 1 : -1)]; e.preventDefault(); (i < 0 ? stops[0] : n)?.focus();
}
function roster() {                                                                                             // what the open page says: who is in, and what a guest may touch
  const guest = net && !net.host, wait = net && !net.ready, host = net?.people.get(0)?.name; for (const id of ['times', 'laps']) $(id).closest('fieldset').disabled = !!guest;
  for (const [id, v] of [['times', time], ['laps', String(laps)]]) for (const r of $(id).querySelectorAll('input')) r.checked = r.value === v; if (!models.length) return;
  for (const t of document.querySelectorAll('.tile')) t.disabled = !!net?.ready && /race|join/.test(t.dataset.to); document.querySelector('.tile[data-to=room] b').textContent = net?.ready ? (guest ? 'Room' : 'Your room') : 'Create room';
  $('esc').hidden = page === 'home'; $('hint2').hidden = page !== 'home'; $('escword').textContent = page !== 'room' ? 'Back' : sure ? (guest ? 'Press again to leave the room' : 'Press again to close the room for everyone') : guest ? 'Leave room' : 'Close room';
  $('heading').textContent = page !== 'room' ? 'Race' : wait ? 'Opening room' : guest ? `${host}’s room` : 'Your room'; $('invite').hidden = page !== 'room'; $('count').textContent = page !== 'room' || wait ? '' : `${humans.size} of ${SEATS} drivers here${humans.size < SEATS ? `, computer drivers take the other ${SEATS - humans.size}` : ''}`; $('dist').textContent = `${(T.len * laps / 1000).toFixed(1)} km`;
  $('lineup').replaceChildren(...(page !== 'race' ? [] : info.slice(1).map((d, i) => { const li = document.createElement('li'), n = document.createElement('b'), k = document.createElement('span'); li.style.setProperty('--c', d.tone); n.textContent = d.name; k.textContent = kind(cars[i + 1]).name; li.append(document.createElement('i'), n, k); return li; })));
  $('roomcode').textContent = wait || !net ? '··· ···' : spaced(net.id); $('copy').disabled = !!wait; $('copy').textContent = shares() ? 'Share link' : 'Copy link';
  $('go').disabled = !!(guest || wait); $('go').textContent = wait ? 'Connecting' : guest ? (net.busy ? 'Race in progress' : `Waiting for ${host}`) : 'Start race'; $('enter').disabled = !!wait; $('enter').textContent = wait ? 'Connecting' : 'Join';
  $('seats').hidden = page !== 'room'; $('seats').replaceChildren(...(page !== 'room' || wait ? [] : info.map((d, i) => { const s = seats[i], p = humans.has(s), li = document.createElement('li'), b = document.createElement('b'), t = document.createElement('span'); b.textContent = d.name; t.textContent = !p ? 'Computer' : i === 0 ? (myName ? 'You' : '') : s ? 'Friend' : 'Host'; const k = document.createElement('small'); k.textContent = kind(cars[i]).name; li.style.setProperty('--c', d.tone); li.className = p ? 'in' : ''; li.append(b, t, k); return li; })));
}
const tag = new V3; function labels() {                                                                          // names stand above the cars in the room
  if (page !== 'room') return; const w = innerWidth, h = innerHeight, rows = [[], []];
  [...$('seats').children].forEach((li, i) => { const back = cars[i].s > T.startS + 18; tag.copy(cars[i].p); tag.y += back ? 1.05 : 2.1; tag.project(cam); li.half ||= li.offsetWidth / 2 + 5; li.from ??= (q => q < w / 2 ? q : 0)(document.querySelector('#p-setup .col').getBoundingClientRect().right); rows[+back].push({ li, x: (tag.x + 1) / 2 * w, y: (1 - tag.y) / 2 * h }); });      // measured once: roster() makes new ones when a text changes
  for (const row of rows) { row.sort((a, b) => a.x - b.x); for (let n = 0; n < 8; n++) for (let i = 0; i < row.length; i++) { if (!i) { row[0].x = Math.max(row[0].x, row[0].li.from + row[0].li.half); continue; } const a = row[i - 1], b = row[i], o = a.li.half + b.li.half - (b.x - a.x); if (o > 0) { a.x -= o / 2; b.x += o / 2; } } for (const { li, x, y } of row) li.style.transform = `translate(${clamp(x, li.half + 8, w - li.half - 8).toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%)`; }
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
const SHOTS = { home: { s: 1612, d: 1, yaw: -.62, dist: 8.6, h: .42, up: -.32, side: 0, fov: 35 }, race: { s: 1612, d: 1, yaw: -.5, dist: 9.6, h: .45, up: .02, side: -1.75, fov: 35 }, garage: { s: 1612, d: 1, yaw: -.86, dist: 9, h: .4, up: .02, side: -1.45, fov: 35 }, room: { s: 0, d: 0, yaw: -.13, dist: 14, h: 1.15, up: 1.1, side: -2.9, fov: 38 } };
const WIDE = { home: { side: -1.5, up: .38, dist: 9.8 }, race: { side: -2.15, up: .42, dist: 10.6 }, garage: { side: -2.15, up: .42, dist: 10.6 }, room: { side: -3.4, up: .3, dist: 15.5 } };                 // on a computer: room for the entries, the page and the cars below
let camT = null, fov = 60, swing = 0, shot = SHOTS.home, now = { ...shot }, cine = false; const dir = new V3, look = new V3, f = new V3, tmp = new V3, G = {};
function camera(dt) {
  f.set(0, 0, 1).applyQuaternion(me.q); const v = Math.max(0, me.fwd);
  if (crest) crest.visible = state === 'menu' && !cine && (page === 'garage' || pc() && page !== 'room' && page !== 'keys');
  if (state === 'load' || state === 'menu' || cine) { f.set(0, 0, 1).applyQuaternion(star().q);                                                                    // the menu: a slow drift around the car, with room beside it for the page
    swing += dt * (calm ? 0 : .1); for (const k in shot) if (k !== 's') now[k] += (shot[k] - now[k]) * (1 - Math.exp(-dt * 4)); const wide = cam.aspect > 1.2, c = star(), a = Math.atan2(f.x, f.z) + now.yaw + Math.sin(swing) * (page === 'room' ? .03 : .07); tmp.set(Math.sin(a), 0, Math.cos(a));
    cam.position.copy(c.p).addScaledVector(tmp, now.dist * (wide ? 1 : 1.3)); cam.position.y += now.h + lift + .08 * Math.sin(swing * .7); look.copy(c.p); if (wide) look.addScaledVector(new V3(tmp.z, 0, -tmp.x), now.side); look.y += now.up; cam.up.set(0, 1, 0); cam.lookAt(look); fov = now.fov;
    if (crest) { crest.userData.show(models[0].worn?.i ?? ride); crest.position.copy(c.p).addScaledVector(tmp, -3.2); crest.position.y += 1.72; crest.material.color.setScalar(world?.light.name === 'night' ? .7 : 2.4); crest.rotation.y = Math.atan2(tmp.x, tmp.z); }
  }
  else if (state === 'done' && !$('end').hidden) { swing += dt * .3; const side = -Math.sign(me.d) || 1, a = Math.atan2(T.rx[me.idx] * side, T.rz[me.idx] * side) + Math.sin(swing) * .95; cam.position.copy(me.p).add(tmp.set(Math.sin(a) * 8.6, 1.7, Math.cos(a) * 8.6)); look.copy(me.p); if (cam.aspect > 1.2) look.addScaledVector(new V3(Math.cos(a), 0, -Math.sin(a)), -3.1); cam.up.set(0, 1, 0);           // from the road side, clear of posts and barrier
    cam.lookAt(look); fov = 50; }
  else {
    tmp.copy(f).setY(f.y * .5); if (v > 6) tmp.addScaledVector(dir.copy(me.v).setY(me.v.y * .35).normalize(), .9); tmp.normalize(); if (!camT) camT = { d: tmp.clone(), b: 0, r: 0 }; camT.d.lerp(tmp, 1 - Math.exp(-dt * 7.5)).normalize(); camT.b += (me.boost - camT.b) * (1 - Math.exp(-dt * 3));
    const back = [5.5, 7.8, 0][view], up = [1.45, 2.3, .68][view], n = smooth(10, 95, v), a = calm ? 0 : shake * .09 + n * n * .010 + camT.b * .012 + (me.rough ? .02 * Math.min(1, v / 20) : 0), t = wall * 34;
    if (view === 2) { const [cy, cz] = (garage?.shapes[models[0]?.worn?.i] || me.shape).cam; cam.position.copy(me.p).addScaledVector(f, cz).addScaledVector(tmp.set(0, 1, 0).applyQuaternion(me.q), cy); look.copy(cam.position).addScaledVector(f, 10).addScaledVector(tmp, -.3); cam.up.copy(tmp).lerp(new V3(0, 1, 0), .5); if (a) { cam.position.x += Math.sin(t * 1.3) * a * .15; cam.position.y += Math.sin(t * 1.9 + 1) * a * .15; cam.position.z += Math.sin(t * 1.1 + 2) * a * .15; look.x += Math.sin(t * 1.3) * a * 2.5; look.y += Math.sin(t * 1.9 + 1) * a * 2.5; look.z += Math.sin(t * 1.1 + 2) * a * 2.5; } }
    else { cam.position.copy(me.p).addScaledVector(camT.d, -(back + n * .5 + camT.b * .9)); cam.position.y += up; look.copy(me.p).addScaledVector(camT.d, 7).addScaledVector(f, 2); look.y += .62; if (a) { cam.position.x += Math.sin(t * 1.3) * a; cam.position.y += Math.sin(t * 1.9 + 1) * a; cam.position.z += Math.sin(t * 1.1 + 2) * a; } T.ground(cam.position.x, cam.position.z, me.idx, G); const lim = G.w + EDGE - .6; if (Math.abs(G.d) > lim) { const k = (Math.abs(G.d) - lim) * -Math.sign(G.d); cam.position.x += G.rx * k; cam.position.z += G.rz * k; T.ground(cam.position.x, cam.position.z, G.i, G); } const cd = Math.hypot(cam.position.x - me.p.x, cam.position.z - me.p.z); if (cd < 3.4) cam.position.y = Math.max(cam.position.y, me.p.y + lerp(1.85, up, smooth(2, 3.4, cd))); cam.position.y = Math.max(cam.position.y, G.h + .55); if (T.galleryW(G.s) > .05) cam.position.y = Math.min(cam.position.y, G.h + 5.3); camT.r += (clamp(me.w.y * .035, -.05, .05) - camT.r) * (1 - Math.exp(-dt * 5)); cam.up.set(Math.sin(camT.r) * camT.d.z, 1, -Math.sin(camT.r) * camT.d.x); }
    shake *= Math.exp(-dt * 6);
    cam.lookAt(look); const want = [57, 55, 68][view] + n * 17 + camT.b * 9; fov += (want - fov) * (1 - Math.exp(-dt * 4));
  }
  if (Math.abs(cam.fov - fov) > .01) { cam.fov = fov; cam.updateProjectionMatrix(); }
}

// ---- HUD ----
const choices = (box, name, list, now, pick) => $(box).append(...list.map(([value, text, color, image]) => { const l = document.createElement('label'), r = Object.assign(document.createElement('input'), { type: 'radio', name, value, checked: value === now }), s = document.createElement('span'); if (color) { s.style.setProperty('--c', color); l.title = r.ariaLabel = text; } else s.textContent = text; l.append(r, s); if (image) l.append(Object.assign(new Image(), { src: image, alt: '' })); r.onchange = () => { pick(value); try { localStorage[name] = value; } catch { } }; return l; }));
const shares = () => touch.on && !!navigator.share;
let way = 'taps'; try { if (localStorage.way === 'tilt') way = 'tilt'; } catch { }
async function steerBy(to) {
  way = to; const works = await tilting(to === 'tilt') || !touch.on; if (!works) { way = 'taps'; note('This browser gives no access to a motion sensor, so the arrows stay.'); } try { localStorage.way = way; } catch { }
  for (const r of $('ways').querySelectorAll('input')) r.checked = r.value === way; $('tapway').textContent = way === 'tilt' ? 'Arrows to steer' : 'Tilt to steer';
}
const settings = () => { if (net?.host) { net.set = { time, laps, luck }; net.share(); } };
function setup() {
  const names = document.querySelectorAll('.name.text'); board = buildHud(T, timing, cars, info);
  const mine = () => { $('paintname').textContent = PAINTS[paint][0]; $('mypaint').style.setProperty('--c', PAINTS[paint][1]); info[0].tone = PAINTS[paint][2]; info[0].name = me.name = $('myname').textContent = myName || 'You'; models[0]?.name(myName); board.who(); net?.rename(mycard()); }; mine();
  for (const n of names) { n.value = myName; n.oninput = () => { myName = tidy(n.value); for (const o of names) if (o !== n) o.value = myName; mine(); try { localStorage.name = myName; } catch { } }; n.onchange = () => { n.value = myName; }; }
  choices('paintlist', 'paint', PAINTS.map(p => [p[1], p[0], p[1]]), PAINTS[paint][1], c => { paint = PAINTS.findIndex(p => p[1] === c); models[0]?.paint(c); mine(); });
  choices('times', 'time', Object.entries(TIMES).map(([k, v]) => [k, v, null, `assets/time_${k}.webp`]), time, k => { if (world) pickTime(k); else time = k; settings(); }); choices('laps', 'laps', [['1', '1'], ['2', '2'], ['3', '3']], String(laps), n => { laps = +n; settings(); roster(); });
  let q = 'auto'; try { q = QUALITY[localStorage.quality] ? localStorage.quality : q; } catch { } choices('quality', 'quality', Object.entries(QUALITY).map(([k, v]) => [k, v[0]]), q, quality); quality(q); $('tapquality').onclick = () => { const k = Object.keys(QUALITY); quality(k[(k.indexOf($('tapquality').value) + 1) % k.length]); };
  choices('ways', 'way', [['taps', 'Arrows'], ['tilt', 'Tilt']], way, steerBy); pads(keys); $('padpause').onclick = pause; for (const b of document.querySelectorAll('.full')) b.onclick = () => fill();
  $('tapcam').onclick = () => { view = (view + 1) % 3; resume(); }; $('tapback').onclick = () => { respawn(me); resume(); }; $('tapmute').onclick = () => { sound.mute(!sound.muted); $('tapmute').textContent = sound.muted ? 'Sound on' : 'Sound off'; }; $('tapway').onclick = () => steerBy(way === 'tilt' ? 'taps' : 'tilt');
  watch(own => { for (const b of document.querySelectorAll('.full span')) b.textContent = filled() ? 'Exit fullscreen' : 'Fullscreen'; if (!filled() && !own && state === 'race' && !net && !auto) pause(); });                   // Esc leaves the full screen and lands in the pause menu
  if (way === 'tilt') window.DeviceOrientationEvent?.requestPermission ? addEventListener('click', () => steerBy('tilt'), { once: true }) : steerBy('tilt');
  const link = () => `${location.origin}${location.pathname}#room=${net.id}`; $('copy').onclick = async () => { if (shares()) return navigator.share({ title: 'Apex Coast', url: link() }).catch(() => { }); try { await navigator.clipboard.writeText(link()); $('copy').textContent = 'Copied'; setTimeout(roster, 2500); } catch { prompt('Send this link to your friends', link()); } };
  for (const b of document.querySelectorAll('[data-to]')) b.onclick = () => visit(b.dataset.to); $('esc').onclick = goBack;
  for (const t of document.querySelectorAll('.tile')) { t.onpointerenter = e => { if (e.pointerType === 'mouse' && page === 'home') t.focus({ preventScroll: true }); }; t.onfocus = () => { if (page !== 'home') return; for (const o of document.querySelectorAll('.tile')) o.classList.toggle('on', o === t); }; }
  const M = $('menu'); M.onpointerdown = e => { if (e.button || e.target.closest('button, input, label, .col, .tiles, #dock')) return; grip = { x: e.clientX, y: e.clientY, t: e.timeStamp }; M.setPointerCapture(e.pointerId); M.classList.add('held'); };
  M.onpointermove = e => { if (!grip) return; const d = (e.clientX - grip.x) * .0075; turned += d; spin = d / Math.max(.004, (e.timeStamp - grip.t) / 1000); lift = clamp(lift + (e.clientY - grip.y) * .008, -.25, 2.6); grip = { x: e.clientX, y: e.clientY, t: e.timeStamp }; }; M.onpointerup = M.onpointercancel = e => { if (grip && e.timeStamp - grip.t > 80) spin = 0; grip = null; M.classList.remove('held'); };
  $('p-join').onsubmit = e => { e.preventDefault(); if (net) return; const id = roomIn($('code').value); if (id) join(id); else { note('A room code has six letters and numbers, like ABC 234.'); $('code').focus(); } };
  addEventListener('hashchange', () => { if (!roomIn(location.hash) || !world) return; if (net) { const r = net; net = null; r.close(); if (state !== 'menu') menu(); } invited(); });
}
function showroom() {
  const now = () => { const k = garage.list[ride]; const at = k.name.indexOf(' '), name = k.name.slice(at + 1); $('carmake').textContent = k.name.slice(0, Math.max(0, at)); $('carname').textContent = name; $('carname').style.setProperty('--n', name.length);
    $('spec').replaceChildren(...[['Length', `${k.length.toFixed(2)} m`], ['Width', `${k.width.toFixed(2)} m`], ['Height', `${k.height.toFixed(2)} m`], ['Rev limit', k.sound ? `${k.sound.limit.toLocaleString('en')} rpm` : '–']].map(([a, b]) => { const d = document.createElement('div'), t = document.createElement('dt'), v = document.createElement('dd'); t.textContent = a; v.textContent = b; d.append(t, v); return d; })); };
  choices('carlist', 'car', garage.list.map((k, i) => [k.id, k.name, '#fff', garage.picture(i)]), garage.list[ride].id, id => { ride = garage.list.findIndex(k => k.id === id); models[0].wear(ride); now(); net?.rename(mycard()); }); now();
  [...$('carlist').children].forEach((l, i) => { l.onpointerenter = () => garage.load(i).catch(() => { }); });
}
async function stock() {                                                                                         // fetches the other cars one by one while somebody is in the menu, so that picking one shows it in full at once; phones fetch only what is picked
  if (small() || navigator.connection?.saveData) return; for (let i = 0; i < garage.list.length; i++) { while (state !== 'menu') await new Promise(r => setTimeout(r, 1500)); await garage.load(i).catch(() => { }); }
}
let visSig = '';
function hud() {
  order = timing.order(cars); board.update(order, clock, state); if (state === 'done') { if ($('end').hidden && clock - me.time > 3.2) { show('end'); if (!net) $('again').focus(); } if (!$('end').hidden) board.results(order, clock); const n = Math.max(1, Math.ceil(left)), end = over(); $('again').hidden = !!net && !(net.host && end); $('back').textContent = !net ? `Main menu in ${n} s` : end ? `Lobby in ${n} s` : net.host ? 'End race for everyone' : 'Lobby'; } if (state === 'race' && clock > .8) board.lights(-1); if (clock > 5) $('hint').hidden = true;
  const v = `${+$('hud').hidden}${+$('mirror').hidden}${+$('say').hidden}${+$('lights').hidden}${+$('hint').hidden}`; if (v !== visSig) { visSig = v; if (post?.glass) post.glass.stale = true; }
}

// ---- frame loop with a resolution governor for laptops ----
let last = 0, hudIn = 0, still = 0, cap = Math.min(devicePixelRatio, small() ? 2 : 1.5); const gov = new Governor(), QUALITY = { auto: ['Auto', ...small() ? [.75, .55] : [.9, .75]], high: ['High', 1, .9], smooth: ['Smooth', .75, .6] };
function quality(q) { const [name, start, min] = QUALITY[q]; gov.use(start, min); if (world) rescale(); try { localStorage.quality = q; } catch { } for (const r of $('quality').querySelectorAll('input')) r.checked = r.value === q; $('tapquality').textContent = `Picture: ${name}`; $('tapquality').value = q; }
function resize() { const w = innerWidth, h = innerHeight; renderer.setPixelRatio(1); renderer.setSize(Math.round(w * cap), Math.round(h * cap), false); rescale(); cam.aspect = w / h; cam.updateProjectionMatrix(); }
function rescale() { const k = cap * gov.scale, h = Math.round(innerHeight * k); post?.size(Math.round(innerWidth * k), h); }
addEventListener('resize', () => { resize(); if (models.length) dock(); still = 0; if (post?.glass) post.glass.stale = true; });
function frame(now) {
  requestAnimationFrame(frame); const raw = (now - last) / 1000; last = now; const dt = clamp(raw, .001, .05); if (state === 'load') return; still = state === 'pause' ? still + dt : 0; if (still > .5) return; step(dt); draw(dt);                     // paused: the picture stands, so stop drawing it
  if (gov.tick(raw)) rescale();
}
function step(dt) {
  if (state === 'pause' || state !== 'menu' && !net && covered()) return; wall += dt; read(dt); if (state === 'done' && over() && (left -= dt) <= 0) menu();
  if (state === 'count') {                                                                                      // five red lights, a pause of random length, then out
    count = net ? at - net.time(last / 1000) : count - dt; const n = clamp(Math.floor((hold - count) / .65), 0, 5); board.lights(n); if (n > lamp) sound.beep(520, .18); lamp = n; if (count <= 0) { state = 'race'; lamp = 0; board.lights(0); sound.beep(1040, .6); for (const c of cars) c.in.hand = false; }
  }
  if (state !== 'menu') { if (net && live()) { const t = net.time(last / 1000) - at; clock = Math.max(clock, t - .4); acc = t - clock; } else acc += dt; while (acc >= H) { acc -= H; tick(); } reward(dt); effects(dt); }
  cars.forEach((c, i) => models[i].sync(c, wall)); if (state === 'menu') { if (!grip) { turned += spin * dt; spin *= Math.exp(-dt * 3.2); } models[0].turn(turned); } if (state !== 'menu' && (hudIn -= dt) <= 0) { hudIn = .066; hud(); } const near = rivals.reduce((a, c) => c.p.distanceToSquared(me.p) < a.p.distanceToSquared(me.p) ? c : a); if (state === 'menu') sound.load(kind(me)); else sound.update(me, near, kind);
}
// Headlights: the player's beam is worked out inside every material, from these four uniforms
const beamAt = new V3, quat = new THREE.Quaternion;
function headlight() {                                                                                          // in the menu the same beam is a studio lamp above the car, so the paint can be judged
  const D = U.uHD.value, R = U.uHR.value, P = U.uHP.value, lamp = state === 'menu'; U.uHI.value = lamp ? { day: 4.5, golden: 3, night: 5 }[world.light.name] : world.light.beam; scene.environmentIntensity = world.light.up * (lamp && world.light.name === 'night' ? 5 : 1); lamp ? U.uHC.value.set(1, .97, .88) : U.uHC.value.set(.60, .83, 1.22);
  if (lamp) { const c = star(); P.copy(cam.position).lerp(c.p, .45); P.y += 4.2; D.copy(c.p).sub(P).normalize(); R.set(D.z, 0, -D.x).normalize(); } else { D.set(0, -.035, 1).normalize().applyQuaternion(me.q); R.set(1, 0, 0).applyQuaternion(me.q); P.copy(me.p).add(beamAt.set(0, .28, 2.4).applyQuaternion(me.q)); }
  U.uHU.value.crossVectors(D, R);
}
const endA = new V3(), endB = new V3(), back = new V3();                                       // each car's lamps: from x, to x, height, along, half thickness
function rearLights() { rivals.forEach((c, i) => { const m = models[i + 1], l = m.brake.emissiveIntensity * 1.6; back.set(0, 0, -1).applyQuaternion(c.q); for (let j = 0; j < 4; j++) { const [x0, x1, y, z, r] = m.lamps[j] || [0, 0, 0, 0, 0]; tails.set(i * 4 + j, endA.set(x0, y - CG, z + AXLES).applyQuaternion(c.q).add(c.p), endB.set(x1, y - CG, z + AXLES).applyQuaternion(c.q).add(c.p), r, r ? [l, l * .035, l * .015] : [0, 0, 0], 0, back, 0, 22); } }); }
function draw(dt) { camera(dt); const racing = state === 'race' && !cine && $('pause').hidden; post.glass.tags(cars, info, cam, dt, (state === 'race' || state === 'count') && !cine && $('pause').hidden && $('flash').hidden); headlight(); post.fin.uniforms.lens.value = state === 'menu' ? cam.position.distanceTo(star().p) + (page === 'room' ? 9 : 4) : 0; if (state === 'menu') labels(); if (state !== 'menu') board.gauge(post.glass.u, dt, clock); world.update(wall, cam); glow.update(state === 'menu' || state === 'count' ? 1e9 : T.len * (me.lap + 1) - me.prog, state === 'menu' ? 9 : clock - me.lapStart, me.lap >= laps - 1, wall, me.time); scene.updateMatrixWorld(); rearLights(); post.render(scene, cam, models.map(m => m.root), dt, cine && state !== 'menu', racing && !$('mirror').hidden ? me : null); }      // motion blur only for the menu's still pictures: in a race it smears the scenery

async function pickTime(name) { time = name; await world.setTime(name); if (time !== name) return; for (const m of models) m.root.visible = false; world.bake(); for (const m of models) m.root.visible = true; post.gain(world.light.gain); for (const m of models) m.night(world.light.beam); try { localStorage.time = name; } catch { } }
async function boot() {
  setup(); park(); board.menu(); requestAnimationFrame(frame); const lap = document.querySelector('#trace .lap'), set = (p, text = 'Loading the course') => { const n = Math.round(p * 96); $('pct').textContent = n + '%'; $('step').textContent = text; lap.setAttribute('stroke-dasharray', `${n} 100`); }; set(0);
  let mine; try { mine = localStorage.car; } catch { } const [w, cs] = await Promise.all([buildWorld(scene, renderer, T, time, set), loadCars(mine)]); world = w; garage = cs; ride = cs.first;
  models = cars.map((c, i) => garage.make({ color: i ? RIVALS[i - 1][1] : PAINTS[paint][1], lod: i > 0 })); for (const m of models) scene.add(m.root, m.blob); scene.add(crest = garage.emblem()); cast(); showroom(); const rack = garage.rack(); scene.add(rack);
  smoke = new Smoke(scene); sparks = new Sparks(scene); skids = new Skids(scene); glow = new StartLine(scene, T); tails = new Bars(scene, rivals.length * 4); post = new Post(renderer, cars.length); post.glass = new Glass(); await pickTime(time); resize(); cars.forEach((c, i) => models[i].sync(c, 0)); camera(.016); world.update(0, cam);
  set(1, 'Preparing graphics'); renderer.setRenderTarget(post.main); const ready = renderer.compileAsync(scene, cam); renderer.setRenderTarget(null); await ready; state = 'menu'; draw(.016); renderer.getContext().finish(); scene.remove(rack);        // take the first-frame hitch now, not on the Start click
  const b = $('go'); b.disabled = false; $('menu').inert = false; $('load').classList.add('gone'); setTimeout(() => $('load').hidden = true, 900); b.onclick = $('again').onclick = start; $('restart').onclick = start; $('back').onclick = $('quit').onclick = menu; $('resume').onclick = resume; dock(); if (!invited()) open('home'); stock(); try { sessionStorage.removeItem('renewed'); } catch { }
}
boot().catch(e => { console.error(e); window.stuck(e.message || 'a game file did not load'); });

// Handle for the automated checks in test/
window.game = { cars, T, scene, U, get world() { return world; }, get models() { return models; }, get garage() { return garage; }, get post() { return post; }, cam, renderer, start, get state() { return state; }, get scale() { return gov.scale; }, get avg() { return gov.avg; }, set auto(v) { auto = v; }, set view(v) { view = v; }, step, draw,
  jump(s) { cars.forEach((c, i) => { c.reset(s - i * 11, i % 2 ? 2.5 : -2, T.speed(s) * .8); c.prog = s - i * 11 - T.startS; }); timing.reset(cars, laps); clock = 5; state = 'race'; count = 0; board.lights(-1); $('hint').hidden = true; show(null); camT = null; }, timing, hud, set laps(n) { laps = n; }, setTime: n => pickTime(n), get clock() { return clock; }, get room() { return { net, seats, humans }; }, film(q, playing) { shot = q; now = { ...q }; cine = true; state = playing ? 'race' : 'menu'; clock = 9; }, freeze() { last = 0; requestAnimationFrame = () => 0; } };
