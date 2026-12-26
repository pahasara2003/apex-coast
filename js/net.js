// Racing with friends, without a server of our own: one browser opens a room, the others connect straight to it, and PeerJS only introduces them to each other.
// Seats are numbered 0 to 5. Seat 0 opened the room; it also drives the computer cars and passes on what the others send.
import { Vector3, Quaternion } from '../vendor/three.module.min.js';
export const SEATS = 6;
const VERSION = 2, PREFIX = 'apexcoast-', SIZE = 20, SILENT = 9, WAIT = 20;                                   // SILENT: seconds without a word before somebody counts as gone
// Finding a way to each other: the first two tell a browser its public address, which is enough on most networks. Where direct connections are blocked, the relay passes everything on.
// Its login is public by nature, as every player's browser needs it; it opens nothing but a small free monthly allowance (Metered, 500 MB) and can be replaced in their dashboard.
const HELP = { iceServers: [{ urls: ['stun:stun.l.google.com:19302', 'stun:stun.cloudflare.com:3478'] }, { urls: [':80', ':80?transport=tcp', ':443'].map(p => 'turn:global.relay.metered.ca' + p).concat('turns:global.relay.metered.ca:443?transport=tcp'), username: 'ff80c31fe12ef773aa160001', credential: 'R3dhCpGCf+uZ1nf3' }] };
export const now = () => performance.now() / 1000;
// Names come from other people's browsers and end up on the page: no markup, no control characters, twelve letters at most
export const tidy = s => [...String(s ?? '').normalize('NFC').replace(/[\p{C}<>&"]/gu, '').replace(/\s+/g, ' ').trim()].slice(0, 12).join('').trim();
// Room codes: six characters to read out or type, without the look-alikes 0, O, 1 and I. A whole link works too.
const LETTERS = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ', newRoom = () => Array.from(crypto.getRandomValues(new Uint8Array(6)), b => LETTERS[b % 32]).join('');
export const roomIn = text => /(?:^|#room=)([2-9A-HJ-NP-Z]{3})[\s-]?([2-9A-HJ-NP-Z]{3})$/i.exec(String(text).trim())?.slice(1).join('').toUpperCase();
// Starting places by seat: computer cars in front, people behind them, taking turns from race to race
export function deal(people, turn = 0, mix = a => a) { const out = [], rest = mix([...Array(SEATS).keys()].filter(s => !people.includes(s))); rest.forEach((s, i) => { out[s] = i; }); people.forEach((s, i) => { out[s] = rest.length + (i + turn) % people.length; }); return out; }

// Which car stands in which seat, the same on every screen: people drive what they chose, each computer driver the car of its own seat number, or one nobody has if that is taken
export function rides(people, count) {                                                                         // people: seat -> { car }
  const out = [], used = Array(count).fill(0), take = (s, k) => { out[s] = k; used[k]++; }; for (const [s, p] of people) take(s, p.car < count ? p.car : 0);
  for (let s = 0; s < SEATS; s++) if (out[s] === undefined) { const cost = k => used[k] * 9 + (k === s ? 0 : k && k < SEATS ? 2 : 1); take(s, used.reduce((a, _, k) => cost(k) < cost(a) ? k : a, 0)); } return out;
}

// ---- cars on the wire: race number, race clock, then twenty numbers per car ----
export function pack(race, clock, list) {                                                                      // list: [seat, car]
  const f = new Float32Array(2 + list.length * SIZE); f[0] = race; f[1] = clock;
  list.forEach(([seat, c], i) => { const I = c.in; f.set([seat, ...c.p, c.q.x, c.q.y, c.q.z, c.q.w, ...c.v, ...c.w, I.steer, I.gas, I.brake, (I.hand ? 1 : 0) + (I.nitro ? 2 : 0) + (c.parked ? 4 : 0), c.nitro, c.prog], 2 + i * SIZE); }); return f.buffer;
}
export function unpack(buf) {
  if (!(buf instanceof ArrayBuffer) || buf.byteLength % 4 || buf.byteLength > 4 * (2 + SEATS * SIZE)) return null; const f = new Float32Array(buf), n = (f.length - 2) / SIZE; if (n < 1 || n % 1 || !f.every(x => Math.abs(x) < 1e5)) return null;
  return { race: f[0], clock: f[1], cars: Array.from({ length: n }, (_, i) => { const a = f.subarray(2 + i * SIZE); return { seat: a[0], p: a.subarray(1, 4), q: a.subarray(4, 8), v: a.subarray(8, 11), w: a.subarray(11, 14), steer: a[14], gas: a[15], brake: a[16], flags: a[17], nitro: a[18], prog: a[19] }; }) };
}
// A car driven elsewhere runs the same physics here with the same controls. A report says where it really was a moment ago; it is held against where the copy was at that moment,
// and only the difference is worked off, over a few frames. So a report may come late, up to a second and a half, and nothing is pulled back or jumps.
const SOFT = 8, PAST = 1.5, D = new Vector3, S = new Quaternion, Q = new Quaternion, E = new Quaternion;
export function follow(c, r, sent, clock) {                                                                    // sent, clock: when the report left and what time it is now
  const age = clock - sent, L = c.past || [], k = L.findLastIndex(o => o.t <= sent), o = L[k], n = L[k + 1]; c.off ||= new Vector3; c.turn ||= new Quaternion;
  Object.assign(c.in, { steer: r.steer, gas: r.gas, brake: r.brake, hand: !!(r.flags & 1), nitro: !!(r.flags & 2) }); c.parked = !!(r.flags & 4); c.nitro = r.nitro; Q.fromArray(r.q).normalize();
  if (o && n) {
    const f = (sent - o.t) / (n.t - o.t), dv = o.v.clone().lerp(n.v, f).negate().add(D.fromArray(r.v)), dw = o.w.clone().lerp(n.w, f).negate().add(D.fromArray(r.w)), dp = o.p.clone().lerp(n.p, f).negate().add(D.fromArray(r.p)), dg = r.prog - o.g - (n.g - o.g) * f; E.copy(o.q).slerp(n.q, f).invert().premultiply(Q);
    const mend = x => { x.v.add(dv); x.w.add(dw); x.q.premultiply(E); }; for (const x of L.splice(0, L.length, ...L.slice(k + 1))) if (x.t > sent) { mend(x); x.p.add(dp).addScaledVector(dv, x.t - sent); x.g += dg; }     // the copy's past is put right too, or the next report would find the same difference again
    c.v.add(dv); c.w.add(dw); c.turn.premultiply(E); c.off.add(dp).addScaledVector(dv, age); c.prog += dg;
  } else {                                                                                                     // nothing to compare with, at the start of a race: straight on from the report
    const a = Math.max(-.4, Math.min(.4, age)); c.v.fromArray(r.v); c.w.fromArray(r.w); c.off.fromArray(r.p).addScaledVector(c.v, a).sub(c.p); c.turn.copy(c.q).invert().premultiply(Q).premultiply(S.set(c.w.x * a / 2, c.w.y * a / 2, c.w.z * a / 2, 1).normalize()); c.prog = r.prog + c.fwd * a; c.past = null;
  }
  if (c.off.lengthSq() > 64) { c.p.add(c.off); c.q.premultiply(c.turn); c.off.set(0, 0, 0); c.turn.identity(); c.past = null; c.idx = c.T.nearest(c.p.x, c.p.z); }
}
const NONE = new Quaternion;
export function settle(c, h, clock) {
  if (!c.off) return; const k = Math.min(1, h * SOFT); c.p.addScaledVector(c.off, k); c.off.multiplyScalar(1 - k); S.copy(NONE).slerp(c.turn, k); c.q.premultiply(S); c.turn.multiply(S.invert());
  let L = c.past ||= []; if (L.at(-1)?.t > clock) L.length = 0; if (L.length && clock - L.at(-1).t < .015) return; if (L[0]?.t < clock - PAST) L.shift();
  L.push({ t: clock, p: c.p.clone().add(c.off), q: c.turn.clone().multiply(c.q), v: c.v.clone(), w: c.w.clone(), g: c.prog });
}

let script = null;
const load = () => script ||= globalThis.Peer ? Promise.resolve() : new Promise((ok, no) => { document.head.append(Object.assign(document.createElement('script'), { src: 'vendor/peerjs.min.js', onload: ok, onerror: () => { script = null; no(); } })); });
// Browsers slow a hidden tab's timers down to one a second, but not a worker's; without this the computer cars would freeze for everyone when the host looks at another tab
function ticker(fn) { try { const w = new Worker(URL.createObjectURL(new Blob(['setInterval(()=>postMessage(0),40)']))); w.onmessage = fn; return () => w.terminate(); } catch { const t = setInterval(fn, 40); return () => clearInterval(t); } }

export class Room {
  // on: change() somebody came, went or changed; closed(why); start(message); sector(message); cars(report, from); out(seat); stop(); tick()
  constructor(me, on, cars = 1, paints = 1) { Object.assign(this, { me, on, cars, paints, seat: 0, host: false, id: '', people: new Map, links: new Map, set: {}, busy: false, ready: false, gone: false, offset: 0, rtt: Infinity, asked: 0, pongs: 0 }); }
  async begin(id) {
    this.host = !id; this.id = id || ''; this.since = now(); this.stopTick = ticker(() => this.beat());
    try { await load(); } catch { return this.fail('The connection part of the game did not load. Check your internet and try again.'); } if (!this.gone) this.meet();
  }
  // The public server answers in half a second, in six, or not at all. So every three seconds another attempt joins in, and the first to get through is kept.
  meet() {
    const tries = this.tries = [], more = () => {
      if (this.peer || this.gone) return; if (now() - this.since > WAIT) return this.fail('The server that connects players does not answer. Check your internet or try again in a minute.');
      const id = newRoom(), peer = new globalThis.Peer(PREFIX + id, { config: HELP }); tries.push(peer); setTimeout(more, 3000);
      peer.on('open', () => {
        if (this.gone || this.peer) { if (this.peer !== peer) peer.destroy(); return; } this.peer = peer; this.since = now(); for (const p of tries) if (p !== peer) p.destroy();
        if (this.host) { this.id = id; this.ready = true; this.people.set(0, this.card(this.me, 0)); this.on.change(); } else this.link(peer.connect(PREFIX + this.id, { reliable: true, serialization: 'json' }), 0);
      });
      peer.on('connection', c => this.host ? this.link(c, null) : c.close());
      peer.on('disconnected', () => setTimeout(() => { if (this.peer === peer && !this.gone && !peer.destroyed) peer.reconnect(); }, 2000));          // only the introducing server went away; running connections stay
      peer.on('error', e => { if (e.type === 'browser-incompatible') this.fail('This browser cannot connect to other players.'); if (e.type === 'peer-unavailable' && this.peer === peer) this.fail('This room is closed. Ask for a new link.'); });
    }; more();
  }
  link(conn, seat) {
    const l = { conn, seat, heard: now(), fast: null }; conn.on('open', () => {
      l.fast = conn.peerConnection.createDataChannel('cars', { negotiated: true, id: 100, ordered: false, maxRetransmits: 0 }); l.fast.binaryType = 'arraybuffer';                // positions: a lost one is not worth waiting for
      l.fast.onmessage = e => { const r = unpack(e.data); if (!r) return; l.heard = now(); if (this.host) { r.cars = r.cars.filter(c => c.seat === l.seat); if (l.seat === null || !r.cars.length) return; } this.on.cars(r); };
      if (!this.host) this.send(l, { k: 'me', v: VERSION, ...this.me });
    });
    conn.on('data', m => { if (m && typeof m === 'object') { l.heard = now(); this.host ? this.hear(l, m) : this.obey(l, m); } }); conn.on('close', () => this.drop(l)); conn.on('error', () => this.drop(l));
    this.links.set(conn, l);
  }
  card(m, seat) { const one = (x, n) => Number.isInteger(x) && x >= 0 && x < n ? x : 0; return { name: tidy(m.name) || `Player ${seat + 1}`, paint: one(m.paint, this.paints), car: one(m.car, this.cars) }; }
  // What guests may ask of the host. The seat always comes from the connection, never from the message.
  hear(l, m) {
    if (m.k === 'ping') return this.send(l, { k: 'pong', a: m.a, b: now() });
    if (m.k === 'me') {
      if (m.v !== undefined && m.v !== VERSION) return this.refuse(l, 'You and the host have different versions of the game. Reload the page on both sides.');
      if (l.seat === null) { const s = [1, 2, 3, 4, 5].find(s => !this.people.has(s)); if (!s) return this.refuse(l, 'This room is full.'); l.seat = s; }
      this.people.set(l.seat, this.card(m, l.seat)); return this.share();
    }
    if (l.seat === null) return; if (m.k === 'sector' && Number.isFinite(m.t) && Number.isFinite(m.top)) { const e = { k: 'sector', seat: l.seat, t: m.t, top: m.top, race: m.race }; this.tell(e, l); this.on.sector(e); } if (m.k === 'out') this.out(l.seat);
  }
  // What guests take from the host
  obey(l, m) {
    if (m.k === 'pong') { this.pongs++; const t = now(), rtt = t - m.a; if (rtt < this.rtt) { this.rtt = rtt; this.offset = m.b - (m.a + t) / 2; } }
    else if (m.k === 'room') { this.seat = m.you; this.people = new Map(m.people.map(([s, c]) => [s, this.card(c, s)])); this.set = m.set; this.busy = !!m.busy; this.ready = true; this.on.change(); }
    else if (m.k === 'no') this.fail(String(m.why).slice(0, 120)); else if (m.k === 'start') this.on.start(m); else if (m.k === 'sector') this.on.sector(m); else if (m.k === 'out') this.on.out(m.seat); else if (m.k === 'stop') this.on.stop();
  }
  time(t = now()) { return t + this.offset; }                                                                  // the host's clock
  send(l, m) { if (l.conn.open) l.conn.send(m); }
  tell(m, but) { for (const l of this.links.values()) if (l !== but && (!this.host || l.seat !== null)) this.send(l, m); }
  ship(f) { for (const l of this.links.values()) if (l.fast?.readyState === 'open' && l.seat !== null && l.fast.bufferedAmount < 6000) { const b = f(l.seat); if (b) l.fast.send(b); } }
  share() { if (!this.host) return; for (const l of this.links.values()) if (l.seat !== null) this.send(l, { k: 'room', you: l.seat, people: [...this.people], set: this.set, busy: this.busy }); this.on.change(); }
  rename(me) { this.me = me; if (!this.ready) return; if (this.host) { this.people.set(0, this.card(me, 0)); this.share(); } else this.tell({ k: 'me', ...me }); }
  out(seat) { this.tell({ k: 'out', seat }); this.on.out(seat); }
  refuse(l, why) { this.send(l, { k: 'no', why }); setTimeout(() => l.conn.close(), 500); }
  drop(l) { if (this.gone || !this.links.delete(l.conn)) return; l.conn.close(); if (!this.host) return this.fail(this.ready ? 'The connection to the host was lost.' : 'Could not connect. One of the two networks blocks direct connections; another network, such as a phone hotspot, often works.'); if (l.seat !== null) { this.people.delete(l.seat); this.out(l.seat); this.share(); } }
  beat() {
    const t = now(); if (!this.host && !this.ready && this.links.size && t - this.since > WAIT) return this.fail('Could not connect. One of the two networks blocks direct connections; another network, such as a phone hotspot, often works.');
    if (!this.host && this.ready && t - this.asked > (this.pongs < 10 ? .2 : 1.5)) { this.asked = t; this.tell({ k: 'ping', a: t }); } for (const l of [...this.links.values()]) if (l.conn.open && t - l.heard > SILENT) this.drop(l); if (!this.gone) this.on.tick();
  }
  fail(why) { if (this.gone) return; this.close(); this.on.closed(why); }
  close() { this.gone = true; this.stopTick?.(); for (const l of this.links.values()) l.conn.close(); this.links.clear(); for (const p of this.tries || []) p.destroy(); }
}
