// Car models: the full one for the car driven here, a light one for everybody else. assets/cars/cars.json lists them with their measurements; materials are made here, geometry comes from Blender.
import * as THREE from '../vendor/three.module.min.js';
import { GLTFLoader } from '../vendor/jsm/loaders/GLTFLoader.js';
import { tune } from './light.js';
import { R, CG, AXLES, shapeOf } from './physics.js';
import { mergeGeometries } from '../vendor/jsm/utils/BufferGeometryUtils.js';
const need = (s, a, b) => { if (!s.includes(a)) throw new Error('shader piece missing: ' + a); return s.replace(a, b); };
// _ao holds how much sky each vertex sees, baked in Blender: it dims mirrored and scattered sky, not the sun
const AO = { edit: s => { s.vertexShader = need(need(s.vertexShader, '#include <common>', 'attribute float _ao; varying float vAo;\n#include <common>'), '#include <project_vertex>', 'vAo=_ao;\n#include <project_vertex>');
  s.fragmentShader = need(need(s.fragmentShader, '#include <common>', 'varying float vAo;\n#include <common>'), '#include <aomap_fragment>', `reflectedLight.indirectDiffuse*=vAo; reflectedLight.indirectSpecular*=computeSpecularOcclusion(saturate(dot(geometryNormal,geometryViewDir)),vAo,material.roughness);
    #ifdef USE_CLEARCOAT
    clearcoatSpecularIndirect*=vAo;
    #endif`); } };
const FAR = { edit: s => { s.fragmentShader = need(s.fragmentShader, '#include <emissivemap_fragment>', 'totalEmissiveRadiance*=smoothstep(22.,7.,distance(vW,cameraPosition));'); } };              // farther rear lights are drawn by Bars in fx.js
const OWN = { Paint: 'paint', Glass: 'glass', Brakelight: 'brake', Headlight: 'lamp' };                                    // parts of a light car with a material of their own; the rest shares one

export async function loadCars(wish) {                                                                         // wish: id of the car the player drives
  const file = async f => { const r = await fetch('assets/cars/' + f); if (!r.ok) throw new Error(`${f} did not load`); return r; }, open = f => new GLTFLoader().loadAsync('assets/cars/' + f).then(g => { g.scene.updateMatrixWorld(true); g.scene.traverse(m => m.geometry?.computeBoundingSphere()); return g.scene; });
  const [list, logos] = await Promise.all(['cars.json', 'logos.json'].map(async f => (await file(f)).json())), first = Math.max(0, list.findIndex(k => k.id === wish)), std = (o, x = AO) => tune(new THREE.MeshStandardMaterial(o), x), phy = (o, x = AO) => tune(new THREE.MeshPhysicalMaterial(o), x);
  const full = [], load = async i => full[i] ||= open(list[i].id + '.glb').then(g => full[i] = g, e => { full[i] = null; throw e; });                                    // a promise while it loads, then the model itself
  const [light] = await Promise.all([Promise.all(list.map(k => open(k.id + '_lo.glb'))), load(first), document.fonts.load('700 62px "Apex Condensed"')]);
  const twill = Object.assign(document.createElement('canvas'), { width: 32, height: 32 }), c = twill.getContext('2d');
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { c.fillStyle = (x + y) % 4 < 2 ? '#4a4d50' : '#191a1c'; c.fillRect(x * 4, y * 4, 4, 4); }
  const tw = new THREE.CanvasTexture(twill); tw.wrapS = tw.wrapT = THREE.RepeatWrapping; tw.repeat.set(4, 4); tw.colorSpace = THREE.SRGBColorSpace; tw.anisotropy = 4;
  const M = {
    Trim: phy({ color: 0x0b0c0d, metalness: .3, roughness: .32, clearcoat: 1, clearcoatRoughness: .05 }), Black: std({ color: 0x0c0d0e, roughness: .62 }), Accent: std({ color: 0x6d1a10, roughness: .55 }),
    Metal: std({ color: 0xb8babd, metalness: 1, roughness: .22 }), Headlight: std({ color: 0x111111, emissive: 0x8fbcff, emissiveIntensity: 8 }), Signal: std({ color: 0x1a0c02, emissive: 0xff7a10, emissiveIntensity: .25 }), Plate: std({ color: 0xd9d9d3, roughness: .5 }),
    Rim: phy({ color: 0x101113, metalness: .7, roughness: .34, clearcoat: .6 }), RimEdge: std({ color: 0xc9cccf, metalness: 1, roughness: .16 }), Disc: std({ color: 0x77797b, metalness: 1, roughness: .38 }), Tyre: std({ color: 0x0e0e0f, roughness: .78 }), Tread: std({ color: 0x0b0b0c, roughness: .92 }),
    Caliper: std({ color: 0xd8401c, roughness: .35, metalness: .2 }), Carbon: phy({ map: tw, metalness: .2, roughness: .4, clearcoat: 1, clearcoatRoughness: .04 }),
    Glass: phy({ color: 0x030506, metalness: 0, roughness: .03, transparent: true, opacity: .74, envMapIntensity: 1.5, specularIntensity: 1 }, {}), Lens: phy({ color: 0x000000, metalness: 0, roughness: .02, transparent: true, opacity: .1, envMapIntensity: 1.2 }, {}), GlassLo: phy({ color: 0x06080a, roughness: .04, envMapIntensity: 1.3 }, {}) };
  const shadowG = new THREE.PlaneGeometry(3.3, 6).rotateX(-Math.PI / 2), sc = Object.assign(document.createElement('canvas'), { width: 64, height: 128 }), s = sc.getContext('2d'), im = s.createImageData(64, 128);
  for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) { const a = Math.max(0, Math.abs(x - 31.5) / 32 - .46) / .5, b = Math.max(0, Math.abs(y - 63.5) / 64 - .6) / .38; im.data[(y * 64 + x) * 4 + 3] = 225 * Math.max(0, 1 - Math.hypot(a, b)) ** 1.6; } s.putImageData(im, 0, 0);
  const shadowM = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });

  // Light thrown on the road by rival headlights and by every tail light
  const glow = f => { const c = Object.assign(document.createElement('canvas'), { width: 64, height: 128 }), g = c.getContext('2d'), im = g.createImageData(64, 128); for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) im.data.set([255, 255, 255, 255 * f((x - 31.5) / 32, 1 - y / 127)], (y * 64 + x) * 4); g.putImageData(im, 0, 0); return new THREE.CanvasTexture(c); };
  const poolG = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2).rotateY(Math.PI), lampMat = (map, color) => new THREE.MeshBasicMaterial({ map, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const poolM = lampMat(glow((x, y) => { const w = .16 + .8 * y; return Math.max(0, 1 - (x / w) ** 2) ** 2 * Math.min(1, y * 8) * (1 - y) ** 1.6; }), new THREE.Color(.052, .071, .105)), tailM = lampMat(glow((x, y) => Math.max(0, 1 - Math.hypot(x, y * 2 - 1)) ** 2), new THREE.Color(.05, .003, .0015));

  // Light cars: every small part goes into one mesh with vertex colours, so a car costs a handful of draw calls instead of 35. Lamp covers are left out.
  const v = new THREE.Vector3(), fold = (node, own) => {
    const sets = {}; node.traverse(m => {
      if (!m.isMesh) return; const k = m.material.name.slice(2), A = m.geometry.attributes, n = A.position.count, g = new THREE.BufferGeometry(), f = [3, 3, 3, 1].map(s => new THREE.BufferAttribute(new Float32Array(n * s), s)), c = k === 'Plate' ? [.75, .75, .72] : k === 'Carbon' ? [.03, .031, .033] : (M[k] || M.Black).color.toArray(); if (k === 'Lens') return;
      for (let i = 0; i < n; i++) { v.fromBufferAttribute(A.position, i).applyMatrix4(m.matrixWorld).toArray(f[0].array, i * 3); v.fromBufferAttribute(A.normal, i).transformDirection(m.matrixWorld).toArray(f[1].array, i * 3); f[2].array.set(c, i * 3); f[3].array[i] = A._ao ? A._ao.getX(i) : 1; }
      ['position', 'normal', 'color', '_ao'].forEach((name, i) => g.setAttribute(name, f[i])); g.setIndex(new THREE.BufferAttribute(new Uint32Array(m.geometry.index.array), 1)); (sets[own && OWN[k] || 'rest'] ||= []).push(g); });
    for (const k in sets) sets[k] = mergeGeometries(sets[k]); return sets; };
  // Number plates with the driver's name and the maker's badge: four small faces a car, all from one picture a seat. The big emblem stands behind the car in the menu.
  const LINE = Object.fromEntries(Object.entries(logos).map(([k, d]) => [k, new Path2D(d)])), SHIELD = new Path2D('M3 1.5H21V13C21 18 17 21.500 12 23.500C7 21.500 3 18 3 13Z'), OVAL = new Path2D('M0 12A12 7.600 0 0 1 24 12A12 7.600 0 0 1 0 12Z'), APEX = [new Path2D('M2 59 31 5H40.4C36 14 34.6 21.5 39.6 28 43.6 33.2 42.4 37.4 36 41 25.6 46.6 20 50.600 18.600 59Z'), new Path2D('M43.2 5H49L63 59H36.4C37 53.400 41.600 50.400 47.600 46.600 55 41.800 55.400 35.400 50.400 29.800 44.400 23.200 40.800 16 43.200 5Z')];
  function logo(c, id, x, y, size, plain, ink) {                                                                      // on a square, in the maker's colours or plain white; ink: for the pale ones on a white ground
    c.save(); c.translate(x, y); c.scale(size / 24, size / 24); const fill = (color, path, k = 1, dx = 0, dy = 0) => { c.save(); c.translate(12 + dx, 12 + dy); c.scale(k, k); c.translate(-12, -12); c.fillStyle = color; c.fill(path); c.restore(); }, l = LINE[id];
    if (!l) { c.scale(24 / 64, 24 / 64); c.fillStyle = ink || '#fff'; c.fill(APEX[0]); c.fillStyle = plain ? '#fff' : '#ff5a1f'; c.fill(APEX[1]); } else if (plain) fill('#fff', l);
    else if (id === 'porsche') { c.save(); c.beginPath(); c.moveTo(3, 1.9); c.quadraticCurveTo(12, -1.400, 21, 1.9); c.lineTo(20.600, 12); c.quadraticCurveTo(20, 20, 12, 23.800); c.quadraticCurveTo(4, 20, 3.400, 12); c.closePath(); c.fillStyle = '#e3bf63'; c.fill(); c.restore(); fill('#5a1410', l); }
    else if (id === 'ferrari') { fill('#14161a', SHIELD, 1.02); fill('#ffd400', SHIELD, .95); fill('#0b0c0e', l, .72, 0, .3); }
    else if (id === 'lamborghini') { fill('#d9b04a', SHIELD, 1.02); fill('#0b0c0e', SHIELD, .92); fill('#e2bd5a', l, .62, 0, -.6); }
    else if (id === 'bugatti') { fill('#e8e8ea', OVAL); fill('#b5121b', OVAL, .92); fill('#fff', l, .42); }
    else if (id === 'bmw') { c.beginPath(); c.arc(12, 12, 12, 0, 7); c.fillStyle = '#0c0e11'; c.fill(); fill('#fff', l); for (const a of [Math.PI, 0]) { c.beginPath(); c.moveTo(12, 12); c.arc(12, 12, 6.200, a, a + Math.PI / 2); c.closePath(); c.fillStyle = '#1c7fd6'; c.fill(); } }
    else fill(ink || '#e6e8ea', l); c.restore();
  }
  const badges = {}, badge = (i, onWhite) => badges[i + !!onWhite * 100] ||= (() => { const cv = Object.assign(document.createElement('canvas'), { width: 96, height: list[i].id === 'audi' ? 42 : 96 }); logo(cv.getContext('2d'), list[i].id, 3, cv.height / 2 - 45, 90, false, onWhite && '#15181b'); return cv.toDataURL(); })();      // for the page
  const PLATE = [512, 112], picture2 = (w, h) => { const cv = Object.assign(document.createElement('canvas'), { width: w, height: h }), t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return [cv.getContext('2d'), t]; };
  const markG = list.map(k => mergeGeometries(k.marks.map(([x, y, z, uy, uz, w, h], n) => { const back = n & 1 ? -1 : 1, g = new THREE.PlaneGeometry(w, h), X = new THREE.Vector3(back, 0, 0), U = new THREE.Vector3(0, uy, uz); g.applyMatrix4(new THREE.Matrix4().makeBasis(X, U, X.clone().cross(U)).setPosition(x, y, z)); const uv = g.attributes.uv, H = 384; for (let i = 0; i < 4; i++) n < 2 ? uv.setY(i, 1 - (1 - uv.getY(i)) * PLATE[1] / H) : uv.setXY(i, (128 + uv.getX(i) * 256) / 512, uv.getY(i) * 256 / H); return g; })));
  function emblem() {                                                                                            // stands upright behind the car, turned to the camera
    const [c, t] = picture2(1024, 1024), m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: t, transparent: true, opacity: .8, alphaTest: .3, fog: false })); let was = -1; m.visible = false;
    m.userData.show = i => { if (i === was) return; was = i; c.clearRect(0, 0, 1024, 1024); logo(c, list[i].id, 12, 12, 1000, true); t.needsUpdate = true; m.scale.setScalar(list[i].id === 'audi' ? 4.9 : 3.3); }; return m;
  }
  const partM = std({ vertexColors: true, metalness: .35, roughness: .42 }), ghost = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
  const lo = light.map(g => ({ body: fold(g.getObjectByName('body_lo'), true), wheel: fold(g.getObjectByName('wheel_lo')).rest })), shapes = list.map((k, i) => shapeOf(k, Object.values(lo[i].body).map(g => g.attributes.position.array)));
  const flameG = list.map(k => mergeGeometries((k.exhaust.length ? k.exhaust : [[0, .4, -k.length / 2]]).map(([x, y, z], _, all) => { const r = all.length > 2 ? .055 : .075, g = new THREE.ConeGeometry(r, 1, 14, 6, true).translate(0, .5, 0).rotateX(-Math.PI / 2), n = g.attributes.position.count; g.setAttribute('o', new THREE.BufferAttribute(new Float32Array(Array(n).fill([x, y - CG, z + AXLES]).flat()), 3)); return g; })));

  // Side view of a car as a flat white shape with see-through windows, for the choice in the garage
  function picture(i) {
    const k = list[i], S = 52, W = 264, H = 80, cv = Object.assign(document.createElement('canvas'), { width: W, height: H }), c = cv.getContext('2d'), mid = shapes[i].mid - AXLES, X = z => W / 2 + (z - mid) * S, Y = y => H - 3 - y * S; c.fillStyle = '#fff';
    const lay = g => { const p = g.attributes.position.array, I = g.index.array; c.beginPath(); for (let t = 0; t < I.length; t += 3) { const [a, b, d] = [I[t] * 3, I[t + 1] * 3, I[t + 2] * 3], x0 = X(p[a + 2]), y0 = Y(p[a + 1]), x1 = X(p[b + 2]), y1 = Y(p[b + 1]), x2 = X(p[d + 2]), y2 = Y(p[d + 1]), turn = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0); if (Math.abs(turn) < .02) continue; c.moveTo(x0, y0); turn > 0 ? (c.lineTo(x1, y1), c.lineTo(x2, y2)) : (c.lineTo(x2, y2), c.lineTo(x1, y1)); } c.fill(); };        // all turned the same way, so front and back do not cancel out
    for (const n of ['paint', 'rest', 'lamp', 'brake']) if (lo[i].body[n]) lay(lo[i].body[n]); c.globalCompositeOperation = 'destination-out'; if (lo[i].body.glass) lay(lo[i].body.glass);
    for (const [e, z] of [[k.front, k.wheelbase / 2], [k.rear, -k.wheelbase / 2]]) [[1.13, 'destination-out'], [1, 'source-over'], [.7, 'destination-out'], [.6, 'source-over']].forEach(([r, how]) => { c.globalCompositeOperation = how; c.beginPath(); c.arc(X(z), Y(e.r), e.r * r * S, 0, 7); c.fill(); });
    return cv.toDataURL();
  }
  // One of everything, far too small to see: drawn once behind the loading screen, so no car is compiled or sent to the graphics card during play
  function rack() { const g = new THREE.Group(), tiny = lo[0].wheel.clone(); tiny.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(tiny.attributes.position.count * 2), 2)); for (const m of Object.values(M)) g.add(new THREE.Mesh(tiny, m)); for (const { body, wheel } of lo) for (const q of [...Object.values(body), wheel]) g.add(new THREE.Mesh(q, partM)); for (const f of flameG) g.add(new THREE.Mesh(f, ghost)); g.traverse(m => { m.frustumCulled = false; }); g.scale.setScalar(1e-5); return g; }

  function make({ color, lod = false }) {                                                                        // a seat: its paint and lights stay, wear() changes the car
    const paint = phy({ color, metalness: .55, roughness: .36, clearcoat: 1, clearcoatRoughness: .025, envMapIntensity: 1.15 }), brake = std({ color: 0x250203, emissive: 0xff1408, emissiveIntensity: 1.6 }, lod ? FAR : AO), LO = { paint, brake, glass: M.GlassLo, lamp: M.Headlight, rest: partM };
    const flame = new THREE.Mesh(flameG[0], new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { a: { value: 0 }, t: { value: 0 } },
      vertexShader: 'attribute vec3 o; varying float v; uniform float a,t; void main(){ v=-position.z; vec3 p=position; p.xy*=1.+.25*sin(v*18.-t*70.); p.z*=a*(.75+.3*sin(t*91.+o.x*9.)); gl_Position=projectionMatrix*modelViewMatrix*vec4(p+o,1.); }', fragmentShader: 'varying float v; uniform float a; void main(){ vec3 c=mix(vec3(.35,.9,3.6),vec3(4.5,1.3,.25),smoothstep(.05,.7,v)); gl_FragColor=vec4(c*pow(1.-v,1.7)*a,1.); }' })); flame.visible = false; flame.frustumCulled = false;
    const [pic, picT] = picture2(512, 384), marks = std({ map: picT, roughness: .45, alphaTest: .4, emissive: 0xffffff, emissiveMap: picT, emissiveIntensity: 0 }, {}); let said, drawn = '';
    const sign = () => { const id = list[worn?.i ?? 0].id, key = id + said; if (key === drawn) return; drawn = key; const [w, h] = PLATE; pic.clearRect(0, 0, 512, 384); pic.fillStyle = '#15181b'; pic.fillRect(0, 0, w, h); pic.fillStyle = '#eeeee9'; pic.fillRect(5, 5, w - 10, h - 10); pic.fillStyle = '#12161d'; pic.fillRect(5, 5, 62, h - 10); logo(pic, 'apex', 11, 31, 50); pic.fillStyle = '#15181b'; pic.font = '700 92px "Apex Condensed", sans-serif'; pic.textAlign = 'center'; pic.fillText((said || 'APX 07').toUpperCase(), 286, 89, 412); logo(pic, id, 134, 134, 244); picT.needsUpdate = true; };
    const root = new THREE.Group(), blob = new THREE.Mesh(shadowG, shadowM.clone()); blob.renderOrder = 1; const up = new THREE.Vector3(), q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), g = {};
    const pool = new THREE.Mesh(poolG, poolM), tail = new THREE.Mesh(poolG, tailM); for (const m of [pool, tail]) { m.renderOrder = 2; m.visible = false; } root.add(pool, tail, flame);
    const dress = n => { const o = new THREE.Group(); o.add(n.clone(true)); o.traverse(m => { if (!m.isMesh) return; const k = m.material.name.slice(2); m.material = k === 'Paint' ? paint : k === 'Brakelight' ? brake : M[k] || M.Black; m.receiveShadow = true; m.renderOrder = m.material.transparent ? 2 : -1; }); return o; };
    const light = (set, shade) => Object.entries(set).map(([k, q]) => Object.assign(new THREE.Mesh(q, shade || LO[k]), { castShadow: k !== 'glass', renderOrder: -1 }));                               // drawn first, so no work goes into the road hidden behind the car
    let shell = null, wheels = [], want = -1, worn = null, mid = 0;
    function put(i, whole) {
      const k = list[i], F = k.front, { half } = shapes[i], node = n => full[i].getObjectByName(n), body = new THREE.Group(); mid = shapes[i].mid; shell?.removeFromParent(); shell = new THREE.Group(); body.position.set(0, -CG, AXLES); shell.add(body); worn = { i, whole };
      if (whole) body.add(dress(node('body_hi')), ...light({ paint: lo[i].body.paint, rest: lo[i].body.rest }, ghost)); else body.add(...light(lo[i].body));                              // the light body throws the full one's shadow
      body.add(Object.assign(new THREE.Mesh(markG[i], marks), { receiveShadow: true, renderOrder: -1 })); sign();
      wheels = [0, 1, 2, 3].map(n => { const e = n < 2 ? F : k.rear, x = n & 1 ? -1 : 1, piv = new THREE.Group(), side = new THREE.Group(), spin = whole ? dress(node('wheel_hi')) : Object.assign(new THREE.Mesh(lo[i].wheel, partM), { renderOrder: -1 }); if (x < 0) side.rotation.y = Math.PI; side.scale.set(e.w / F.w, e.r / F.r, e.r / F.r); side.add(spin); if (whole) side.add(dress(node('caliper'))); piv.add(side); piv.position.set(x * e.x, 0, AXLES + (n < 2 ? .5 : -.5) * k.wheelbase); shell.add(piv); return { piv, spin, s: x * R / e.r, r: e.r, front: n < 2 }; });
      flame.geometry = flameG[i]; pool.position.set(0, .03 - CG, mid + half[1] + 10.5); pool.scale.set(7, 1, 22); tail.position.set(0, .03 - CG, mid - half[1] - 2.1); tail.scale.set(1.53 * half[0] * 2, 1, 3.6); blob.scale.set(half[0] / 1.12, 1, half[1] / 2.2); root.add(shell);
    }
    return { root, blob, brake, get lamps() { return list[worn.i].lamps; }, get worn() { return worn; }, get plate() { return said || 'APX 07'; }, night(on) { pool.visible = lod && on > 4; tail.visible = on > 4; this.dim = on > 4; marks.emissiveIntensity = on > 4 ? .7 : 0; }, name(t) { said = t; sign(); }, paint: c => paint.color.set(c),
      wear(i) { if (i === want) return; want = i; const whole = !lod && !!full[i]?.isObject3D; put(i, whole); if (!lod && !whole) load(i).then(() => want === i && put(i, true), () => { if (want === i) want = -1; }); },       // the light car stands in at once until the full one has arrived; without a connection it has to do, and picking it again tries again
      turn(a) { q.setFromAxisAngle(Y, a); root.quaternion.multiply(q); blob.quaternion.multiply(q); blob.position.sub(root.position).applyQuaternion(q).add(root.position); },                      // on the menu's turntable
      sync(car, time) {
      root.position.copy(car.p); root.quaternion.copy(car.q); root.userData.wheels = car.wheels;
      wheels.forEach((w, i) => { const k = car.wheels[i]; w.piv.position.y = w.r - CG + Math.min(.1, k.comp - .07); if (w.front) w.piv.rotation.y = -Math.max(-.6, Math.min(.6, car.steer * (car.fwd < 12 ? 1 : 1.8) + car.beta * .85)); w.spin.rotation.x = k.angle * w.s; });
      brake.emissiveIntensity = car.in.brake > .1 || car.in.hand ? 13 : this.dim ? 3.2 : 1.6;
      const pop = car.shift > .05 && car.rpm > 6500 ? .5 : 0, a = Math.max(car.boost, pop), u = flame.material.uniforms; flame.visible = a > .03; u.a.value = a; u.t.value = time;
      car.T.ground(car.p.x, car.p.z, car.idx, g); up.set(g.nx, g.ny, g.nz); const h = car.p.y - CG - g.h, yaw = Math.atan2(2 * (car.q.x * car.q.z + car.q.w * car.q.y), 1 - 2 * (car.q.x ** 2 + car.q.y ** 2)), dx = Math.sin(yaw) * mid, dz = Math.cos(yaw) * mid; blob.visible = h < 2.2; blob.material.opacity = Math.max(0, 1 - h / 1.6) * .92; blob.position.set(car.p.x + dx, g.h + .02 - (g.nx * dx + g.nz * dz) / g.ny, car.p.z + dz); blob.quaternion.setFromUnitVectors(Y, up).multiply(q.setFromAxisAngle(Y, yaw));
    } };
  }
  return { list, shapes, first, make, picture, rack, emblem, badge, load };
}
