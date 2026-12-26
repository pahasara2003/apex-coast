// The road itself and everything bolted to it: barriers, bridge, galleries, crossings, lamps, signs, ramps.
import * as THREE from '../vendor/three.module.min.js';
import { EDGE, clamp, lerp, smooth } from './track.js';
import { tune } from './light.js';
import { Bars, Shafts } from './fx.js';
import { Bin } from './build.js';
const { Vector3: V3, BufferGeometry, Float32BufferAttribute: F32, Mesh, InstancedMesh } = THREE, std = o => tune(new THREE.MeshStandardMaterial(o));
const wrap = (s, L) => ((s % L) + L) % L;

// Street lamps: every other thing asks lampAt() how much lamp light reaches a point (1 = right under one)
export function streetLamps(T) {
  const list = [], P = new V3(), bins = new Map, C = 40, hard = s => T.galleryW(s) > .2; let last = -99;
  for (let s = 0, side = 1; s < T.len; s += 2) { const land = T.land(s), br = T.bridgeW(s) > .5, gap = br ? 36 : land === 'V' ? 27 : land === 'H' ? 44 : s < 420 || s > T.len - 60 ? 34 : 0; if (!gap || s - last < gap || hard(s)) continue; last = s; side = br || land === 'H' ? 1 : -side; const w = T.halfAt(s); T.point(s, side * (w + EDGE + .45 - 2.7), P); list.push({ s, side, w, x: P.x, y: P.y + 8.1, z: P.z }); }
  for (const l of list) for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) { const k = Math.floor(l.x / C) + i + ',' + (Math.floor(l.z / C) + j); (bins.get(k) || bins.set(k, []).get(k)).push(l); }
  return { list, at(x, y, z) { let e = 0; for (const l of bins.get(Math.floor(x / C) + ',' + Math.floor(z / C)) || []) { const h = l.y - y; if (h > .5) e += 66 * h / ((x - l.x) ** 2 + (z - l.z) ** 2 + h * h) ** 1.5; } return Math.min(1.2, e); } };
}

export async function buildRoad(scene, T, G, tex, lamps, { rnd }) {
  const L = T.len, rows = T.n, SECT = 36, P = new V3(), Q = new V3(), UP = new V3(0, 1, 0), W = s => T.halfAt(wrap(s, L)), bw = s => T.bridgeW(wrap(s, L)), gw = s => T.galleryW(wrap(s, L)), land = s => T.land(wrap(s, L)), hard = s => bw(s) > .5 || gw(s) > .5;
  const add = (g, mat, shadow = true) => { const m = new Mesh(g, mat); m.castShadow = shadow; m.receiveShadow = true; m.matrixAutoUpdate = false; scene.add(m); return m; };

  // ---- surface: grain from a scan; lanes, wheel tracks, damp patches and paint worked out from the distance to the centre line ----
  tex.asphaltN.repeat.set(1 / 2.3, 1 / 2.3);
  const road = tune(new THREE.MeshStandardMaterial({ normalMap: tex.asphaltN, normalScale: new THREE.Vector2(.5, .5), roughness: .8, vertexColors: true, envMapIntensity: .72 }), { baked: true, edit: s => {
    Object.assign(s.uniforms, { tRd: { value: tex.road }, tZ: { value: tex.noise }, uSt: { value: T.startS } }); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aR; varying vec3 vR;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvR=aR;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vR; uniform sampler2D tRd,tZ,tFar; uniform float uSt; float wet,ruf; float bar(float x,float h,float aa){ return (1.-smoothstep(h-aa*.5,h+aa*.5,abs(x)))*min(1.,h*2./aa); }`)
      .replace('#include <map_fragment>', `float d=vR.x,w=vR.z,aa=max(fwidth(d),.004),hw=smoothstep(8.2,9.6,w); vec3 t1=texture2D(tRd,vR.xy/4.7).rgb,t2=texture2D(tZ,vR.yx/vec2(97.,31.)).rgb;
      float lw=mix(w,w*.5,hw),x=(fract(d/lw)-.5)*lw,tr=exp(-pow((abs(x)-.86)/.36,2.)); float al=.078*(.45+1.1*t1.r)*(.74+.55*t1.g)*(.78+.44*t2.r); al*=1.-.17*tr-.10*exp(-x*x*6.); ruf=.86-.12*tr;
      wet=smoothstep(.50,.66,t2.g*.72+t1.b*.28+tr*.05-.03*hw)*.8*(1.-min(1.,vColor.g*6.)); al*=1.-.42*wet; ruf=mix(ruf,.24,wet); vec3 c=al*vec3(1.,1.,1.02);
      float worn=clamp(.62+.75*(t1.r-.42)+.5*(t2.b-.5),.25,1.), e=w-.42, wl=bar(d-e,.07,aa)+(1.-hw)*bar(d+e,.07,aa), yl=(1.-hw)*(bar(d-.13,.055,aa)+bar(d+.13,.055,aa))+hw*bar(d+e,.08,aa);
      float dash=step(fract(vR.y/12.),.34); wl+=hw*dash*(bar(d,.07,aa)+bar(d-w*.5,.07,aa)+bar(d+w*.5,.07,aa));
      c=mix(c,vec3(.56,.57,.56),clamp(wl,0.,1.)*worn); c=mix(c,vec3(.55,.35,.045),clamp(yl,0.,1.)*worn); ruf=mix(ruf,.55,clamp(wl+yl,0.,1.)*worn*.8);
      if(abs(vR.y-uSt)<.9&&abs(d)<e){ float k=mod(floor(d/.6)+floor((vR.y-uSt)/.6),2.); c=mix(vec3(.02),vec3(.6),k)*(.7+.3*worn); ruf=.6; } diffuseColor.rgb=c;
      #ifdef USE_SHADOWMAP
      farSh=texture2D(tFar,vec2(vR.y/${T.len.toFixed(3)},d/24.+.5)).r;
      #endif`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=ruf;').replace('#include <normal_fragment_maps>', THREE.ShaderChunk.normal_fragment_maps.replace('mapN.xy *= normalScale;', 'mapN.xy *= normalScale*(1.-.9*wet);')); } });
  const lat = [-1, -.72, -.42, -.14, .14, .42, .72, 1], per = Math.ceil(rows / SECT), nl = lat.length;
  for (let a = 0; a < rows; a += per) {
    const b = Math.min(rows, a + per), p = [], r = [], c = [], n = [], u = [], ix = [];
    for (let i = a; i <= b; i++) for (const q of lat) { const k = i % rows, s = i * T.ds, w = W(s), d = q * w; T.point(s, d, P); p.push(P.x, P.y, P.z); const m = Math.hypot(1, T.bank[k], T.grade[k]); n.push((-T.grade[k] * T.tx[k] - T.bank[k] * T.rx[k]) / m, 1 / m, (-T.grade[k] * T.tz[k] - T.bank[k] * T.rz[k]) / m); u.push(d, s); r.push(d, s, w); const g = gw(s); c.push(1 - g * (.42 + .22 * q), g * (.16 + .14 * Math.exp(-(((d - 2.2) / 4) ** 2))), lamps.at(P.x, P.y, P.z)); }
    for (let i = 0; i < b - a; i++) for (let e = 0; e < nl - 1; e++) { const k = i * nl + e; ix.push(k, k + 1, k + nl, k + 1, k + nl + 1, k + nl); }
    const g = new BufferGeometry(); for (const [name, arr, sz] of [['position', p, 3], ['normal', n, 3], ['uv', u, 2], ['color', c, 3], ['aR', r, 3]]) g.setAttribute(name, new F32(arr, sz)); g.setIndex(ix); add(g, road, false);
  }

  // ---- materials ----
  const steel = std({ color: 0x9da2a5, metalness: .85, roughness: .46, side: THREE.DoubleSide }), dark = std({ color: 0x24282b, metalness: .6, roughness: .5 }), wood = tune(new THREE.MeshLambertMaterial({ color: 0x5b4a39, side: THREE.DoubleSide }));
  tex.concrete.repeat.set(.25, .25); tex.concreteN.repeat.set(.25, .25);
  const conc = tune(new THREE.MeshLambertMaterial({ map: tex.concrete, normalMap: tex.concreteN, vertexColors: true, side: THREE.DoubleSide }), { baked: true, edit: s => { s.uniforms.tZ = { value: tex.noise }; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tZ;')
    .replace('#include <map_fragment>', `#include <map_fragment>
      vec2 q=vMapUv*4., fw=fwidth(q); float up=abs(normalize(cross(dFdx(vW),dFdy(vW))).y); vec3 z1=texture2D(tZ,q/vec2(31.,23.)).rgb,z2=texture2D(tZ,vec2(q.x/4.3,q.y/57.+.37)).rgb; diffuseColor.rgb*=.66+.68*z1.r;
      float run=smoothstep(.48,.70,z2.g)*(1.-up); diffuseColor.rgb*=1.-.52*run; float jd=3.-abs(fract(q.x/6.)-.5)*6., jo=1.-smoothstep(.014,.022+fw.x,jd); diffuseColor.rgb*=1.-.6*jo*min(1.,.03/fw.x);
      vec2 g=(fract(q/vec2(1.5,1.2))-.5)*vec2(1.5,1.2); diffuseColor.rgb*=1.-.6*(1.-smoothstep(.024,.034,length(g)))*(1.-smoothstep(.01,.03,max(fw.x,fw.y)))*(1.-up);
      float moss=smoothstep(.50,.74,z1.g+up*.10+run*.08)*(1.-min(1.,vColor.g*4.)); diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.g*vec3(.66,.74,.44),moss*.6);`); } });

  // Sweep a cross-section along the road. Points are [out, up, sky seen, lamp light]; with `side`, "out" counts from the road edge. Texture runs in metres round the section.
  function sweep(profile, s0, s1, step, mat, { closed = false, caps = false, side = 0, skip } = {}) {
    const n = Math.max(2, Math.round((s1 - s0) / step)), cut = Math.max(2, Math.ceil(n / Math.max(1, Math.round((s1 - s0) / (L / SECT))))), pl = profile.length, segs = closed ? pl : pl - 1, arc = [0]; for (let e = 0; e < segs; e++) { const a = profile[e], b = profile[(e + 1) % pl]; arc.push(arc[e] + Math.hypot(b[0] - a[0], b[1] - a[1])); }
    for (let a = 0; a < n; a += cut) {
      const b = Math.min(n, a + cut), pp = [], uu = [], cc = [], ix = [], w = segs * 2;
      for (let i = a; i <= b; i++) for (let e = 0; e < segs; e++) for (const q of [e, e + 1]) { const s = s0 + (s1 - s0) * i / n, [d, h, sky = 1, glow = 0] = profile[q % pl]; T.point(s, side ? side * (W(s) + d) : d, P); pp.push(P.x, P.y + h, P.z); uu.push(s, arc[q]); cc.push(sky, glow, lamps.at(P.x, P.y + h, P.z)); }
      for (let i = 0; i < b - a; i++) { if (skip && skip(s0 + (s1 - s0) * (a + i + .5) / n)) continue; for (let e = 0; e < segs; e++) { const k = i * w + e * 2; ix.push(k, k + 1, k + w, k + 1, k + w + 1, k + w); } } if (!ix.length) continue;
      if (caps) for (const [i, flip] of [[0, 0], [b - a, 1]]) if ((i ? b : a) % n === 0) { const st = pp.length / 3; for (let q = 0; q < pl; q++) { const k = i * w + q * 2; pp.push(pp[k * 3], pp[k * 3 + 1], pp[k * 3 + 2]); uu.push(profile[q][0], profile[q][1]); cc.push(1, 0, 0); } const tri = THREE.ShapeUtils.triangulateShape(profile.map(q => new THREE.Vector2(q[0], q[1])), []); for (const [x, y, z] of tri) flip ? ix.push(st + x, st + z, st + y) : ix.push(st + x, st + y, st + z); }
      const g = new BufferGeometry(); g.setAttribute('position', new F32(pp, 3)); g.setAttribute('uv', new F32(uu, 2)); g.setAttribute('color', new F32(cc, 3)); g.setIndex(ix); g.computeVertexNormals(); add(g, mat);
    }
  }
  const M4 = new THREE.Matrix4(), Qn = new THREE.Quaternion(), Sc = new V3(), parts = [];
  const place = (geo, mat, list, shadow = true) => {                      // list: [s, d, up, yaw, sx, sy, sz] in road coordinates
    const bins = new Map; for (const it of list) { const k = Math.floor(wrap(it[0], L) / L * SECT); (bins.get(k) || bins.set(k, []).get(k)).push(it); }
    for (const b of bins.values()) { const m = new InstancedMesh(geo, mat, b.length); b.forEach(([s, d, h, yaw = 0, sx = 1, sy = 1, sz = 1], i) => { T.point(s, d, P); const k = Math.floor(wrap(s, L) / T.ds) % rows; Qn.setFromAxisAngle(UP, Math.atan2(T.tx[k], T.tz[k]) + yaw); m.setMatrixAt(i, M4.compose(Q.set(P.x, P.y + h, P.z), Qn, Sc.set(sx, sy, sz))); }); m.castShadow = shadow; m.receiveShadow = true; m.matrixAutoUpdate = false; m.computeBoundingSphere(); scene.add(m); parts.push([m, Math.max(300, 3300 * Math.max(...b.map(([, , , , ...z]) => z.sort((p, q) => q - p)[1] ?? 1))) + m.boundingSphere.radius]); }
  };
  const unit = new THREE.BoxGeometry(1, 1, 1), frame = s => { const k = Math.floor(wrap(s, L) / T.ds) % rows, O = T.point(s, 0, new V3()); return (x, y, z) => [O.x + T.rx[k] * x + T.tx[k] * z, O.y + y + T.bank[k] * clamp(x, -12, 12), O.z + T.rz[k] * x + T.tz[k] * z]; };

  // ---- barriers: steel on the cliffs, timber by the fields, concrete on the highway, a sea wall in town ----
  const wb = [[0, .46], [.07, .50], [.075, .55], [.01, .60], [.01, .64], [.075, .69], [.07, .75], [0, .79]].map(([d, h]) => [EDGE + .08 - d, h]), jersey = [[0, -.15, .7], [.02, .09, .85], [.15, .32], [.2, .84], [.38, .84], [.43, .32], [.56, .09], [.58, -.15]].map(([d, ...r]) => [EDGE + d, ...r]), kerb = [[0, -.15, .7], [.02, .5], [.05, .55], [.3, .55], [.34, -.15]].map(([d, ...r]) => [EDGE + d, ...r]);
  const rail = (h, w = .14, t = .035) => [[0, h - w], [0, h + w], [t * 2, h + w], [t * 2, h - w]].map(([d, y]) => [EDGE + .06 + d, y]), not = c => s => hard(s) || !c.includes(land(s)), pipe = (o, h, r) => [[-r, 0], [0, r], [r, 0], [0, -r]].map(([d, y]) => [o + d, h + y]);
  for (const side of [-1, 1]) {
    sweep(wb, 0, L, 2, steel, { side, skip: not('CMP') }); for (const h of [.38, .80]) sweep(rail(h), 0, L, 4, wood, { side, closed: true, skip: not('F') }); sweep(jersey, 0, L, 3, conc, { side, closed: true, skip: not('H') });
    sweep(kerb, 0, L, 3, conc, { side, closed: true, skip: not('V') }); for (const h of [.82, 1.06]) sweep(pipe(EDGE + .17, h, .03), 0, L, 3, steel, { side, closed: true, skip: not('V') });
  }
  const posts = [], stakes = [], rods = []; for (let s = 0; s < L; s += 4) if (!hard(s)) for (const e of [-1, 1]) { const d = e * (W(s) + EDGE + .17), l = land(s); 'C'.includes(l) ? posts.push([s, d, .3, 0, .1, 1, .12]) : 'MP'.includes(l) ? stakes.push([s, d, .3, 0, .18, 1.05, .2]) : l === 'F' ? stakes.push([s, d + e * .05, .4, 0, .15, 1.25, .15]) : l === 'V' && s % 8 < 4 && rods.push([s, d, .8, 0, .05, .55, .05]); }
  place(unit, steel, posts); place(unit, wood, stakes); place(unit, steel, rods);

  // ---- bridge ----
  const B0 = T.bridge[0] - 24, B1 = T.bridge[1] + 24, w0 = 7, D = w0 + EDGE + .02, more = new Bin(0, [1, 0, 0]);
  for (const side of [-1, 1]) { sweep([[0, -.3], [.06, .5], [.02, .86], [.34, .86], [.42, -.3]].map(([d, h]) => [EDGE + .02 + d, h]), B0, B1, 3, conc, { side, closed: true, caps: true }); for (const h of [1.12, 1.34]) sweep(pipe(EDGE + .22, h, .035), B0, B1, 3, steel, { side, closed: true }); }
  sweep([[-D - .7, -.06], [D + .7, -.06], [D + .7, -.79], [D - 1.6, -1.34, .7], [3.4, -2.94, .6], [-3.4, -2.94, .6], [-D + 1.6, -1.34, .7], [-D - .7, -.79]], B0, B1, 3, conc, { closed: true, caps: true });
  for (let s = T.bridge[0] + 14; s < T.bridge[1]; s += 38) { const f = frame(s), h = f(0, 0, 0)[1] + 12; more.box(f, -2.8, 2.8, -h, -2.9, -1.1, 1.1); more.box(f, -3.9, 3.9, -4.1, -2.85, -1.35, 1.35); more.box(f, -4.4, 4.4, -h, -h + 4.5, -2.4, 2.4); }

  // ---- cliff galleries: vaulted back wall, ribbed ceiling, columns on the open side, lamps down the middle ----
  const near = { edit: s => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance*=smoothstep(45.,15.,distance(vW,cameraPosition));'); } };              // farther ones are drawn by Bars, below
  const lens = { edit: s => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance*=smoothstep(45.,15.,distance(vW,cameraPosition))*smoothstep(.3,.8,-inverseTransformDirection(normal,viewMatrix).y);'); } };   // a street lamp shines from its underside only
  const lampM = tune(new THREE.MeshStandardMaterial({ color: 0, emissive: 0xffd9a0, emissiveIntensity: 7 }), near), tubes = [];
  for (const [G0, G1] of T.galleries) {
    sweep([[D + .04, -.3, .22, .10], [D + .04, .8, .3, .14], [D + .32, .95, .3, .14], [D + .32, 3.6, .32, .18], [D + .26, 4.7, .3, .22], [D - .13, 5.7, .26, .24], [D - .93, 6.3, .25, .22], [3.2, 6.42, .28, .30], [-1.5, 6.42, .34, .16], [-D + .6, 6.36, .5, .06], [-D - 1.7, 6.3, .8, 0]], G0, G1, 2.5, conc);
    sweep([[-D - 1.75, 6.05], [-D - 1.75, 7.15], [D + 6.5, 8.7], [D + 6.5, 6.5], [-D - 1.4, 6.5]], G0 - 1.5, G1 + 1.5, 4, conc, { closed: true, caps: true });
    sweep([[0, -.3], [.02, .8], [.35, .8], [.4, -.3]].map(([d, h]) => [EDGE + .02 + d, h, .8]), G0, G1, 4, conc, { side: -1, closed: true, caps: true }); sweep([[.02, 0], [.02, .22], [.3, .22]].map(([d, h]) => [EDGE + d, h, .4, .15]), G0, G1, 4, conc, { side: 1 });
    for (let s = G0 + 1; s < G1; s += 7) { const f = frame(s), x = -D - .95, grey = { col: [.8, 0, 0] }, dim = { col: [.42, .16, 0] }; more.box(f, x - .42, x + .42, -.6, 5.3, -.45, .45, grey); more.face([[x - .42, 5.3, .45], [x + .42, 5.3, .45], [x + 1.5, 6.42, .45], [x - .42, 6.42, .45]].map(q => f(...q)), f(x, 5.6, 0), grey); more.face([[x - .42, 5.3, -.45], [x + .42, 5.3, -.45], [x + 1.5, 6.42, -.45], [x - .42, 6.42, -.45]].map(q => f(...q)), f(x, 5.6, 0), grey); more.face([[x + .42, 5.3, -.45], [x + .42, 5.3, .45], [x + 1.5, 6.42, .45], [x + 1.5, 6.42, -.45]].map(q => f(...q)), f(x, 6.3, 0), grey); more.box(f, x + .3, D - .9, 5.95, 6.42, -.32, .32, { ...dim, skip: 't' }); if (Math.round((s - G0 - 1) / 7) % 2 === 0) tubes.push([s + 3.5, 1.9, 6.34, 0, .24, .12, 2.6]); }
    for (const [s, e] of [[G0, -1], [G1, 1]]) { const f = frame(s); more.box(f, D + .02, D + 5.5, -.5, 6.05, e < 0 ? -.8 : 0, e < 0 ? 0 : .8); more.box(f, -D - 2, D + 5.5, 6.05, 9.3, e < 0 ? -.8 : 0, e < 0 ? 0 : .8); more.box(f, -D - 2.3, D + 5.8, 9.3, 9.65, e < 0 ? -1.05 : -.2, e < 0 ? .2 : 1.05); more.box(f, -D - 2, -D - .3, -.8, 6.05, e < 0 ? -.8 : 0, e < 0 ? 0 : .8); }
  }
  place(unit, lampM, tubes, false);

  // ---- roads crossing over the highway ----
  for (const s of T.overs) { const f = frame(s), w = W(s) + EDGE, y = 7.1, grey = { col: [.9, 0, 0] }, under = { col: [.55, 0, 0] }; more.box(f, -w - 13, w + 13, y - .32, y, -5, 5, { col: [.42, 0, 0] }); for (const z of [-5, 5]) more.box(f, -w - 13, w + 13, y - .5, y + .85, z - .17, z + .17, grey); for (const z of [-3.4, 0, 3.4]) more.box(f, -w - 9, w + 9, y - 1.3, y - .32, z - .35, z + .35, under);
    for (const e of [-1, 1]) { for (const z of [-3.4, 0, 3.4]) more.box(f, e * (w + 1.5) - .45, e * (w + 1.5) + .45, -1, y - 1.9, z - .45, z + .45, grey); more.box(f, e * (w + 1.5) - .7, e * (w + 1.5) + .7, y - 1.95, y - 1.3, -4.6, 4.6, grey); const a = e * (w + 8.6), b = e * (w + 9.6); more.box(f, Math.min(a, b), Math.max(a, b), -1, y - .32, -5.2, 5.2, grey); } }
  add(more.geometry(), conc);

  // ---- street lamps ----
  const pole = new THREE.CylinderGeometry(.07, .12, 1, 8), poles = [], arms = [], heads = []; for (const { s, side, w } of lamps.list) { const d = side * (w + EDGE + .45); poles.push([s, d, 3.9, 0, 1, 8.8, 1]); const y = T.point(s, d, P).y, at = (e, h) => [s, e, y + h - T.point(s, e, P).y]; arms.push([...at(d - side * 1.3, 8.24), 0, 2.7, .08, .08]); heads.push([...at(d - side * 2.6, 8.17), 0, .9, .12, .34]); }
  place(pole, dark, poles); place(unit, dark, arms, false); const headM = tune(new THREE.MeshStandardMaterial({ color: 0x101010, emissive: 0xffc98a, emissiveIntensity: 1 }), lens); place(unit, headM, heads, false);
  { const all = [...heads.map(q => [q, 0]), ...tubes.map(q => [q, 1])], bars = new Bars(scene, all.length), A = new V3(), B = new V3(), down = new V3(0, -1, 0); all.forEach(([[s, d, h], on], i) => { T.point(s, d, P); P.y += h - .06; const k = Math.floor(wrap(s, L) / T.ds) % rows, v = on ? [T.tx[k] * 1.3, T.tz[k] * 1.3] : [T.rx[k] * .45, T.rz[k] * .45]; bars.set(i, A.set(P.x - v[0], P.y, P.z - v[1]), B.set(P.x + v[0], P.y, P.z + v[1]), .07, on ? [7, 4.8, 2.5] : [11, 6.4, 2.8], on ? 0 : 1, down, .4, 45); });
    new Shafts(scene, heads.map(([s, d, h]) => { const p = T.point(s, d, new V3()); p.y += h; return p; })); }

  // ---- signs, drawn on canvases ----
  const paint = (w, h, f) => { const c = Object.assign(document.createElement('canvas'), { width: w, height: h }); f(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t; };
  await document.fonts.load('700 40px "Apex Condensed"'); const word = (g, t, x, y, size, col, al = 'center') => { g.fillStyle = col; g.font = `700 ${size}px "Apex Condensed", sans-serif`; g.textAlign = al; g.textBaseline = 'middle'; g.fillText(t, x, y); };
  const MARK = [['#fff', 'M2 59 31 5H40.4C36 14 34.6 21.5 39.6 28 43.6 33.2 42.4 37.4 36 41 25.6 46.6 20 50.6 18.6 59Z'], ['#ff5a1f', 'M43.2 5H49L63 59H36.4C37 53.4 41.6 50.4 47.6 46.6 55 41.8 55.4 35.4 50.4 29.8 44.4 23.2 40.8 16 43.2 5Z']], mark = (g, x, y, h) => { g.save(); g.translate(x, y); g.scale(h / 64, h / 64); for (const [c, d] of MARK) { g.fillStyle = c; g.fill(new Path2D(d)); } g.restore(); };
  const sign = (t, o = {}) => tune(new THREE.MeshStandardMaterial({ map: t, roughness: .5, ...o })), board = new THREE.PlaneGeometry(1, 1), chevL = [], chevR = [], sp = [];
  const chev = paint(192, 256, g => { g.fillStyle = '#e9a90c'; g.fillRect(0, 0, 192, 256); g.fillStyle = '#121212'; g.beginPath(); for (const [x, y] of [[34, 22], [98, 22], [164, 128], [98, 234], [34, 234], [100, 128]]) g.lineTo(x, y); g.fill(); g.strokeStyle = '#121212'; g.lineWidth = 6; g.strokeRect(7, 7, 178, 242); });
  for (let s = 0; s < L; s += 15) { const k = T.kappa[Math.floor(s / T.ds) % rows]; if (Math.abs(k) < 1 / 175 || hard(s)) continue; const d = -Math.sign(k) * (W(s) + EDGE + 1.1); (k > 0 ? chevR : chevL).push([s, d, 1.6, Math.PI + Math.sign(k) * .28, .84, 1.12, 1]); sp.push([s + .06, d, .5, 0, .08, 2.2, .08]); }
  const flip = chev.clone(); flip.repeat.x = -1; flip.wrapS = THREE.RepeatWrapping; flip.offset.x = 1; place(board, sign(chev), chevR); place(board, sign(flip), chevL); place(unit, steel, sp);
  const ban = paint(1024, 128, (g, w, h) => { g.fillStyle = '#0e1420'; g.fillRect(0, 0, w, h); g.fillStyle = '#ff5a1f'; g.fillRect(0, h - 14, w, 14); mark(g, 26, 8, 100); word(g, 'APEX COAST', 330, 62, 92, '#fff'); word(g, 'NORTH COAST ROAD', 770, 62, 62, '#dfe9ee'); });
  const bans = []; for (let i = -5; i < 9; i++) if (i !== 0) bans.push([T.startS + i * 13, -W(T.startS) - EDGE - .55, .95, -Math.PI / 2, 11, 1.35, 1]); place(board, sign(ban, { side: THREE.DoubleSide }), bans);
  const top = paint(2048, 192, (g, w, h) => { g.fillStyle = '#0e1420'; g.fillRect(0, 0, w, h); const q = 32; for (let y = 0; y < 6; y++) for (let x = 0; x < 9; x++) for (const X of [x * q, w - (x + 1) * q]) { g.fillStyle = (x + y) % 2 ? '#0c0e10' : '#f4f4f0'; g.fillRect(X, y * q, q, q); } mark(g, w / 2 - 560, 14, 164); word(g, 'APEX COAST', w / 2 + 90, h / 2 + 8, 176, '#fff'); });
  const truss = (s, wide, y0, y1) => { const fr = []; for (const d of [-wide, wide]) { for (const [x, z] of [[-.3, -.3], [.3, -.3], [-.3, .3], [.3, .3]]) fr.push([s + z, d + x, y1 / 2 - .1, 0, .09, y1 + .2, .09]); for (let y = .4; y < y1; y += .75) fr.push([s - .3, d, y, 0, .62, .05, .05], [s + .3, d, y, 0, .62, .05, .05], [s, d - .3, y, 0, .05, .05, .62], [s, d + .3, y, 0, .05, .05, .62]); } for (const y of [y0, y1 - .05]) for (const z of [-.3, .3]) fr.push([s + z, 0, y, 0, 2 * wide, .1, .1]); for (let x = -wide + 1; x < wide; x += 1.4) fr.push([s - .3, x, (y0 + y1) / 2, 0, .05, y1 - y0, .05]); place(unit, dark, fr); };
  { const s = T.startS, w = W(s) + EDGE; truss(s, w + 1.1, 5.55, 7); place(board, sign(top), [[s - .37, 0, 6.25, Math.PI, 2 * w + 1.4, 1.42, 1], [s + .37, 0, 6.25, 0, 2 * w + 1.4, 1.42, 1]]); }
  const way = (lines, exit) => paint(1024, 384, (g, w, h) => { g.fillStyle = '#0b5a3c'; g.fillRect(0, 0, w, h); g.strokeStyle = '#eef2ee'; g.lineWidth = 9; g.beginPath(); g.roundRect(14, 14, w - 28, h - 28, 26); g.stroke(); lines.forEach((t, i) => { word(g, t[0], 60, 105 + i * 120, 112, '#f4f6f2', 'left'); word(g, t[1], w - 60, 105 + i * 120, 112, '#f4f6f2', 'right'); }); if (exit) { g.fillStyle = '#e9a90c'; g.fillRect(24, h - 92, w - 48, 66); word(g, exit, w / 2, h - 57, 66, '#14160f'); } });
  const hs = []; for (let s = 0; s < L; s += 10) if (W(s) > 10.9) hs.push(s); const at = f => hs[Math.floor(hs.length * f)], signs = [[at(.10), [['Fern Harbor', '2'], ['Slate Point', '4']]], [at(.52), [['Fern Harbor', '1'], ['Cedar Flats', '9']], 'EXIT 14  MILL ROAD'], [at(.90), [['Harbor Front', '¼'], ['Ferry', '½']]]];
  for (const [s, lines, exit] of signs) { const w = W(s) + EDGE; truss(s, w + 1, 6.1, 7.4); place(board, sign(way(lines, exit)), [[s - .42, 3.6, 7.2, Math.PI, 8.6, 3.2, 1]]); place(board, dark, [[s + .3, 3.6, 7.2, 0, 8.6, 3.2, 1]]); }

  // ---- kicker ramps, built from the same function the tyres feel ----
  const rampT = paint(512, 512, g => { g.fillStyle = '#3a3d40'; g.fillRect(0, 0, 512, 512); g.fillStyle = '#e8a313'; for (let i = -1; i < 4; i++) { g.beginPath(); const y = i * 190; g.moveTo(20, y + 150); g.lineTo(256, y); g.lineTo(492, y + 150); g.lineTo(492, y + 230); g.lineTo(256, y + 80); g.lineTo(20, y + 230); g.fill(); } g.fillStyle = 'rgba(20,20,22,.4)'; for (let i = 0; i < 900; i++) g.fillRect(rnd() * 512, rnd() * 512, 1 + rnd() * 2, 6 + rnd() * 46); }); rampT.wrapT = THREE.RepeatWrapping;
  const rampM = std({ map: rampT, roughness: .55, metalness: .35, side: THREE.DoubleSide }), rampS = std({ color: 0x2b2e31, roughness: .6, metalness: .5, side: THREE.DoubleSide });
  for (const r of T.ramps) { const p = [], u = [], ix = [], sd = [], si = [], K = 22, k0 = Math.floor(r.s / T.ds), q = {};
    for (let i = 0; i <= K; i++) for (const e of [-1, 1]) { const s = r.s + r.len * Math.min(i / K, .9999), d = r.d + e * r.hw; T.point(s, d, P); T.ground(P.x, P.z, k0 + (s - r.s) / T.ds | 0, q); const y = P.y + Math.max(.01, q.h - P.y); p.push(P.x, y, P.z); u.push((e + 1) / 2, i / K * 2); sd.push(P.x, y, P.z, P.x, P.y - .1, P.z); }
    for (let i = 0; i < K; i++) { const k = i * 2; ix.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); for (const e of [0, 2]) { const w = i * 4 + e; si.push(w, w + 1, w + 4, w + 1, w + 5, w + 4); } } const w = K * 4; si.push(w, w + 1, w + 2, w + 1, w + 3, w + 2);
    for (const [pp, uu, ii, mm] of [[p, u, ix, rampM], [sd, null, si, rampS]]) { let g = new BufferGeometry(); g.setAttribute('position', new F32(pp, 3)); if (uu) g.setAttribute('uv', new F32(uu, 2)); g.setIndex(ii); if (!uu) g = g.toNonIndexed(); g.computeVertexNormals(); add(g, mm); } }

  return { conc, wood, dark, steel, unit, place, sweep, frame, paint, word, sign, board, update(cam) { for (const [m, far] of parts) m.visible = m.boundingSphere.center.distanceTo(cam.position) < far; },                // not where they are thinner than a fifth of a pixel
    night(on) { headM.emissiveIntensity = .15 + on * 11; } };
}
