// CHROME=<chromium> node test/sound.mjs [out.wav] : the engine player, rendered offline: no server, nothing audible. Pull through the gears, clicks, pitch, loudness, pops, change of voice. Needs ffmpeg
import { createRequire } from 'node:module'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import { execFileSync } from 'node:child_process'; import { buildTrack } from '../js/track.js'; import { Car, Driver, H } from '../js/physics.js';
const { chromium } = createRequire(process.env.PW || process.env.HOME + '/lemo-opuscar/')('playwright-core'), root = new URL('../', import.meta.url), SR = 44100;
const ok = (name, text = '') => console.log('ok  ', name, text && '-> ' + text);

// a sound file in the format of the real ones: whole engine cycles, each loop running on .2 s at both ends, then two pops
function made(idle, limit, high) {
  const out = [], loop = (rpm, amp) => { const cycles = Math.round(1.1 * rpm / 120), len = Math.round(cycles * 120 / rpm * SR), true_ = cycles * 120 * SR / len, pad = SR * .2, at = out.length + pad; for (let i = -pad; i < len + pad; i++) { let v = 0; for (let k = 1; k <= 12; k++) v += Math.sin(2 * Math.PI * k * cycles * i / len + k * k) * (k % 4 === 0 ? 1 : .25) / (high ? k ** .3 : k ** .8); out.push(v); } let e = 0; for (let i = at; i < at + len; i++) e += out[i] ** 2; const k = amp / Math.sqrt(e / len); for (let i = at - pad; i < out.length; i++) out[i] *= k; return [true_, at / SR, (at + len) / SR]; };
  const steps = (n, amp) => Array.from({ length: n }, (_, i) => loop(idle * (limit / idle) ** (i / (n - 1)), amp)), on = steps(7, .1), off = steps(4, .1), pops = [0, 1].map(() => { const at = out.length + 2000; for (let i = 0; i < 6000; i++) out.push(i < 2000 || i > 4000 ? 0 : 1.4 * (Math.random() - .5) * Math.exp((2000 - i) / 500)); return [at / SR, (at + 2000) / SR]; });
  return { sound: { idle, limit, on, off, pops }, mp3: execFileSync('ffmpeg', ['-v', 'error', '-f', 'f32le', '-ar', SR, '-ac', 1, '-i', '-', '-b:a', '128k', '-f', 'mp3', '-'], { input: Buffer.from(new Float32Array(out).buffer), maxBuffer: 1e8 }) };
}
const files = { a: made(900, 9000, false), b: made(700, 6700, true) };

// 14 s of the real car: standing start, up through the gears, lift, brake, on the gas again. A rival closes in, passes and leaves
const T = buildTrack(), car = new Car(T), hand = new Driver(car, 1), frames = []; car.reset(T.startS, 0, 0); for (let n = 0; n < 14 * 240; n++) { const t = n * H; hand.update(H, []); car.in.nitro = false; if (t < 9) { car.in.gas = 1; car.in.brake = 0; } else if (t < 11) { car.in.gas = 0; car.in.brake = t > 10 ? .5 : 0; } else { car.in.gas = 1; car.in.brake = 0; } car.step(); car.hits.length = 0; if (n % 4 === 0) frames.push({ rpm: car.rpm, gear: car.gear, shift: car.shift, fwd: car.fwd, gas: car.in.gas }); }
assert(Math.max(...frames.map(f => f.gear)) >= 4, 'the pull covers several gears');

const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--headless=new', '--mute-audio'] }), p = await b.newPage(), errs = []; p.on('pageerror', e => errs.push(e.message)); let asked = [];
await p.route('**/*', r => { const u = new URL(r.request().url()).pathname; if (u === '/') return r.fulfill({ contentType: 'text/html', body: '<!doctype html>' }); const m = u.match(/^\/assets\/cars\/(\w+)\.mp3$/); if (m) { asked.push(m[1]); return files[m[1]] ? r.fulfill({ contentType: 'audio/mpeg', body: files[m[1]].mp3 }) : r.fulfill({ status: 404, body: '' }); } if (/^\/(js|vendor)\/[\w.]+\.js$/.test(u)) return r.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(new URL('.' + u, root)) }); r.fulfill({ status: 404, body: '' }); });
await p.goto('http://sound.test/'); const kinds = { a: { id: 'a', sound: files.a.sound }, b: { id: 'b', sound: files.b.sound }, gone: { id: 'gone', sound: files.a.sound }, none: { id: 'none' } };
await p.evaluate(async ({ frames, kinds }) => {
  const { Sound } = await import('/js/audio.js'), { Vector3, Quaternion } = await import('/vendor/three.module.min.js');
  const body = () => ({ rpm: 1100, gear: 0, shift: 0, fwd: 0, boost: 0, onGround: true, rough: false, p: new Vector3(), v: new Vector3(), q: new Quaternion(), in: { gas: 0, hand: false }, wheels: [{ on: true, slip: 0 }] });
  window.render = async ({ me = 'a', other = 'b', secs = 14, mode = 'engine', late = 0, still = null, pops = false, rival = false, side = false, raw = false, park = 1e9 }) => {
    const ac = new OfflineAudioContext(1, secs * 44100, 44100), s = new Sound(), K = {}; for (const k in kinds) K[k] = { ...kinds[k], sound: kinds[k].sound && { ...kinds[k].sound, pops: pops ? kinds[k].sound.pops : [] } };
    if (!late) { await s.load(K[me]); await s.load(K[other]); } s.start([], ac); const c = body(), o = body(), kind = x => x === c ? K[me] : K[other];
    const rest = [s.wind, s.tyre, s.road, s.nos]; if (mode === 'engine') rest.forEach(n => n.disconnect()); if (raw) { s.out.disconnect(); s.out.connect(ac.destination); }              // raw: without the compressor, which would hide a dip
    for (let i = 0; i < secs * 60; i++) ac.suspend(i / 60).then(async () => {
      if (late && i === late) { await s.load(K[me]); await s.load(K[other]); }
      const F = still || frames[Math.min(i, frames.length - 1)]; Object.assign(c, { rpm: F.rpm, gear: F.gear, shift: F.shift, fwd: F.fwd, boost: F.boost || 0, parked: i / 60 >= park }); c.in.gas = F.gas; c.v.set(0, 0, F.fwd); c.wheels[0].slip = F.slip || 0;
      Object.assign(o, { rpm: 6000, gear: 3, fwd: F.fwd + 20 }); o.in.gas = 1; o.v.set(0, 0, F.fwd + (rival ? 20 : 0)); o.p.set(3, 0, rival ? -140 + i / 3 : 1e4); if (side) { o.fwd = F.fwd; o.v.set(0, 0, F.fwd); o.p.set(3, 0, side); }
      s.update(c, o, kind); if (mode === 'rest') s.me.o.disconnect(), s.other.o.disconnect(); if (side) s.me.o.disconnect(); ac.resume();
    });
    const x = (await ac.startRendering()).getChannelData(0); let str = ''; const u = new Uint8Array(x.buffer); for (let i = 0; i < u.length; i += 32768) str += String.fromCharCode(...u.subarray(i, i + 32768)); return { pcm: btoa(str), key: s.me.key, heard: s.other.key };
  };
}, { frames, kinds });
const render = async o => { const r = await p.evaluate(o => render(o), o); const raw = Buffer.from(r.pcm, 'base64'); return { ...r, x: new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)) }; };

// a click is a jump: its bend stands far out of the loudest bends in the 20 ms on either side of it
const clicks = x => { const n = x.length, W = 441, d = new Float32Array(n), top = []; for (let i = 2; i < n - 1; i++) d[i] = Math.abs(x[i + 1] - 3 * x[i] + 3 * x[i - 1] - x[i - 2]); for (let i = 0; i < n; i += W) { let m = 0; for (let j = i; j < Math.min(n, i + W); j++) m = Math.max(m, d[j]); top.push(m); } const out = []; for (let i = 3; i < top.length - 3; i++) { const near = [top[i - 3], top[i - 2], top[i + 2], top[i + 3]].sort((a, b) => b - a)[0]; if (top[i] > .004 && top[i] > near * 2.5) out.push([(i * W / SR).toFixed(2), (top[i] / near).toFixed(1)]); } return out; };
const rms = (x, a = 0, b = x.length / SR) => { let s = 0; const i = a * SR | 0, j = b * SR | 0; for (let k = i; k < j; k++) s += x[k] * x[k]; return Math.sqrt(s / (j - i)); }, dB = v => (20 * Math.log10(v)).toFixed(1);
const strength = (x, hz, a, len = .5) => { let c = 0, s = 0; const n = len * SR | 0, o = a * SR | 0; for (let i = 0; i < n; i++) { const w = .5 - .5 * Math.cos(2 * Math.PI * i / n), q = 2 * Math.PI * hz * i / SR; c += w * x[o + i] * Math.cos(q); s += w * x[o + i] * Math.sin(q); } return Math.hypot(c, s) / n; };
const peak = (x, near, a) => { let best = 0, at = 0; for (let k = .85; k < 1.15; k += .0025) { const v = strength(x, near * k, a); if (v > best) { best = v; at = near * k; } } return at; };

const pull = await render({ rival: true }); if (process.argv[2]) { const w = Buffer.from(pull.x.buffer); execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'f32le', '-ar', SR, '-ac', 1, '-i', '-', process.argv[2]], { input: w }); }
assert.equal(pull.key, 'a'); assert.equal(pull.heard, 'b'); assert.deepEqual(clicks(pull.x), []); const hurt = pull.x.slice(); for (let i = 6 * SR + 200; i < hurt.length; i++) hurt[i] += .03; assert.equal(clicks(hurt).length, 1, 'the search finds a jump that is really there');
ok('no clicks', `14 s, ${new Set(frames.map(f => f.gear)).size} gears, lift and back on, a rival passing; loudest bend holds, a planted jump is found`);
const ups = frames.flatMap((f, i) => i && f.gear > frames[i - 1].gear && f.gas ? [i / 60] : []); for (const t of ups.slice(1, 4)) assert(rms(pull.x, t + .02, t + .06) < rms(pull.x, t - .1, t - .02) * .75, `cut at the gear change at ${t.toFixed(2)} s`); ok('short cut at gear changes', ups.map(t => t.toFixed(1) + ' s').join(', '));

const steady = rpm => ({ rpm, gear: 3, shift: 0, fwd: 50, gas: 1 }), tell = []; for (const id of ['a', 'b']) for (const rpm of [2600, 5200, 8300]) { const { idle, limit } = kinds[id].sound, r = idle + (rpm - 1100) / 7500 * (limit - idle), hz = r / 120 * 4, { x } = await render({ me: id, secs: 2, still: steady(rpm) }), got = peak(x, hz, 1); assert(Math.abs(got / hz - 1) < .012, `${id} at ${rpm}: ${got} instead of ${hz} Hz`); tell.push(`${id} ${rpm}: ${got.toFixed(0)} Hz`); } ok('pitch follows the revs of each car', tell.join(', '));
// these loops meet at chance phases, the worst case for the fade; the real ones hold within 1.5 dB
const level = (await Promise.all(Array.from({ length: 11 }, (_, i) => render({ secs: 1.5, raw: true, still: steady(3000 + i * 500) })))).map(q => +dB(rms(q.x, .7, 1.4))); assert(level.every((v, i) => !i || Math.abs(v - level[i - 1]) < 3), 'loudness holds between loops: ' + level); ok('loudness from 3000 to 8000 rpm', level.join(' ') + ' dB');

const fast = { ...steady(6500), fwd: 75, slip: .2, boost: 1 }; for (const [id, name] of [['a', 'file'], ['none', 'stand-in']]) { const [q, r, w, all] = await Promise.all([{ still: fast }, { still: fast, mode: 'rest' }, { still: { ...fast, boost: 0 }, mode: 'rest' }, { still: fast, mode: 'all' }].map(o => render({ me: id, secs: 2, ...o }))), e = rms(q.x, 1, 2), rest = rms(r.x, 1, 2), calm = rms(w.x, 1, 2), top = all.x.slice(SR).reduce((m, v) => Math.max(m, Math.abs(v)), 0); console.log(`     ${name}: engine ${dB(e)} dB, wind and tyres at 270 km/h ${dB(calm)} dB, with nitro ${dB(rest)} dB, all together peak ${top.toFixed(2)}`); if (id === 'a') { assert(e > calm * 1.4 && e > rest, 'the engine is heard over the rest'); assert(top < 1, 'nothing clips'); } }
const far = (await Promise.all([6, 30, 90].map(d => render({ secs: 2, still: steady(6000), side: d })))).map(q => rms(q.x, 1, 2)); assert(far[0] > far[1] * 2 && far[1] > far[2] * 2); ok('a rival gets quieter with distance', far.map(dB).join(', ') + ' dB at 6, 30, 90 m');

const [with_, bare, late] = await Promise.all([render({ pops: true }), render({}), render({ late: 200 })]), more = with_.x.map((v, i) => v - bare.x[i]), lift = rms(more, 9, 9.9), on = rms(bare.x, 9, 9.9); assert(rms(more, 1, 9) < 1e-4, 'no pops on the gas'); assert(lift > on * .1 && lift < on * 2, `pops after lifting off: ${lift} against ${on}`); ok('pops when lifting off, none before', `${dB(lift)} dB over an engine at ${dB(on)} dB`);
const halt = await render({ secs: 4, park: 1, still: { rpm: 1400, gear: 0, shift: 0, fwd: 0, gas: 0 } }); assert(rms(halt.x, .4, 1) > .001 && rms(halt.x, 3, 4) < 1e-4, `engine off once parked: ${rms(halt.x, 3, 4)}`); ok('engine switches off once the car is parked', `${dB(rms(halt.x, .4, 1))} dB before, silent after`);
assert.equal(late.key, 'a'); assert.deepEqual(clicks(late.x), []); const gone = await render({ me: 'gone', secs: 3 }), none = await render({ me: 'none', secs: 3 }); assert.equal(gone.key, 'v8'); assert(asked.includes('gone')); assert.equal(none.key, 'v8'); assert(rms(gone.x, 1) > .01); ok('stand-in until the file is there, and when it is missing');
assert(!asked.includes('none')); assert.deepEqual(errs, []); await b.close();
