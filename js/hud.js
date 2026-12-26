// Everything flat on top of the 3D picture: race graphics, menu course profile and results. The numbers come from timing.js.
import { fmt } from './timing.js';
import { touch } from './touch.js';
const $ = i => document.getElementById(i), el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), sign = (t, d = 3) => (t < 0 ? '−' : '+') + Math.abs(t).toFixed(d);
export const PLACES = [['Sea cliffs', 0], ['Mountain pass', 3238], ['Farmland', 5138], ['Highway', 6728], ['Harbor', 8258]];                            // metres from the start line
// One flat emblem per seat, drawn on a 16 x 16 grid
export const MARKS = ['M8 .5 15.5 8 8 15.5.5 8ZM8 5 5 8l3 3 3-3Z', 'M7 1v14H1C5 11 7 6 7 1Zm2 4c0 4 2 7 6 10H9Z', 'M8 1a7 7 0 1 0 0 14A7 7 0 0 0 8 1Zm0 4a3 3 0 1 1 0 6 3 3 0 0 1 0-6Z', 'M1.5 9.5a6.5 6.5 0 0 1 13 0ZM1.5 11.5h13V14h-13Z', 'M15 1C6 1.5 1.5 7 1 15l3.5-3.5C11 11.5 15 8 15 1Z', 'M1 2h4l4.5 6L5 14H1l4.5-6ZM7.5 2h3L15 8l-4.5 6h-3L12 8Z'];
const mark = ({ seat, tone }) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); s.setAttribute('viewBox', '0 0 16 16'); s.setAttribute('class', 'mark'); s.setAttribute('aria-hidden', 'true'); s.style.setProperty('--tone', tone); p.setAttribute('d', MARKS[seat]); p.setAttribute('fill-rule', 'evenodd'); s.append(p); return s; };
const placeAt = d => PLACES.findLast(p => d >= p[1]) || PLACES[0], ROW = 2.15, MORE = .7;

export function buildHud(T, timing, cars, info) {                                                              // info: { name, tone, seat, grid, badge, make } for each car; call who() after changing it
  const me = cars[0], who = new Map(cars.map((c, i) => [c, info[i]])), last = {}, km = d => (d / 1000).toFixed(1);
  const set = (id, v) => { if (last[id] !== v) { last[id] = v; $(id).textContent = v; } }, css = (id, k, v) => { if (last[id + k] !== v) { last[id + k] = v; $(id).style.setProperty(k, v); } }, cls = (id, v) => { if (last[id + '.'] !== v) { last[id + '.'] = v; $(id).className = v; } };

  // Height of the road, start line to start line, used by the race panel, the menu and the results
  const H = Array.from({ length: 221 }, (_, i) => T.py[Math.floor(((T.startS + i / 220 * T.len) % T.len) / T.ds) % T.n]), top = Math.max(...H), low = Math.min(...H);
  const ridge = (x0, w, y0, h, n = 1) => Array.from({ length: n }, (_, l) => H.map((y, i) => `${(x0 + (l + i / 220) * w / n).toFixed(1)} ${(y0 + h - (y - low) / (top - low) * h).toFixed(1)}`)).flat().join('L');

  // ---- timing tower: places change at once, gaps twice a second and to a tenth, as on television ----
  const rows = info.map((d, i) => { const r = el('div', i ? 'car' : 'car me'), g = el('span', 'gap'), p = el('span', 'pos'), t = el('i', 'note'), n = el('span', 'who'), b = el('img', 'make'); r.append(p, mark(d), n, b, t, g); $('rows').append(r); return { r, g, p, t, n, b, at: -1, top: -1, until: 0, ahead: null, held: 0 }; });
  let toLeader = false;
  function tower(order, clock, racing, gaps) {
    const pos = order.indexOf(me) + 1;
    order.forEach((c, i) => {
      const w = rows[cars.indexOf(c)], moved = w.at !== i, y = i * ROW + (i >= pos ? MORE : 0); if (w.top !== y) { w.top = y; w.r.style.transform = `translateY(${y}em)`; }
      if (moved) { if (w.at >= 0 && racing && clock > 1) { w.t.className = i < w.at ? 'note up' : 'note down'; w.until = clock + 2.5; } w.at = i; w.p.textContent = i + 1; w.r.classList.toggle('first', !i); }
      if (!gaps && !moved) return; if (w.until && clock > w.until) w.until = 0; if (!w.until) { const k = timing.fast.car === c && timing.laps > 1 ? 'note quick' : 'note'; if (w.t.className !== k) w.t.className = k; }
      const g = !i ? (toLeader ? 'Leader' : 'Interval') : clock < 6 && !c.time ? '' : sign(timing.gap(order[toLeader ? 0 : i - 1], c, clock), 1); if (w.text !== g) { w.text = g; w.g.textContent = g; }
    });
    const lap = Math.min(me.lap + 1, timing.laps); if (last.lap !== lap * 10 + timing.laps) { last.lap = lap * 10 + timing.laps; $('lapno').replaceChildren('Lap ', el('b', '', lap), `/${timing.laps}`); }
    // Each rival is watched by itself, so the message names the car that really was passed. A change counts once it has lasted six updates.
    let up, by; order.forEach((c, i) => {
      if (c === me) return; const w = rows[cars.indexOf(c)], ahead = i < pos - 1; w.ahead ??= ahead; if (w.ahead === ahead) { w.held = 0; return; } if (++w.held < 6) return; w.ahead = ahead; w.held = 0; if (ahead) by = c; else up ||= c;                     // of several at once the one nearest to the player
    });
    if ((up || by) && racing && clock > 3) { const i = who.get(me).name, own = i === 'You', o = who.get(up || by).name; say(up ? `${i} ${own ? 'overtake' : 'overtakes'} ${o}, P${pos}` : `${o} overtakes ${own ? 'you' : i}, P${pos}`, up ? 'good' : 'bad'); }
  }

  // ---- lap card ----
  const cells = [0, 1, 2].map(n => { const c = el('div', 'sector'), v = el('b', '', '–'); c.append(el('span', '', `Sector ${n + 1}`), v); $('sectors').append(c); return { c, v }; }); let keep = 0;
  function lapCard(clock) {
    const n = me.sec.length % 3, t = me.time ? me.done.at(-1) : clock - me.lapStart, hold = !n && me.sec.length && clock < me.lapStart + 5, base = me.sec.length - (hold || me.time ? 3 : n);       // a finished lap stays up for five seconds
    set('laptime', fmt(hold ? me.done.at(-1) : t, hold || me.time ? 3 : 1)); const d = hold || me.time ? keep : timing.delta(me, clock); if (!hold && !me.time) keep = me.sec.length % 3 === 2 ? d : keep;
    set('delta', d === null || d === undefined ? '' : sign(d, 2)); cls('delta', d < 0 ? 'good' : 'bad');
    cells.forEach((c, i) => { const v = me.sec[base + i], s = v !== undefined ? v.toFixed(3) : i === n && !hold ? (clock - me.mark).toFixed(1) : '–', g = v !== undefined ? 'sector ' + timing.grade(me, i, v) : i === n ? 'sector now' : 'sector'; if (c.s !== s) { c.s = s; c.v.textContent = s; } if (c.g !== g) { c.g = g; c.c.className = g; } });
    set('bestlap', timing.record ? fmt(timing.record.lap) : 'Not set');
  }

  // ---- course map and profile ----
  let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; const pts = []; for (let i = 0; i < T.n; i += 12) { pts.push([T.px[i], T.pz[i]]); x0 = Math.min(x0, T.px[i]); x1 = Math.max(x1, T.px[i]); z0 = Math.min(z0, T.pz[i]); z1 = Math.max(z1, T.pz[i]); }
  const S = 200 / (x1 - x0), MW = 212, MH = (z1 - z0) * S + 12, X = x => (x - x0) * S + 6, Z = z => (z - z0) * S + 6, line = 'M' + pts.map(p => `${X(p[0]).toFixed(1)} ${Z(p[1]).toFixed(1)}`).join('L') + 'Z', iS = Math.floor(T.startS / T.ds);
  const course = `<path class="edge" d="${line}"/><path class="way" d="${line}"/><path class="flag" d="M${X(T.px[iS] - T.rx[iS] * 34)} ${Z(T.pz[iS] - T.rz[iS] * 34)}L${X(T.px[iS] + T.rx[iS] * 34)} ${Z(T.pz[iS] + T.rz[iS] * 34)}"/>`;
  $('map').innerHTML = `<svg viewBox="0 0 ${MW} ${MH.toFixed(0)}">${course}</svg>`; $('mapbig').innerHTML = `<svg viewBox="0 0 ${MW} ${MH.toFixed(0)}"><path class="lap" d="${line}"/><path class="flag" d="M${X(T.px[iS] - T.rx[iS] * 34)} ${Z(T.pz[iS] - T.rz[iS] * 34)}L${X(T.px[iS] + T.rx[iS] * 34)} ${Z(T.pz[iS] + T.rz[iS] * 34)}"/></svg>`;
  $('trace').innerHTML = `<svg viewBox="0 0 ${MW} ${MH.toFixed(0)}"><path class="thin" d="${line}"/><path class="lap" pathLength="100" stroke-dasharray="0 100" d="${line}"/></svg>`;                         // the loading screen draws the lap as files arrive
  $('map').style.aspectRatio = MW / MH; const dots = info.map((d, i) => { const o = el('i', i ? 'dot' : 'dot me'); o.style.setProperty('--tone', d.tone); return o; }); $('map').append(...[...dots].reverse());
  const slice = (w, h) => `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path class="ground" d="M0 ${h}L${ridge(0, w, 4, h - 6)}L${w} ${h}Z"/><path class="crest" d="M${ridge(0, w, 4, h - 6)}"/></svg>`; $('slope').innerHTML = slice(212, 24) + '<i id="here"></i>';
  let w = 0, h = 0; const size = () => { w = $('map').clientWidth; h = $('map').clientHeight; }; addEventListener('resize', size);                    // measured once: asking every frame forces a page layout
  function map() {
    cars.forEach((c, i) => dots[i].style.transform = `translate(${(X(c.p.x) / MW * w).toFixed(1)}px,${(Z(c.p.z) / MH * h).toFixed(1)}px)`);
    const d = ((me.prog % T.len) + T.len) % T.len; css('here', 'left', (d / T.len * 100).toFixed(1) + '%'); set('place', me.prog < 0 ? 'Start line' : placeAt(d)[0]); set('togo', `${km(Math.max(0, T.len * timing.laps - me.prog))} km to go`);
  }

  // ---- speed & telemetry: the glass shader draws the gauges at 60 fps from gauge(), figures update here ----
  let v0 = 0, gx = 0, gy = 0, then = 0, rpm = 0, gas = 0, brake = 0, mOn = false, mWarn = 0;
  const wl = [0, 0, 0, 0], ws = [0, 0, 0, 0];
  function rear(clock, state) {
    let best = null, dist = 1e9;
    if (state === 'race') for (let i = 1; i < cars.length; i++) { const c = cars[i], g = ((me.s - c.s) + T.len * 1.5) % T.len - T.len / 2; if (g > .5 && g < (mOn ? 86 : 80) && g < dist) { dist = g; best = c; } }
    mOn = !!best; $('mirror').hidden = !mOn; $('hud').classList.toggle('rear', mOn);
    if (!best) { mWarn = 0; return; }
    const d = who.get(best), dt = best.prog < me.prog ? timing.gap(me, best, clock) : dist / Math.max(5, best.fwd), close = best.fwd - me.fwd;
    const warn = (dist < 48 && close > 1.5) || (dist < 18 && close > -1.5) || (dt < .45 && close > -1.5);
    mWarn = warn ? 1 : 0; $('mirror').classList.toggle('warn', warn);
    set('mwho', d.name); set('mgap', `+${dt.toFixed(1)} s`);
    if (last.mseat !== d.seat + d.tone) { last.mseat = d.seat + d.tone; $('mmark').setAttribute('d', MARKS[d.seat]); $('mmark').parentNode.style.setProperty('--tone', d.tone); }
  }
  function speed(order, clock) {
    set('kmh', Math.round(Math.max(0, me.kmh))); set('gear', me.fwd < -.5 ? 'R' : me.gear + 1);
    $('gear').classList.toggle('red', me.rpm > 8150 && me.fwd > 2);
    set('nosn', `NOS ${Math.round(me.nitro)}`); css('padnitro', '--n', Math.round(me.nitro));
    const trq = 760 * Math.max(0, 1 - ((me.rpm - 6000) / 6400) ** 2), kw = me.shift ? 0 : Math.round(me.in.gas * trq * me.rpm * Math.PI / 30000 * me.power + me.boost * 6.8 * Math.max(0, me.fwd));
    set('pwrn', `${kw} kW`);
    const deg = Math.round(Math.abs(me.beta) * 57.2958); set('driftn', `${deg}°`); $('driftn').classList.toggle('hot', me.drift > 0 || deg >= 8);
    let draft = 0; for (let i = 1; i < cars.length; i++) { const c = cars[i], ahead = c.prog - me.prog; if (ahead > 6 && ahead < 26 && Math.abs(c.d - me.d) < 1.4 && me.fwd > 35 && (!draft || ahead < draft)) draft = ahead; }
    set('draftn', draft ? `Draft ${Math.round(draft)}m` : 'Draft'); $('draftn').classList.toggle('on', !!draft);
    const pos = order.indexOf(me);
    set('gapa', pos > 0 ? `▲ −${timing.gap(order[pos - 1], me, clock).toFixed(1)} s` : '▲ Leader'); $('gapa').classList.toggle('hot', pos === 0);
    set('gapb', pos >= 0 && pos < order.length - 1 ? `▼ +${timing.gap(me, order[pos + 1], clock).toFixed(1)} s` : '▼ —'); $('gapb').classList.toggle('hot', !!mWarn);
    const W = me.wheels, kn = (W[0].load + W[1].load + W[2].load + W[3].load) / 1000, on = W.filter(w => w.on);
    const avgSlip = on.length ? on.reduce((a, w) => a + w.slip + (w.rough ? .35 : 0), 0) / on.length : 1, grip = on.length ? Math.round(clamp(1 - avgSlip * .42, .25, 1) * 100) : 0;
    set('loadn', `${kn.toFixed(1)} kN`); set('gripn', `Grip ${grip}%`); $('gripn').classList.toggle('hot', grip < 85);
    set('gnum', Math.hypot(gx, gy).toFixed(1) + ' g');
  }
  function gauge(u, dt, clock) {
    const k = 1 - Math.exp(-dt * 22), kw = 1 - Math.exp(-dt * 18), I = me.in; rpm += (clamp(me.rpm / 8600, 0, 1) - rpm) * k; gas += (I.gas - gas) * k; brake += ((I.hand ? 1 : I.brake) - brake) * k; u.dial.value.set(rpm, gas, brake, clamp(me.nitro / 100, 0, 1)); u.on.value = me.boost; u.mwarn.value += (mWarn - u.mwarn.value) * (1 - Math.exp(-dt * 12));
    for (let i = 0; i < 4; i++) { const w = me.wheels[i]; wl[i] += (clamp(w.load / 6800, 0, 1) - wl[i]) * kw; ws[i] += (clamp(w.slip + (w.on && w.rough ? .45 : 0), 0, 1.5) - ws[i]) * kw; }
    u.wl.value.set(wl[0], wl[1], wl[2], wl[3]); u.ws.value.set(ws[0], ws[1], ws[2], ws[3]);
    const t = clock - then; if (t > .012) { if (t < .5) { const q = 1 - Math.exp(-t * 7); gy += (clamp((me.fwd - v0) / t / 9.81, -2, 2) - gy) * q; gx += (clamp(me.fwd * me.w.y / 9.81, -2, 2) - gx) * q; } v0 = me.fwd; then = clock; } else if (t < 0) then = clock; u.g.value.set(-gx, gy);                                                                // the dot moves the way the driver is pushed
  }

  // On a touch screen a message has only the gap between the running order and the lap time, so two long names take several lines there
  const GAP = 'left:calc(50% - 1.2em);top:1.4em;padding:.6em .9em;font-size:clamp(1em,1.8vw,1.25em);width:max-content;max-width:max(13em,100% - 36em);white-space:normal;text-wrap:balance;overflow-wrap:anywhere';
  let quiet = 0; const say = (t, kind = '') => { $('say').style.cssText = touch.on ? GAP : ''; $('say').replaceChildren(el('i', kind), t); $('say').hidden = false; clearTimeout(quiet); quiet = setTimeout(() => $('say').hidden = true, 2300); };
  const lights = n => { if (last.lights === n) return; last.lights = n; $('lights').hidden = n < 0; [...$('lights').children].forEach((l, i) => l.className = i < n ? 'lit' : ''); };

  let dark = 0; function flash(title, notes, end = false) {                                                         // a lap or the race completed
    const box = el('div', end ? 'end' : ''); box.append(el('b', '', title), el('i'), el('p')); notes.filter(Boolean).forEach((t, i, all) => box.lastChild.append(el('span', i && i === all.length - 1 && !end ? 'next' : '', t)));
    $('say').hidden = true; $('flash').replaceChildren(box); $('flash').hidden = false; clearTimeout(dark); dark = setTimeout(() => $('flash').hidden = true, 3300);
  }

  // ---- results ----
  let sig = '', beat = 0; function results(order, clock) {
    const s = order.map(c => who.get(c).name + c.time.toFixed(3)).join(); if (s === sig) return; sig = s; const win = order[0], n = cars.length;
    $('table').replaceChildren(...order.map((c, i) => {
      const r = el('tr', c === me ? 'me' : ''), d = who.get(c), gain = d.grid - i - 1, name = el('td', 'name', d.name); const p = el('td', 'pos'); p.append(el('b', '', i + 1)); name.prepend(mark(d));
      const best = el('td', timing.fast.car === c ? 'num best' : 'num', c.best ? fmt(c.best) : '–'), move = el('td', gain > 0 ? 'num good' : gain < 0 ? 'num bad' : 'num', gain ? sign(gain, 0) : '–'); r.append(p, name, el('td', 'num', !c.time ? 'On track' : i ? sign(c.time - win.time) : fmt(c.time)), best, el('td', 'num opt', Math.round(c.top * 3.6)), move); return r;
    }));
    $('splits').replaceChildren(...[0, 1, 2].map(k => { const t = Math.min(...me.sec.filter((_, i) => i % 3 === k)), c = el('div', 'sector ' + timing.grade(me, k, t)); c.append(el('span', '', `${['Sea cliffs', 'Mountain pass', 'Farmland, highway'][k]}`), el('b', '', t.toFixed(3))); return c; }));
    // Places by distance, drawn over the road's own profile
    const W = Math.max(320, $('chart').clientWidth), Hh = Math.max(110, $('chart').clientHeight), L = 24 + 9 * Math.max(...info.map(d => d.name.length)), R = W - L, x = d => L + (R - L) * clamp(d / (T.len * timing.laps), 0, 1), B = Hh - 24, y = p => 10 + (p - 1) / (n - 1) * (B - 20), hist = timing.history(cars), marks = timing.laps > 1 ? Array.from({ length: timing.laps }, (_, i) => [`Lap ${i + 1}`, i * T.len]) : PLACES;
    $('chart').innerHTML = `<svg width="${W}" height="${Hh}" role="img" aria-label="Places by distance"><path class="ground" d="M${L} ${B}L${ridge(L, R - L, B * .25, B * .75, timing.laps)}L${R} ${B}Z"/>` + marks.map(([t, d]) => `<path class="tick" d="M${x(d)} 0V${Hh}"/><text x="${x(d) + 6}" y="${Hh - 4}">${t}</text>`).join('') + [...cars.keys()].reverse().map(i => { const q = hist[i], a = q[0], b = q.at(-1); return a ? `<g style="--tone:${info[i].tone}"${i ? '' : ' class="me"'}><path d="M${q.map(p => `${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`).join('L')}"/><text x="${L - 8}" y="${y(a[1]) + 4}" text-anchor="end">${info[i].name}</text>${cars[i].time ? `<text x="${R + 8}" y="${y(b[1]) + 4}">${info[i].name}</text>` : ''}</g>` : ''; }).join('') + '</svg>';
  }

  // ---- menu ----
  const menu = () => { set('m-len', `${(T.len / 1000).toFixed(2)} km`); set('m-climb', `${Math.round(H.reduce((a, y, i) => a + Math.max(0, y - (H[i - 1] ?? y)), 0))} m`); set('m-best', timing.record ? fmt(timing.record.lap) : 'Not set'); };

  return {
    say, flash, lights, results, menu, gauge, who() { info.forEach((d, i) => { rows[i].n.textContent = d.name; if (d.badge) Object.assign(rows[i].b, { src: d.badge, alt: d.make }); rows[i].r.children[1].replaceWith(mark(d)); dots[i].style.setProperty('--tone', d.tone); }); }, toggle() { toLeader = !toLeader; beat = 0; }, reset() { sig = ''; beat = 0; keep = null; mOn = false; mWarn = 0; $('say').hidden = $('flash').hidden = $('mirror').hidden = true; $('hud').classList.remove('rear'); for (const w of rows) { w.at = -1; w.until = 0; w.ahead = null; w.held = 0; w.t.className = 'note'; } },
    update(order, clock, state) {                                                                              // called 15 times a second; only the car panel needs every call
      if (!w) size(); tower(order, clock, state === 'race', beat % 7 === 0); if (beat % 2) lapCard(clock); else map(); rear(clock, state); speed(order, clock); beat++;
    }
  };
}
