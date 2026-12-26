// node test/governor.mjs : the resolution controller against pretend machines (frame ms = fixed + pixels, shown on a 60 Hz screen)
import assert from 'node:assert/strict'; import { Governor } from '../js/governor.js';
const run = (cpu, gpu, secs = 180, start) => { const g = new Governor(start); let t = 0, n = 0, late = 0; while (t < secs) { const need = Math.max(cpu, 5 + gpu * g.scale ** 2), dt = Math.ceil(need / 16.67 - .001) * 16.67 / 1000; t += dt; if (g.tick(dt)) { n++; if (t > secs - 60) late++; } } return { scale: +g.scale.toFixed(2), changes: n, late }; };
let r = run(6, 8); assert.equal(r.scale, 1); console.log('ok   fast machine climbs to full resolution', r);
r = run(6, 18); assert(r.scale > .6 && r.scale < .9 && r.late <= 2); console.log('ok   middling machine settles', r);
r = run(6, 8, 60, .6); assert.equal(r.scale, 1); console.log('ok   recovers after a slow patch', r);
{ const g = new Governor(); g.use(1, .9); for (let i = 0; i < 6000; i++) g.tick((8 + 16 * g.scale ** 2) / 1000); assert(g.scale >= .9, 'High stays sharp: ' + g.scale); g.use(.75, .6); assert.equal(g.scale, .75); for (let i = 0; i < 6000; i++) g.tick((5 + 40 * g.scale ** 2) / 1000); assert(g.scale < .7, 'Smooth goes lower: ' + g.scale); console.log('ok   quality settings hold their limits'); }
r = run(30, 8); assert(r.scale > .7, 'must not blur the picture for nothing ' + JSON.stringify(r)); console.log('ok   processor-bound machine keeps its sharpness', r);
