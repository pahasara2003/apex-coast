// node test/perf.mjs : GPU-finished frame times at 1080p around the lap, plus the cost of each feature
import { createRequire } from 'node:module';
const { chromium } = createRequire(process.env.PW || process.env.HOME + '/lemo-opuscar/')('playwright-core');
const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--headless=new', '--mute-audio', '--use-angle=gl', '--enable-gpu', '--ignore-gpu-blocklist'] }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } }); const t0 = Date.now();
p.on('pageerror', e => console.log('PAGEERROR', e.message)); await p.goto(process.env.URL || 'http://127.0.0.1:4321/'); await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 }); console.log('load', Date.now() - t0, 'ms');
console.log(await p.evaluate(async () => {
  const g = saltline, r = g.renderer, gl = r.getContext(), px = new Uint8Array(4), out = []; g.auto = true; g.freeze(); g.start(); r.info.autoReset = false;
  const time = (n = 24) => { const a = []; for (let i = 0; i < n; i++) { const t = performance.now(); g.step(1 / 60); const c = performance.now(); r.info.reset(); g.draw(1 / 60); const d = performance.now(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); a.push([performance.now() - t, c - t, d - c]); } a.sort((x, y) => x[0] - y[0]); const m = a[n >> 1]; return `${m[0].toFixed(1)} ms (cpu: step ${m[1].toFixed(1)}, draw ${m[2].toFixed(1)}), ${(r.info.render.triangles / 1000) | 0}k tris, ${r.info.render.calls} calls`; };
  for (const s of [150, 900, 2260, 2700, 3300, 4300]) { g.jump(s); time(6); out.push(s + ' m: ' + time()); }
  g.jump(3300); time(6); const sc = g.scene; const off = (name, f, u) => { f(); time(4); out.push('without ' + name + ': ' + time(14)); u(); };
  const sz = (w, h) => () => { r.setSize(w, h, false); g.post.size(w, h); }; off('full res -> 1440x810', sz(1440, 810), sz(1920, 1080)); off('scene (post only)', () => sc.children.forEach(c => { c.was = c.visible; c.visible = false; }), () => sc.children.forEach(c => c.visible = c.was));
  off('shadows', () => r.shadowMap.autoUpdate = false, () => r.shadowMap.autoUpdate = true);
  const by = k => { const l = []; sc.traverse(o => { if (o.isMesh && k(o)) l.push(o); }); return [() => l.forEach(o => o.visible = false), () => l.forEach(o => o.visible = true)]; };
  off('plants', ...by(o => o.geometry.isInstancedBufferGeometry)); off('rocks/instanced', ...by(o => o.isInstancedMesh));
  return out.join('\n'); })); await b.close();
