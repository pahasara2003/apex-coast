// node test/live.mjs [seconds] : free-running race on autopilot; prints the frame rate (browser cap off) and the resolution the governor settles on
import { createRequire } from 'node:module';
const { chromium } = createRequire(process.env.PW || process.env.HOME + '/lemo-opuscar/')('playwright-core');
const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--headless=new', '--mute-audio', '--use-angle=gl', '--enable-gpu', '--ignore-gpu-blocklist', '--disable-frame-rate-limit', '--disable-gpu-vsync'] }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
p.on('pageerror', e => console.log('PAGEERROR', e.message)); p.on('console', m => m.type() === 'error' && console.log(m.text().slice(0, 300)));
await p.goto(process.env.URL || 'http://127.0.0.1:4321/'); await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 });
await p.waitForFunction(() => document.getElementById('load').hidden); await p.evaluate(() => { game.start(); game.auto = true; window.n = 0; const f = () => { n++; requestAnimationFrame(f); }; f(); });
for (let i = 0; i < (+process.argv[2] || 24) / 4; i++) { const a = await p.evaluate(() => [n, performance.now()]); await p.waitForTimeout(4000); console.log(await p.evaluate(([a, t]) => `${((n - a) / (performance.now() - t) * 1000).toFixed(0)} fps, ${Math.round(1920 * game.scale)}x${Math.round(1080 * game.scale)}, ${game.cars[0].kmh | 0} km/h at ${game.cars[0].s | 0} m`, a)); }
await b.close();
