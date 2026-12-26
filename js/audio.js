// Engines are loops from assets/cars/<id>.mp3, laid out by `sound` in cars.json; a synthesised V8 stands in until a file is there. Wind, tyres, nitro and impacts are synthesised.
const IDLE = 1100, REDLINE = 8600, clamp = (x, a, b) => Math.max(a, Math.min(b, x));                            // the game's own rev range, as in physics.js
const REAL = 12;                                                                                               // files (-20 LUFS) against the stand-in
const LEAN = /Firefox/.test(navigator.userAgent);                                                                  // Firefox pays dearly for every volume and pitch command, so there only loops that are heard get them
export class Sound {
  constructor() { this.muted = false; this.bank = {}; }
  load(k) {                                                                                                      // needs no key press, so the player's car can load while the menu is up
    if (!k?.sound) return; if (this.bank[k.id]) return this.bank[k.id].wait; const e = this.bank[k.id] = { sound: k.sound };
    return e.wait = fetch(`assets/cars/${k.id}.mp3`).then(r => { if (!r.ok) throw new Error(`${k.id}.mp3 did not load`); return r.arrayBuffer(); }).then(b => new OfflineAudioContext(1, 1, 44100).decodeAudioData(b)).then(b => { e.buf = b; }, () => { e.lost = true; });
  }
  start(kinds = [], ac) {                                                                                        // cars.json entries, the player's first; one file after another, so nothing piles up during the race
    for (const id in this.bank) if (this.bank[id].lost) delete this.bank[id]; (async () => { for (const k of kinds) await this.load(k); })();
    if (this.ac) return this.ac.resume(); ac = this.ac = ac || new AudioContext({ latencyHint: .06 }); const g = (v, to) => { const n = ac.createGain(); n.gain.value = v; n.connect(to); return n; }, f = (type, hz, q, to) => { const n = ac.createBiquadFilter(); n.type = type; n.frequency.value = hz; n.Q.value = q; n.connect(to); return n; };
    const comp = ac.createDynamicsCompressor(); comp.threshold.value = -16; comp.ratio.value = 5;                    // the lid rounds off peaks of up to twice full scale, which would crackle
    const lid = ac.createWaveShaper(); lid.curve = Float32Array.from({ length: 1025 }, (_, i) => Math.tanh((i / 512 - 1) * 1.5)); lid.connect(ac.destination); comp.connect(g(.5, lid)); this.out = g(this.muted ? 0 : .7, comp);
    const buf = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate), d = buf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; this.buf = buf; const noise = to => { const n = ac.createBufferSource(); n.buffer = buf; n.loop = true; n.connect(to); n.start(); return n; };
    const H = 40, re = new Float32Array(H), im = new Float32Array(H); for (let k = 1; k < H; k++) im[k] = (k % 8 === 0 ? 1 : k % 4 === 0 ? .62 : k % 2 === 0 ? .2 : .1) / k ** .62 * (k % 3 ? 1 : -1); const wave = ac.createPeriodicWave(re, im);   // half-order harmonics give the uneven V8 beat
    const chain = () => { const o = g(0, this.out), pan = ac.createStereoPanner(), air = f('lowpass', 20000, .5, pan), cut = g(1, air); pan.connect(o); return { o, pan, air, cut, live: [] }; };
    this.v8 = () => { const e = chain(), lp = f('lowpass', 900, .8, e.cut), body = f('peaking', 190, 1.1, lp); body.gain.value = 9; const growl = f('peaking', 620, 1.6, body); growl.gain.value = 7; const sh = ac.createWaveShaper(), c = new Float32Array(257); for (let i = 0; i < 257; i++) { const x = i / 128 - 1; c[i] = Math.tanh(x * 2.4 + .18) - .17; } sh.curve = c; sh.connect(growl); const a = ac.createOscillator(), b = ac.createOscillator(); a.setPeriodicWave(wave); b.setPeriodicWave(wave); b.detune.value = 9; a.connect(g(.5, sh)); b.connect(g(.34, sh)); a.start(); b.start(); const ng = g(0, lp); e.live.push(a, b, noise(f('bandpass', 1500, .6, ng))); return Object.assign(e, { key: 'v8', a, b, lp, ng }); };
    this.real = (key, { buf, sound }) => {                                                                       // every loop runs all the time and only its gain moves, so nothing has to start in the middle of a pull
      const e = chain(), loops = list => list.map(([rpm, from, to]) => { const n = ac.createBufferSource(), v = g(0, e.cut); Object.assign(n, { buffer: buf, loop: true, loopStart: from, loopEnd: to }); n.connect(v); n.start(0, from); e.live.push(n); return { rpm, rate: n.playbackRate, gain: v.gain }; }); return Object.assign(e, { key, buf, sound, on: loops(sound.on), off: loops(sound.off) });
    };
    this.wind = g(0, this.out); this.windF = f('bandpass', 500, .5, this.wind); noise(this.windF); this.tyre = g(0, this.out); const t1 = f('bandpass', 980, 5, this.tyre), t2 = f('bandpass', 1650, 7, this.tyre); noise(t1); noise(t2); this.tyreF = [t1, t2]; this.road = g(0, this.out); noise(f('lowpass', 160, .7, this.road)); this.nos = g(0, this.out); noise(f('highpass', 1700, .6, g(.5, this.nos))); noise(f('lowpass', 110, 2, g(2.4, this.nos)));
  }
  voice(slot, k) {                                                                                               // the engine of this car; a change of car, or its file coming in, fades from the old one to the new
    const b = this.bank[k?.id], key = b?.buf ? k.id : 'v8', old = this[slot], t = this.ac.currentTime; if (old?.key === key) return old;
    if (old) { old.o.gain.setTargetAtTime(0, t, .05); for (const n of old.live) n.stop(t + .6); } return this[slot] = b?.buf ? this.real(key, b) : this.v8();
  }
  pops(e, vol) { const { ac } = this; for (let n = 3 + Math.random() * 4 | 0, t = ac.currentTime + .05; n--; t += .04 + Math.random() * .13) { const [from, to] = e.sound.pops[Math.random() * e.sound.pops.length | 0], len = to - from, s = ac.createBufferSource(), g = ac.createGain(), v = vol * (.4 + Math.random() * .6); s.buffer = e.buf; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .002); g.gain.setValueAtTime(v, t + len * .6); g.gain.linearRampToValueAtTime(0, t + len); s.connect(g).connect(e.air); s.start(t, from, len); } }
  engine(e, car, vol, bend = 1, dull = 0) {
    const t = this.ac.currentTime, off = car.parked, fresh = !e.rpm, set = (p, v, k) => { if (p.goal === v || LEAN && p.goal !== undefined && v !== 0 && Math.abs(p.goal - v) < Math.abs(v) * .002) return; p.goal = v; if (fresh && k < .02) p.value = v; else p.setTargetAtTime(v, t, k); };
    const x = clamp((car.rpm - IDLE) / (REDLINE - IDLE), 0, 1), free = car.in.hand && Math.abs(car.fwd) < 1, foot = free ? (car.rpm < e.rpm - 3 ? 0 : .8) : car.in.gas, l = car.shift ? foot * .3 : foot;      // on the grid only the revs tell what the foot does
    if (!fresh && e.gear !== car.gear && !free) { e.cut.gain.setTargetAtTime(car.gear > e.gear ? .18 : .5, t, .007); e.cut.gain.setTargetAtTime(1, t + .07, .014); }
    if (foot > .6) e.hot = true; else if (foot < .2 && e.hot) { e.hot = false; if (x > .6 && e.sound?.pops?.length && !(t < e.quiet)) { e.quiet = t + 1; this.pops(e, 1); } }
    if (e.on) {
      const { idle, limit } = e.sound, r = idle + x * (limit - idle), mix = (list, vol) => list.forEach((q, i) => {      // neighbours turn in step and share only their low tones, so the fade lies between equal gain and equal power; the two throttles fade at equal power
        const a = list[i - 1], b = list[i + 1], p = r < q.rpm ? a ? (r - a.rpm) / (q.rpm - a.rpm) : 1 : b ? (b.rpm - r) / (b.rpm - q.rpm) : 1; const v = p > 0 ? p ** .77 * vol : 0, near = !LEAN || p > -.6; set(q.gain, LEAN && v < .004 ? 0 : v, .025); if (near) set(q.rate, r * bend / q.rpm, .018);
      }); mix(e.on, Math.sin(l * Math.PI / 2)); mix(e.off, Math.cos(l * Math.PI / 2)); set(e.o.gain, off ? 0 : vol * REAL * (.5 + .5 * l) * (.6 + .4 * x), off ? .3 : .04);           // a car that has finished and stands switches its engine off
    } else { const f0 = car.rpm / 120 * bend; set(e.a.frequency, f0, .018); set(e.b.frequency, f0 * 1.003, .018); set(e.lp.frequency, 380 + car.rpm * (.12 + .42 * l), .05); set(e.o.gain, off ? 0 : vol * (.34 + .66 * l) * (.55 + car.rpm / 14000), off ? .3 : .04); set(e.ng.gain, .05 + .35 * l * car.rpm / 8600, .04); }
    set(e.air.frequency, 20000 / (1 + dull), .08); e.rpm = car.rpm; e.gear = car.gear;
  }
  update(c, near, kind) {                                                                                        // kind: the cars.json entry of a car
    if (!this.ac) return; const t = this.ac.currentTime, set = (p, v, k = .04) => { if (LEAN && p.goal !== undefined && Math.abs(p.goal - v) <= Math.abs(v) * .01) return; p.goal = v; p.setTargetAtTime(v, t, k); }, v = Math.abs(c.fwd);
    this.engine(this.voice('me', kind(c)), c, .42); if (near !== this.rival && !(t < this.hold)) { this.rival = near; this.hold = t + .5; }       // two rivals side by side must not take turns every frame
    const o = this.rival; if (o) {
      const e = this.voice('other', kind(o)), to = o.p.clone().sub(c.p), dist = Math.max(1, to.length()), closing = c.v.clone().sub(o.v).dot(to) / dist; to.applyQuaternion(c.q.clone().invert());
      this.engine(e, o, 2.4 / (12 + dist * dist * .12), clamp(343 / (343 - closing), .75, 1.35), dist / 14); set(e.pan.pan, clamp(-to.x / 8, -.9, .9));
    }
    const slip = Math.max(...c.wheels.map(w => w.on ? w.slip : 0)); set(this.tyre.gain, c.rough ? 0 : Math.min(.5, slip * .42), .06); this.tyreF[0].frequency.setTargetAtTime(860 + slip * 190 + Math.sin(t * 23) * 30, t, .05); set(this.wind.gain, Math.min(.34, v * v / 26000)); set(this.windF.frequency, 300 + v * 11); set(this.road.gain, c.onGround ? Math.min(.6, v * (c.rough ? .02 : .005)) : 0); set(this.nos.gain, c.boost * .24, .06);
  }
  burst(freq, vol, len) { if (!this.ac) return; const { ac } = this, t = ac.currentTime, n = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain(); n.buffer = this.buf; f.type = 'lowpass'; f.frequency.setValueAtTime(freq, t); f.frequency.exponentialRampToValueAtTime(60, t + len); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(.001, t + len); n.connect(f).connect(g).connect(this.out); n.start(t, Math.random()); n.stop(t + len); }
  beep(hz, len) { if (!this.ac) return; const { ac } = this, t = ac.currentTime, o = ac.createOscillator(), g = ac.createGain(); o.frequency.value = hz; g.gain.setValueAtTime(.16, t); g.gain.exponentialRampToValueAtTime(.001, t + len); o.connect(g).connect(this.out); o.start(); o.stop(t + len); }
  mute(m) { this.muted = m; if (this.out) this.out.gain.value = m ? 0 : .7; }
}
