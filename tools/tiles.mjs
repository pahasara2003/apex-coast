// CHROME=<chromium> node tools/tiles.mjs <out folder> [name ...] : takes the menu's tile pictures in the running game (URL, default port 4321). Convert the results to assets/tile_*.webp
import { createRequire } from 'node:module'; import fs from 'node:fs'; const { chromium } = createRequire(process.env.PW || process.env.HOME + '/lemo-opuscar/')('playwright-core'), [, , out, ...only] = process.argv;
// cars: [metres along the road, metres off the middle], the first is the one with full detail; shot: the menu camera, relative to the first car
const cliff = { yaw: -.62, dist: 9, h: .42, up: .3, side: .5, fov: 32 }, PICTURES = {
  race: { time: 'golden', speed: 52, cars: [[1330, 2.6], [1326, -1.6], [1318, 3.4], [1314, -.6], [1306, 2.4], [1301, -2.2]], shot: { yaw: -.16, dist: 9, h: 1.0, up: .5, side: 1.7, fov: 40 } },
  room: { time: 'day', speed: 0, start: true, cars: [[24, -.4], [22.4, 3.6], [22.4, -4.4], [16, 1.7], [16, -2.5], [15, 5.6]], shot: { yaw: -.13, dist: 13, h: 1.05, up: 1.35, side: -.3, fov: 34 } },
  join: { time: 'night', speed: 58, cars: [[2060, 2.4], [2056.5, -1.7], [2030, 1.6], [2020, -1.8], [2008, 1], [1995, -1]], shot: { yaw: -.2, dist: 8, h: .5, up: .4, side: 1.9, fov: 40 } },
  garage: { time: 'golden', speed: 0, cars: [[1612, 1]], shot: { yaw: -.95, dist: 5.2, h: .2, up: .02, side: 1.5, fov: 27 } },
  day: { time: 'day', speed: 0, cars: [[1612, 1]], shot: cliff }, golden: { time: 'golden', speed: 0, cars: [[1612, 1]], shot: cliff }, night: { time: 'night', speed: 0, cars: [[1612, 1]], shot: cliff } };
const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--headless=new', '--mute-audio', '--use-angle=gl', '--enable-gpu', '--ignore-gpu-blocklist'] }), p = await b.newPage({ viewport: { width: 1200, height: 750 } }); p.on('pageerror', e => console.log(e.message));
await p.goto(process.env.URL || 'http://127.0.0.1:4321/'); await p.waitForFunction(() => document.getElementById('load').hidden, null, { timeout: 60000 }); await p.evaluate(() => { game.freeze(); game.auto = true; });
for (const [name, q] of Object.entries(PICTURES)) { if (only.length && !only.includes(name)) continue;
  const u = await p.evaluate(async q => { const g = game; await g.setTime(q.time); g.cars.forEach((c, i) => { const [s, d] = q.cars[i] || [6000 + i * 20, 0]; c.reset(q.start ? g.T.startS + s : s, d, q.speed); c.prog = c.s - g.T.startS; c.in.hand = !q.speed; c.in.gas = 0; if (!q.speed) for (let k = 0; k < 90; k++) c.step(); });
    g.film({ s: 0, d: 0, ...q.shot }, q.speed > 0); for (let k = 0; k < 16; k++) { if (q.speed) g.step(1 / 60); else g.models.forEach((m, i) => m.sync(g.cars[i], 0)); g.film({ s: 0, d: 0, ...q.shot }, q.speed > 0); g.draw(1 / 60); } return document.getElementById('c').toDataURL('image/png'); }, q);
  fs.writeFileSync(`${out}/${name}.png`, Buffer.from(u.split(',')[1], 'base64')); }
await b.close();
