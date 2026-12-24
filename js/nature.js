// Forest, undergrowth and rocks.
import * as THREE from '../vendor/three.module.min.js';
import { clamp, lerp, smooth, fbm } from './track.js';
import { field } from './land.js';
import { U, VERT, FRAG, AIR, tune } from './light.js';
const { Vector3: V3 } = THREE;

export function plantForest(scene, T, G, tex, meta, { rnd, shade, taken, lampAt }) {
  const kinds = meta.kinds, id = Object.fromEntries(kinds.map((k, i) => [k.name, i])), tall = new Map, low = new Map, P = new V3(), o = {}; let n = 0;
  const cellOf = (map, size, x, z) => { const k = Math.floor(x / size) + ',' + Math.floor(z / size); return map.get(k) || map.set(k, []).get(k); };
  const add = (map, size, name, x, y, z, h, wide = 1, sh = 1) => { cellOf(map, size, x, z).push([x, y - .06 - h * .006, z, h, id[name], Math.floor(rnd() * 8), wide, sh * (.82 + rnd() * .36), rnd(), G.dist(x, z) < 40 ? lampAt(x, y + 3, z) : 0]); n++; };

  // Woods: a jittered grid thinned by clearings, height, steepness, farmland and buildings
  const step = 7.4; for (let z = G.z0; z < G.z1; z += step) for (let x = G.x0; x < G.x1; x += step) {
    const X = x + rnd() * step, Z = z + rnd() * step, r = rnd(), r2 = rnd(), a = G.dist(X, Z); if (a < 7) continue; const h = G.hAt(X, Z); if (h < 3.2 || h > 330) continue;
    const farm = G.at(G.Farm, X, Z); let p = smooth(.24, .38, fbm(X / 120 + 3, Z / 120, 3)) * smooth(320, 215, h); if (farm > .3) p = lerp(p, field(X, Z).edge < 5 ? .8 : .02, smooth(.3, .6, farm)); if (a < 26) p *= .75; if (r > p) continue;
    const sl = G.slope(X, Z); if (sl > 1.25 || taken(X, Z, 3.5)) continue; const y = G.hAt(X, Z) - sl * .5, near = a < 20, hi = 1 - .45 * smooth(150, 320, h);
    const [name, H, w] = near ? (r2 < .42 ? ['fir_a', 15 + rnd() * 9, 1.1] : r2 < .6 ? ['fir_b', 14 + rnd() * 6, 1] : r2 < .85 ? ['sap_a', 6 + rnd() * 8, 1] : ['sap_b', 3 + rnd() * 5, 1]) : (r2 < .56 ? ['sap_a', 15 + rnd() * 13, .82 + rnd() * .2] : r2 < .82 ? ['fir_a', 19 + rnd() * 11, 1.15] : r2 < .88 ? ['fir_b', 16 + rnd() * 7, 1.1] : ['sap_b', 6 + rnd() * 9, 1]);
    add(tall, 260, name, X, y, Z, H * hi, w); shade(X, Z, 2.2 + H * hi * .17);
  }
  // Undergrowth beside the road only; it fades out before it gets small
  const L = T.len; for (let i = 0; i < 17000; i++) { const s = rnd() * L, side = rnd() < .5 ? -1 : 1, off = 4.2 + rnd() ** 2 * 20, r = rnd(); T.point(s, side * (T.halfAt(s) + off), P); if (T.bridgeW(s) > .02 || (T.galleryW(s) > 0 && side > 0)) continue; const h = T.terrain(P.x, P.z, o).h; if (h < 2.6 || o.a < 4 || taken(P.x, P.z, 1.2) || G.slope(P.x, P.z) > .95) continue; const land = T.land(s), open = land === 'F' || land === 'H'; if (open && off > 9) continue;
    r < (open ? .04 : .42) ? add(low, 120, 'fern', P.x, h, P.z, .9 + rnd() * .7) : r < (open ? .16 : .56) ? add(low, 120, 'bush', P.x, h, P.z, 1.3 + rnd() * 1.5) : r < (open ? .18 : .66) ? add(low, 120, 'sap_b', P.x, h, P.z, 1.2 + rnd() * 2.2) : add(low, 120, 'grass', P.x, h, P.z, .55 + rnd() * .55, 1.1); }

  const N = kinds.length, Ht = meta.height, uni = { ...U, map: { value: tex.trees }, nmap: { value: tex.treesN }, hull: { value: kinds.flatMap(k => k.hull) }, tile: { value: kinds.map(k => new THREE.Vector4(k.w / k.h, 1 - k.y / Ht, k.px / Ht, k.h / k.top)) }, fade: { value: new THREE.Vector2(1, 0) } };
  const bill = dir => `int k=int(aVar.x+.5); vec4 T=tile[k]; float hw=hull[k*6+int(position.y+.5)]*.5, ty=position.y*.2, H=aPos.w*T.w; vec3 p0=aPos.xyz; ${dir}
    float v=mod(floor(atan(td.y,td.x)/.7853982+.5)+aVar.y+16.,8.); vec3 rgt=vec3(td.y,0.,-td.x), wp=p0+rgt*(position.x*hw*H*T.x*aVar.z)+vec3(0.,ty*H,0.); vec2 tu=vec2((v+.5+position.x*hw*.992)/8.,T.y-(1.-ty)*T.z); vT=(1.-ty)*T.z*${Ht}.;`;
  // The pictures touch in the sheet, so seen small, the foot of one shows above the top of the next: nothing is drawn within one screen pixel of a picture's upper edge
  const inside = `varying float vT; float inside(vec2 uv){ vec2 w=fwidth(uv*vec2(3072.,${Ht}.)); return step(max(w.x,w.y),vT); }`;
  const head = `varying float vT; attribute vec4 aPos,aVar; attribute vec2 aMore; uniform float hull[${N * 6}]; uniform vec4 tile[${N}]; uniform vec2 fade;`;
  const mat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: uni, vertexShader: `${VERT} uniform vec3 uS,uF,uGl; uniform vec2 uFd; ${AIR} varying vec4 vA; ${head} varying vec2 vU; varying vec3 vC,vS; varying vec2 vR; varying float vC2;
      void main(){ ${bill('vec2 td=normalize(cameraPosition.xz-p0.xz);')} float dist=distance(cameraPosition.xz,p0.xz), q=fade.y>0.?smoothstep(fade.y*.65,fade.y,dist):0., thin=fade.y>0.?0.:smoothstep(280.,620.,dist);
        if(aMore.x<thin*.5) wp=p0; else wp=p0+(wp-p0)*(1.+.22*thin)*(1.-q); float sw=ty*ty; wp.xz+=vec2(sin(uT*1.7+p0.x*.3+p0.z*.2),cos(uT*1.3+p0.x*.25))*sw*min(H,9.)*.011;
        vU=tu; vR=td; vC2=aVar.x>3.5?1.9:1.; vA=vec4(haze(p0-cameraPosition),clear(p0+vec3(0.,H*ty,0.))); vC=vec3(aVar.w*mix(.62,1.05,ty),aMore.y,aMore.x); vS=vec3(dot(uS.xz,rgt.xz),uS.y,dot(uS.xz,td)); vW=wp; vSun=sunAt(p0+vec3(0.,H*(.25+.6*ty),0.)); gl_Position=projectionMatrix*viewMatrix*vec4(wp,1.); }`,
    fragmentShader: `${FRAG} ${inside} uniform sampler2D map,nmap; varying vec2 vU,vR; varying vec3 vC,vS; varying float vC2; varying vec4 vA;
      void main(){ vec4 c=texture2D(map,vU); vec2 w=fwidth(vU*vec2(3072.,${Ht}.)); float a=c.a*(1.+log2(max(max(w.x,w.y),1.))*.30); a=(a-.5)/max(fwidth(a),.0001)+.5; if(a*inside(vU)<.5) discard;
        vec3 n=texture2D(nmap,vU).xyz*2.-1.; float nl=dot(n,vS), back=max(0.,-vS.z)*.35; vec3 wn=vec3(vR.y,0.,-vR.x)*n.x+vec3(0.,n.y,0.)+vec3(vR.x,0.,vR.y)*n.z;
        vec3 E=uSE*vSun*(max(0.,nl*.72+.28)+back)+amb(wn)*.9+uLamp*vC.y*uNight+beam(vW,wn); vec3 al=c.rgb*mix(vec3(1.30,1.55,1.35),vec3(1.65,1.62,1.15),vC.z*vC.z)*vC.x*vC2; gl_FragColor=vec4(mix(vA.rgb,al*E*.3183,vA.a),1.); }` });
  mat.map = tex.trees;                                                   // three copies .map and .alphaTest from here onto the shadow material
  const dep = new THREE.MeshDepthMaterial({ map: tex.trees, alphaTest: .45, side: THREE.DoubleSide });
  dep.onBeforeCompile = s => { Object.assign(s.uniforms, { uS: U.uS, hull: uni.hull, tile: uni.tile, fade: uni.fade }); s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nuniform vec3 uS; ${head}`).replace('#include <uv_vertex>', '').replace('#include <begin_vertex>', `${bill('vec2 td=normalize(uS.xz);')} vMapUv=tu; vec3 transformed=wp;`).replace('#include <project_vertex>', 'vec4 mvPosition=viewMatrix*vec4(transformed,1.); gl_Position=projectionMatrix*mvPosition;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + inside).replace('#include <map_fragment>', 'diffuseColor.a=texture2D(map,vMapUv,1.).a*inside(vMapUv);'); };                                  // one step coarser: a soft shadow does not show it, and it is much cheaper
  const strip = new THREE.BufferGeometry(); { const p = [], ix = []; for (let r = 0; r < 6; r++) p.push(-1, r, 0, 1, r, 0); for (let r = 0; r < 5; r++) { const a = r * 2; ix.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } strip.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); strip.setIndex(ix); }

  const chunks = []; for (const [map, reach] of [[tall, 0], [low, 170]]) for (const list of map.values()) {
    list.sort((a, b) => b[8] - a[8]); const m = list.length, a = new Float32Array(m * 4), b = new Float32Array(m * 4), c = new Float32Array(m * 2), bx = new THREE.Box3(); list.forEach((q, i) => { a.set(q.slice(0, 4), i * 4); b.set(q.slice(4, 8), i * 4); c.set(q.slice(8, 10), i * 2); bx.expandByPoint(P.set(q[0], q[1], q[2])); bx.expandByPoint(P.set(q[0], q[1] + q[3], q[2])); });
    const g = new THREE.InstancedBufferGeometry(); g.index = strip.index; g.setAttribute('position', strip.attributes.position); g.setAttribute('aPos', new THREE.InstancedBufferAttribute(a, 4)); g.setAttribute('aVar', new THREE.InstancedBufferAttribute(b, 4)); g.setAttribute('aMore', new THREE.InstancedBufferAttribute(c, 2)); g.instanceCount = m; g.boundingSphere = bx.getBoundingSphere(new THREE.Sphere()); g.boundingSphere.radius += 5;
    const me = new THREE.Mesh(g, mat), half = list.findIndex(q => q[8] < .5); me.castShadow = !reach; me.customDepthMaterial = dep; me.matrixAutoUpdate = false; me.onBeforeRender = () => { if (uni.fade.value.y !== reach) { uni.fade.value.y = reach; mat.uniformsNeedUpdate = true; } }; scene.add(me); chunks.push({ me, g, m, half: half < 0 ? m : half, reach, c: g.boundingSphere.center, r: g.boundingSphere.radius });
  }
  return { count: n, update(cam) { for (const k of chunks) { const d = k.c.distanceTo(cam.position) - k.r; if (k.reach) k.me.visible = d < k.reach; else k.g.instanceCount = d > 620 ? k.half : k.m; } } };
}

export function scatterRocks(scene, T, G, gltf, rockTex, { rnd, taken }) {
  const NAMES = ['rock_face_01', 'boulder_01', 'namaqualand_cliff_02'], TINT = { rock_face_01: [.62, .66, .62], boulder_01: [.66, .70, .68], namaqualand_cliff_02: [.50, .52, .50] }, geo = {}, list = Object.fromEntries(NAMES.map(n => [n, []])); gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse(m => { if (m.isMesh) { const g = m.geometry.clone().applyMatrix4(m.matrixWorld); geo[m.name] = g; g.computeBoundingSphere(); } });
  const P = new V3(), o = {}, q = new THREE.Quaternion(), e = new THREE.Euler(), put = (n, x, y, z, yaw, s, tilt = 0) => list[n].push(new THREE.Matrix4().compose(new V3(x, y, z), q.setFromEuler(e.set(tilt, yaw, 0)), new V3(s, s * (.85 + rnd() * .4), s))), L = T.len;
  for (let s = 0; s < L; s += 7) {
    const k = Math.floor(s / T.ds) % T.n, w = T.halfAt(s), yaw = Math.atan2(T.tx[k], T.tz[k]) + Math.PI / 2, br = T.bridgeW(s) > .02, gal = T.galleryW(s) > 0; if (br) continue;
    if (!gal && rnd() < .8) { const a = 6 + rnd() * 8; T.point(s, w + a, P); const h = T.terrain(P.x, P.z, o).h; T.point(s, w + a + 3, P); const st = (T.terrain(P.x, P.z, o).h - h) / 3; T.point(s, w + a, P); if (st > .85) { const c = rnd() < .45, n = c ? 'namaqualand_cliff_02' : 'rock_face_01'; put(n, P.x + T.rx[k] * (c ? 3 : 1.6), h - (c ? 2.2 : 1.8), P.z + T.rz[k] * (c ? 3 : 1.6), yaw + (rnd() - .5) * .5, (c ? .8 : 1.7) * (1 + rnd() * .5)); } }
    if (rnd() < .5 && !gal) { const d = (rnd() < .3 ? 1 : -1) * (w + 4.8 + rnd() * 14); T.point(s, d, P); const h = T.terrain(P.x, P.z, o).h; if (h > 1 && !taken(P.x, P.z, 2) && G.slope(P.x, P.z) < .8) put('boulder_01', P.x, h - .35, P.z, rnd() * 6.3, .4 + rnd() ** 3 * 2.2); }
    for (let i = 0; i < 2; i++) { const d = -(w + 14 + rnd() * 110); T.point(s, d, P); const h = T.terrain(P.x, P.z, o).h; if (h < 2.5 && h > -6.5 && !taken(P.x, P.z, 4)) put('boulder_01', P.x, h - .8, P.z, rnd() * 6.3, 1.6 + rnd() * 4.4); }
  }
  const sets = NAMES.map(n => { const mat = tune(new THREE.MeshLambertMaterial({ map: rockTex[n + '_dif'], normalMap: rockTex[n + '_nor'] }), { edit: s => { s.fragmentShader = s.fragmentShader.replace('#include <lights_lambert_fragment>', `float moss=smoothstep(.35,.85,inverseTransformDirection(normal,viewMatrix).y+(diffuseColor.g-.15)*1.2)*smoothstep(1.5,5.,vW.y); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.055,.085,.022)*(.6+3.*diffuseColor.g),moss*.8);\n#include <lights_lambert_fragment>`); } }); mat.color.setRGB(...TINT[n]);
    const make = (g, shadow) => { const m = new THREE.InstancedMesh(g, mat, list[n].length); m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.count = 0; m.frustumCulled = false; m.castShadow = shadow; m.receiveShadow = true; m.matrixAutoUpdate = false; scene.add(m); return m; };
    return { near: make(geo[n], true), far: make(geo[n + '_far'], false), items: list[n].map(m => ({ m, b: geo[n].boundingSphere.clone().applyMatrix4(m) })) }; });
  const fr = new THREE.Frustum(), vp = new THREE.Matrix4();
  // Full scans only within 70 m, which also covers everything the shadow map can see; the light ones up to 700 m, after that they are lost in the mist.
  return { update(cam) { fr.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    for (const { near, far, items } of sets) { near.count = far.count = 0; for (const { m, b } of items) { const d = b.center.distanceTo(cam.position) - b.radius; if (d < 70) near.setMatrixAt(near.count++, m); else if (d < 700 && fr.intersectsSphere(b)) far.setMatrixAt(far.count++, m); } for (const x of [near, far]) { x.visible = x.count > 0; x.instanceMatrix.clearUpdateRanges(); x.instanceMatrix.addUpdateRange(0, x.count * 16); x.instanceMatrix.needsUpdate = true; } } } };
}
