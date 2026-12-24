// node test/tilt.mjs : tilting like a steering wheel, for every way a phone can be held
import assert from 'node:assert/strict'; globalThis.document = { getElementById() { }, documentElement: {} }; globalThis.matchMedia = () => ({ matches: false }); const { lean, wheel } = await import('../js/touch.js'), near = (a, b) => assert(Math.abs(a - b) < .01, `${a} is not ${b}`);
near(lean(0, 20, 0), 20); near(lean(20, -50, 90), 20); near(lean(-20, 50, 270), 20); near(lean(0, -20, 180), 20); near(lean(160, 85, 90), 20);        // the last: past upright, where the browser's angles jump
assert.equal(wheel(2), 0); assert.equal(wheel(40), 1); near(wheel(-12.5), -.5); console.log('ok   leaning right steers right however the phone is held, small wobbles do nothing');
