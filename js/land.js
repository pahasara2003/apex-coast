// Ground, verges, sea and the far shore.
import * as THREE from '../vendor/three.module.min.js';
import { clamp, lerp, smooth, noise, ridged, fbm } from './track.js';
import { U, VERT, FRAG, tune } from './light.js';
const { Vector3: V3, BufferGeometry, BufferAttribute, Mesh } = THREE, F32 = (a, n) => new BufferAttribute(a instanceof Float32Array ? a : new Float32Array(a), n);
const CELL = 6.4, BX = 15, BZ = 9, B = 40;                               // metres per cell, blocks, cells per block

// Which field a point is in, and how far it is from the hedge around it (m)
export function field(x, z) { const u = (x * .94 + z * .34) / 128 + noise(x / 210, z / 210) * .7, v = (z * .94 - x * .34) / 92 + noise(x / 190 + 7, z / 190) * .7, a = Math.floor(u), b = Math.floor(v); return { u: u * 128, v: v * 92, r: Math.abs(Math.sin(a * 12.9898 + b * 78.233) * 43758.5453) % 1, edge: Math.min(Math.min(u - a, 1 - u + a) * 128, Math.min(v - b, 1 - v + b) * 92) }; }

export function heights(T) {                                             // the island sampled on a grid: true height, height drawn (lower beside the road, where the fine verges take over), distance past the road edge, lap distance
  const NX = BX * B + 1, NZ = BZ * B + 1, x0 = T.area.x0, z0 = T.area.z0, n = NX * NZ, H = new Float32Array(n), Low = new Float32Array(n), D = new Float32Array(n), S = new Float32Array(n), Farm = new Float32Array(n), o = {};
  for (let j = 0; j < NZ; j++) for (let i = 0; i < NX; i++) { const k = j * NX + i, x = x0 + i * CELL, z = z0 + j * CELL; T.terrain(x, z, o); H[k] = o.h; D[k] = o.a; S[k] = o.s; Farm[k] = T.farm(x, z); Low[k] = T.bridgeW(o.s) > .55 ? o.h : (o.a < 9 ? Math.min(o.h, o.base) : o.h) - 2.4 * (1 - smooth(12, 18, o.a)); }
  const at = (A, x, z) => { const u = clamp((x - x0) / CELL, 0, NX - 1.001), v = clamp((z - z0) / CELL, 0, NZ - 1.001), i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * NX + i; return lerp(lerp(A[k], A[k + 1], a), lerp(A[k + NX], A[k + NX + 1], a), b); };
  const hAt = (x, z) => at(H, x, z);
  return { H, Low, D, S, Farm, NX, NZ, cell: CELL, x0, z0, x1: x0 + BX * B * CELL, z1: z0 + BZ * B * CELL, at, hAt, dist: (x, z) => at(D, x, z), slope: (x, z) => Math.hypot(hAt(x + 3, z) - hAt(x - 3, z), hAt(x, z + 3) - hAt(x, z - 3)) / 6 };
}

export function buildLand(scene, T, G, tex, lampAt) {
  const { NX, NZ, H, Low, D, Farm, x0, z0, x1, z1 } = G; U.uAr.value.set(x0 - CELL / 2, z0 - CELL / 2, 1 / (NX * CELL), 1 / (NZ * CELL));

  // Ground tint painted from above: fields, yards, and the shade under every tree and house. 50% grey = leave as it is.
  const W = 2048, K = W / (NX * CELL), Hh = Math.round(NZ * CELL * K), cv = Object.assign(document.createElement('canvas'), { width: W, height: Hh }), c2 = cv.getContext('2d'); c2.fillStyle = 'rgb(128,128,128)'; c2.fillRect(0, 0, W, Hh);
  const px = x => (x - x0 + CELL / 2) * K, pz = z => (z - z0 + CELL / 2) * K, ix = Math.floor(px(1620)), im = c2.getImageData(ix, 0, W - ix, Hh), CROP = [[112, 128, 100], [176, 164, 128], [122, 138, 98], [132, 112, 104], [150, 154, 112], [100, 120, 92]];
  for (let j = 0; j < Hh; j++) for (let i = ix; i < W; i++) {            // farmland: patchwork fields with mowing stripes and hedge lines
    const x = i / K + x0, z = j / K + z0, f = G.at(Farm, x, z); if (f < .3) continue; const q0 = field(x, z), C = CROP[Math.floor(q0.r * 6)], hedge = smooth(3.5, 1.2, q0.edge), st = (q0.r * 10 % 1 > .5 ? q0.v : q0.u) % 14 < 7 ? 1.06 : .95, w = smooth(.3, .6, f);
    for (let c = 0; c < 3; c++) { const q = (j * (W - ix) + i - ix) * 4 + c; im.data[q] = lerp(128, C[c] * st * (1 - .5 * hedge), w); }
  }
  c2.putImageData(im, ix, 0); const blot = (rgb, a) => { const s = Object.assign(document.createElement('canvas'), { width: 32, height: 32 }), g = s.getContext('2d'), q = g.createRadialGradient(16, 16, 1, 16, 16, 16); q.addColorStop(0, `rgba(${rgb},${a})`); q.addColorStop(1, `rgba(${rgb},0)`); g.fillStyle = q; g.fillRect(0, 0, 32, 32); return s; }, dark = blot('10,14,12', .5), yard = blot('150,142,130', 1);
  const shade = (x, z, r) => c2.drawImage(dark, px(x) - r * K, pz(z) - r * K, 2 * r * K, 2 * r * K), gravel = (x, z, r) => { for (let i = 0; i < 3; i++) c2.drawImage(yard, px(x) - r * K, pz(z) - r * K, 2 * r * K, 2 * r * K); };
  const tintT = new THREE.CanvasTexture(cv); tintT.flipY = false; tintT.anisotropy = 2;

  const mat = tune(new THREE.MeshLambertMaterial({ vertexColors: true }), { baked: true, edit: s => {
    Object.assign(s.uniforms, { tL: { value: tex.floor }, tLn: { value: tex.floorN }, tG: { value: tex.grass }, tR: { value: tex.rock }, tRn: { value: tex.rockN }, tZ: { value: tex.noise }, tM: { value: tintT } });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec2 aF; varying vec2 vF; varying vec3 vN;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvF=aF; vN=normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vF; varying vec3 vN; uniform sampler2D tL,tLn,tG,tR,tRn,tZ,tM; vec3 gN;')
      .replace('#include <map_fragment>', `vec3 wn=normalize(vN); float dist=length(vViewPosition), nf=1.-smoothstep(60.,260.,dist);
      vec3 nz=texture2D(tZ,vW.xz/330.).rgb, tint=texture2D(tM,(vW.xz-uAr.xy)*uAr.zw).rgb*2.;
      vec3 fl=texture2D(tL,vW.xz/6.3).rgb, gr=texture2D(tG,vW.xz/17.).rgb; float open=clamp(vF.x*1.5-.2+smoothstep(.56,.70,nz.g)*.7,0.,1.);
      vec3 soil=mix(fl*(.62+.7*nz.r),gr*(.75+.5*nz.r)*vec3(.88,1.02,1.25),open)*tint;
      vec2 a2=abs(wn.xz), uA=vec2(vW.x,vW.y)/13., uB=vec2(vW.z,vW.y)/13., aX=dFdx(uA),aY=dFdy(uA),bX=dFdx(uB),bY=dFdy(uB); float side=smoothstep(.4,.6,a2.x/(a2.x+a2.y+1e-4)), steep=1.-wn.y;
      float rf=smoothstep(.20,.34,steep+(nz.b-.5)*.22)*(1.-.0*vF.x); rf=max(rf,1.-smoothstep(1.2,4.2,vW.y+nz.r*4.)); rf=max(rf,smoothstep(190.,300.,vW.y+(nz.g-.5)*160.)*.8); float gv=vF.y;
      vec3 n1=(texture2D(tLn,vW.xz/6.3).xyz*2.-1.)*nf; gN=normalize(wn+vec3(n1.x,0.,-n1.y)*.75*(1.-open*.6)); vec3 c=soil;
      if(rf+gv>.01){ vec2 uv=mix(uA,uB,side); vec3 rA=textureGrad(tR,uA,aX,aY).rgb, rB=textureGrad(tR,uB,bX,bY).rgb, rk=mix(mix(rA,rB,side),texture2D(tR,vec2(uv.x*.8-uv.y*.6,uv.x*.6+uv.y*.8)*.23).rgb*1.05,smoothstep(50.,260.,dist)*.8)*(.62+.6*nz.b)*(.55+.9*texture2D(tZ,mix(uA,uB,side)/4.7).g); vec3 rN=mix(textureGrad(tRn,uA,aX,aY).xyz,textureGrad(tRn,uB,bX,bY).xyz,side)*2.-1.; rN*=nf*.8+.2;
        gN=normalize(mix(gN,normalize(wn+mix(vec3(rN.x,rN.y,0.),vec3(0.,rN.y,rN.x),side)*.9),rf)); c=mix(c,rk,rf); vec3 pg=textureGrad(tR,vW.xz/3.1,dFdx(vW.xz)/3.1,dFdy(vW.xz)/3.1).ggg*vec3(1.02,1.,.95); c=mix(c,pg,gv); }
      float snow=smoothstep(-.4,.6,(vW.y-265.+(nz.g-.5)*150.)/40.)*smoothstep(.52,.80,wn.y+(nz.r-.5)*.25); c=mix(c,vec3(.80,.84,.90),snow); c*=mix(.42,1.,smoothstep(.2,2.6,vW.y+nz.r)); diffuseColor.rgb=c;`)
      .replace('#include <normal_fragment_maps>', 'normal=normalize((viewMatrix*vec4(gN,0.)).xyz);');
  } });

  // Drawn after the rest (renderOrder .5): this is the dearest surface, and by then much of it is covered
  // Blocks with three levels of detail; a skirt hides the seam where two levels meet
  // Big far-away triangles would cut across the road, so near it each coarser level sits at the lowest height around
  const under = [1, 2, 4].map(st => { if (st === 1) return Low; const a = Low.slice(); for (let j = 0; j < NZ; j++) for (let i = 0; i < NX; i++) { const k = j * NX + i; if (D[k] > 14 + st * CELL * 1.5) continue; let m = Low[k]; for (let y = Math.max(0, j - st); y <= Math.min(NZ - 1, j + st); y++) for (let x = Math.max(0, i - st); x <= Math.min(NX - 1, i + st); x++) m = Math.min(m, Low[y * NX + x]); a[k] = m - st * .4; } return a; });
  const blocks = [], N1 = B + 1, idx = [1, 2, 4].map(st => { const ix = []; for (let j = 0; j < B; j += st) for (let i = 0; i < B; i += st) { const a = j * N1 + i, b = a + st, c = a + st * N1, d = c + st; ix.push(a, c, b, b, c, d); }
    for (let e = 0; e < 4; e++) for (let i = 0; i < B; i += st) { const at = q => e === 0 ? q : e === 1 ? B * N1 + q : e === 2 ? q * N1 : q * N1 + B, s = N1 * N1 + e * N1, a = at(i), b = at(i + st), c = s + i, d = s + i + st; e === 0 || e === 3 ? ix.push(a, b, c, b, d, c) : ix.push(a, c, b, b, c, d); } return new BufferAttribute(new Uint16Array(ix), 1); });
  for (let bj = 0; bj < BZ; bj++) for (let bi = 0; bi < BX; bi++) {
    const ps = [[], [], []], nr = [], c = [], f = []; let top = -99, low = 999;
    const put = (i, j, dy) => { const k = j * NX + i, x = x0 + i * CELL, z = z0 + j * CELL, l = H[k - (i ? 1 : 0)], r = H[k + (i < NX - 1 ? 1 : 0)], u = H[k - (j ? NX : 0)], d = H[k + (j < NZ - 1 ? NX : 0)], nx = (l - r) / (2 * CELL), nz = (u - d) / (2 * CELL), m = 1 / Math.hypot(nx, 1, nz); ps.forEach((p, q) => p.push(x, under[q][k] - dy, z)); nr.push(nx * m, m, nz * m);
      c.push(clamp(1 - ((l + r + u + d) / 4 - H[k]) * .14, .5, 1.05), 0, D[k] < 40 ? lampAt(x, H[k], z) : 0); f.push(Farm[k], 0); top = Math.max(top, Low[k]); low = Math.min(low, Low[k]); };
    for (let j = 0; j <= B; j++) for (let i = 0; i <= B; i++) put(bi * B + i, bj * B + j, 0);
    for (let e = 0; e < 4; e++) for (let i = 0; i <= B; i++) put(bi * B + (e < 2 ? i : e === 2 ? 0 : B), bj * B + (e === 0 ? 0 : e === 1 ? B : i), 9);
    if (top < -4) continue; const at = { normal: F32(nr, 3), color: F32(c, 3), aF: F32(f, 2) }, mid = new V3(x0 + (bi + .5) * B * CELL, (top + low) / 2, z0 + (bj + .5) * B * CELL), sph = new THREE.Sphere(mid, Math.hypot(B * CELL * .71, (top - low) / 2 + 9));
    const lods = idx.map((ix, q) => { const g = new BufferGeometry(); Object.assign(g.attributes, at, { position: F32(ps[q], 3) }); g.setIndex(ix); g.boundingSphere = sph; return g; }), m = new Mesh(lods[2], mat); m.receiveShadow = true; m.renderOrder = .5; m.matrixAutoUpdate = false; m.userData.lods = lods; scene.add(m); blocks.push({ m, lods, mid });
  }

  // Verges: fine strips that join the road edge to the coarse ground
  const off = [0, .8, 2.2, 3.5, 5.5, 8.5, 12.5, 17, 21.5], P = new V3(), o = {}, per = Math.ceil(T.n / 36);
  for (const side of [-1, 1]) for (let a = 0; a < T.n; a += per) {
    const b = Math.min(T.n, a + per), p = [], c = [], f = [], ix = [], w = off.length;
    for (let i = a; i <= b; i++) { const s = i * T.ds, hw = T.halfAt(s), br = T.bridgeW(s), gw = T.galleryW(s); for (let q = 0; q < w; q++) { T.point(s, (hw + off[q]) * side, P); let h = P.y - off[q] * .03; if (off[q] > 3 || (br > 0 && q)) { const t = T.terrain(P.x, P.z, o).h; h = off[q] > 3 ? t + (off[q] < 4 ? .1 : 0) : lerp(h, t, smooth(0, .5, br)); } if (q === w - 1) h -= .9; if (!q) h += .005;
      p.push(P.x, h, P.z); c.push((q < 2 ? .85 : 1) * (1 - .45 * gw), side > 0 && q < 4 ? gw * .5 : 0, lampAt(P.x, h, P.z)); f.push(T.farm(P.x, P.z), 1 - smooth(1.4, 4.4, off[q])); } }
    for (let i = 0; i < b - a; i++) { if (T.bridgeW((a + i) * T.ds) > .6) continue; for (let e = 0; e < w - 1; e++) { const k = i * w + e; side < 0 ? ix.push(k, k + w, k + 1, k + 1, k + w, k + w + 1) : ix.push(k, k + 1, k + w, k + 1, k + w + 1, k + w); } }
    if (!ix.length) continue; const g = new BufferGeometry(); g.setAttribute('position', F32(p, 3)); g.setAttribute('color', F32(c, 3)); g.setAttribute('aF', F32(f, 2)); g.setIndex(ix); g.computeVertexNormals(); const m = new Mesh(g, mat); m.receiveShadow = true; m.renderOrder = .5; m.matrixAutoUpdate = false; scene.add(m);
  }

  // Mountains across the water, mostly mist
  const far = tune(new THREE.MeshLambertMaterial({ vertexColors: true }), { edit: s => { s.fragmentShader = s.fragmentShader.replace('gl_FragColor.rgb=mist(gl_FragColor.rgb,vW);', 'gl_FragColor.rgb=mix(gl_FragColor.rgb,haze(vW-cameraPosition),mix(1.,.66,smoothstep(0.,170.,vW.y)));'); } });
  for (const [a, r, w, h, q] of [[.3, 4700, 4200, 600, 1], [1.5, 4300, 3800, 430, 7], [2.7, 4900, 4600, 700, 13], [3.8, 4300, 3600, 520, 21], [5.1, 4900, 4600, 640, 33]]) { const g = new THREE.PlaneGeometry(w, w * .42, 150, 48).rotateX(-Math.PI / 2), p = g.attributes.position, c = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), e = 1 - Math.hypot(x / w * 2, z / w * 4.76), y = e > 0 ? h * smooth(0, .85, e) * (.18 + 1.25 * ridged(x / 900 + q, z / 900) ** 1.7) - 6 : -20, sn = smooth(h * .56, h * .74, y + (fbm(x / 60, z / 60, 3) - .45) * h * .35) * .75; p.setY(i, y); c.set([lerp(.030, .42, sn), lerp(.045, .46, sn), lerp(.045, .54, sn)], i * 3); } g.setAttribute('color', F32(c, 3)); g.computeVertexNormals(); const m = new Mesh(g, far); m.position.set(950 + Math.cos(a) * r, 0, 100 + Math.sin(a) * r); m.rotation.y = -a + Math.PI / 2; m.matrixAutoUpdate = false; m.updateMatrix(); scene.add(m); }

  // Sea: one sky lookup for the reflection, the ground grid for depth, so surf follows the shore
  const sea = new THREE.ShaderMaterial({ uniforms: { ...U, wn: { value: tex.water }, tZ: { value: tex.noise }, tSky: { value: null }, k: { value: null } }, vertexShader: `${VERT} void main(){ vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; vSun=1.; gl_Position=projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `${FRAG} uniform sampler2D wn,tZ,tSky,tSh; uniform vec2 k; uniform float uSw;
    void main(){ vec2 p=vW.xz; vec3 E=cameraPosition-vW; float dist=length(E),near=exp(-dist/230.),t=uT; vec3 V=E/dist;
      vec3 a=texture2D(wn,p/38.+vec2(t*.021,t*.013)).xyz*2.-1., b=texture2D(wn,p.yx/91.+vec2(-t*.012,t*.016)).xyz*2.-1., c=texture2D(wn,p/9.3+vec2(t*.05,-t*.04)).xyz*2.-1.;
      vec3 N=normalize(vec3((a.xy*.6+b.xy*.8+c.xy*.4*near)*mix(.16,.62,near),1.)).xzy; vec2 g=texture2D(tSh,(p-uAr.xy)*uAr.zw).rg; float lit=smoothstep(-.3*uSw,uSw,-g.r),depth=-g.g;
      vec3 R=reflect(-V,N); R.y=abs(R.y); vec2 uv=vec2(atan(R.z,R.x)/6.2831853+.5,1.-(.5-asin(R.y)/3.14159265)/k.y); vec3 sky=mix(haze(R),textureLod(tSky,uv,mix(5.,3.,near)).rgb*k.x,smoothstep(0.,.16,R.y));
      float fr=.02+.98*pow(1.-max(dot(N,V),0.),5.); vec3 body=mix(vec3(.013,.024,.027),vec3(.045,.078,.068),exp(-max(depth,0.)*.3))*(uUp+uSE*lit*uS.y)*.55; vec3 h=normalize(V+uS); float sp=pow(max(dot(N,h),0.),mix(70.,190.,near));
      float swell=sin(depth*1.25+t*.9+a.x*2.5)*.5+.5, br=texture2D(tZ,p/23.+a.xy*.05+vec2(t*.006)).r*.6+texture2D(tZ,p/6.1-b.xy*.05).g*.5, foam=clamp(smoothstep(3.6,.2,depth)*smoothstep(.44,.72,br*.75+swell*.32)+smoothstep(.8,-.2,depth)*.45,0.,1.);
      vec3 col=mix(body,sky,fr)+uSE*lit*sp*mix(.8,1.1,near); col=mix(col,vec3(.62,.66,.66)*(uUp+uSE*lit*uS.y)/3.14159,foam); gl_FragColor=vec4(mist(col,vW),1.); }` });
  const sg = new THREE.RingGeometry(.1, 7000, 72, 14); { const p = sg.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), r = Math.hypot(x, y), q = (r / 7000) ** 1.6; p.setXY(i, x * q, y * q); } } sg.rotateX(-Math.PI / 2);
  const seaM = new Mesh(sg, sea); seaM.frustumCulled = false; seaM.renderOrder = 9; scene.add(seaM);

  return { shade, gravel, finish() { tintT.needsUpdate = true; }, setSky(sky) { sea.uniforms.tSky.value = sky.t.value; sea.uniforms.k.value = sky.k.value; }, update(cam) { seaM.position.set(cam.position.x, 0, cam.position.z); for (const { m, lods, mid } of blocks) { const d = mid.distanceTo(cam.position); m.geometry = lods[d < 330 ? 0 : d < 760 ? 1 : 2]; } } };
}
