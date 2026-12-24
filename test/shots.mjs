// node test/shots.mjs <outdir> [metres:view:seconds ...] : drops the pack at that point of the lap, drives on autopilot (muted), takes a photo. "menu" shoots the start screen.
import { createRequire } from 'node:module';
const { chromium } = createRequire(process.env.PW || process.env.HOME + '/lemo-opuscar/')('playwright-core');
const [out, ...want] = process.argv.slice(2), b = await chromium.launch({ executablePath: process.env.CHROME, headless: true, args: ['--headless=new', '--mute-audio', '--use-angle=gl', '--enable-gpu', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: +(process.env.W || 1280), height: +(process.env.H || 720) } }), t0 = Date.now(); let bad = 0;
p.on('console', m => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|swiftshader/i.test(m.text())) { bad++; if (bad < 8) console.log(m.type(), m.text().slice(0, 900)); } }); p.on('pageerror', e => { bad++; console.log('PAGEERROR', e.message, e.stack?.split('\n')[1]); });
await p.goto(process.env.URL || 'http://127.0.0.1:4321/#debug'); await p.waitForFunction(() => !document.getElementById('go').disabled || /Could not/.test(document.getElementById('go').textContent), null, { timeout: 90000 }).catch(() => console.log('load timeout'));
console.log('loaded in', Date.now() - t0, 'ms', await p.evaluate(() => { const g = saltline.renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e && g.getParameter(e.UNMASKED_RENDERER_WEBGL); }));
if (want.includes('menu')) { await p.waitForTimeout(900); await p.screenshot({ path: `${out}/menu.jpg`, quality: 88, type: 'jpeg' }); }
const list = want.filter(w => w !== 'menu').map(w => w.split(':'));
if (list.length) { await p.evaluate(() => { saltline.auto = true; saltline.freeze(); saltline.start(); });
  for (const [t, v = 0, sec = 2] of list) { const r = await p.evaluate(([s, v, sec]) => { const g = saltline; g.view = +v; if (+s >= 0) g.jump(+s); const n = Math.round(sec * 60); for (let i = 0; i < n; i++) { g.step(1 / 60); if (n - i < 4) g.draw(1 / 60); } const c = g.cars[0], i = g.renderer.info.render; return { s: c.s | 0, kmh: c.kmh | 0, d: +c.d.toFixed(1), state: g.state, tris: i.triangles, calls: i.calls }; }, [t, v, sec]); await p.screenshot({ path: `${out}/t${t}_${v}.jpg`, quality: 88, type: 'jpeg' }); console.log(t, JSON.stringify(r)); } }
console.log('console problems', bad); await b.close();
