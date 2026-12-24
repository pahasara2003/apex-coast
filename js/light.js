// Time of day: sky, sun or moon, mist, lamps. tune() gives every material the same mist, hill shadow, baked lamp light and headlight beam.
import * as THREE from '../vendor/three.module.min.js';
import { HDRLoader } from '../vendor/jsm/loaders/HDRLoader.js';
const { Vector3: V3, Vector4, Color, ShaderChunk } = THREE, v = x => ({ value: x });

export const U = { uS: v(new V3(0, 1, 0)), uSE: v(new V3), uF: v(new V3), uGl: v(new V3), uFd: v(new THREE.Vector2), uUp: v(new V3), uDn: v(new V3), uSd: v(new V3), uNight: v(0), uLamp: v(new V3(5.2, 3.5, 1.9)),
  uHP: v(new V3), uHD: v(new V3(0, 0, 1)), uHR: v(new V3(1, 0, 0)), uHU: v(new V3(0, 1, 0)), uHC: v(new V3), uHI: v(0), tSh: v(null), uAr: v(new Vector4), uSw: v(1), uT: v(0),
  uLP: v(new V3), uLD: v(new V3(0, 0, 1)), uLI: v(0), uPx: v(700), tFar: v(null) };                                                                   // lighthouse: lens, beam direction, strength; picture height in pixels

export const VERT = `varying vec3 vW; varying float vSun; uniform sampler2D tSh; uniform vec4 uAr; uniform float uSw,uT;
float sunAt(vec3 p){ return smoothstep(-.3*uSw,uSw,p.y-texture2D(tSh,(p.xz-uAr.xy)*uAr.zw).r); }
`;
export const AIR = `vec3 haze(vec3 dir){ float g=max(0.,dot(normalize(dir.xz),normalize(uS.xz))); g*=g; return uF+uGl*g*g*(.35+.65*g); }
float clear(vec3 p){ float o=uFd.x*distance(p,cameraPosition)*.5*(exp(-max(cameraPosition.y,0.)*uFd.y)+exp(-max(p.y,0.)*uFd.y)); return exp(-o*sqrt(o+.01)); }
`;
export const FRAG = `varying vec3 vW; varying float vSun; uniform vec3 uS,uSE,uF,uGl,uUp,uDn,uSd,uLamp,uHP,uHD,uHR,uHU,uHC; uniform vec2 uFd; uniform vec4 uAr; uniform float uNight,uHI,uT;
vec3 amb(vec3 n){ return mix(uDn,uUp,n.y*.5+.5)+uSd*max(0.,dot(n.xz,uS.xz)+.25); }
${AIR}vec3 mist(vec3 c,vec3 p){ return mix(haze(p-cameraPosition),c,clear(p)); }
vec3 beam(vec3 p,vec3 n){ if(uHI<=0.) return vec3(0.); vec3 l=p-uHP; float z=dot(l,uHD); if(z<.2||z>170.) return vec3(0.); float x=dot(l,uHR)/z,y=dot(l,uHU)/z;
  return uHC*uHI*exp(-x*x*6.)*smoothstep(.10,-.015,y)*smoothstep(-.75,-.10,y)*(.3+.7*max(0.,dot(n,-normalize(l))))/(1.+z*z*.0011); }
`;
const BEGIN = ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', 'getDirectionalLightInfo( directionalLight, directLight ); directLight.color*=vSun;');
const need = (s, a, b) => { if (!s.includes(a)) throw new Error('shader piece missing: ' + a); return s.replace(a, b); };

// o.baked: vertex colour is [sky seen, always-on lamps, street lamps]. o.lamps: another source for the two lamp terms. o.edit: more shader changes.
export function tune(mat, o = {}) {
  mat.fog = false; const lamps = o.lamps || (o.baked ? 'vColor.g,vColor.b' : '0.,0.'), key = [o.baked, lamps, o.edit, mat.isMeshLambertMaterial].join('|');
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, U); s.vertexShader = need(need(s.vertexShader, '#include <common>', '#include <common>\n' + VERT), '#include <project_vertex>', `#include <project_vertex>
      vec4 wq=vec4(transformed,1.);
      #ifdef USE_INSTANCING
      wq=instanceMatrix*wq;
      #endif
      vW=(modelMatrix*wq).xyz; vSun=sunAt(vW);`);
    let f = need(s.fragmentShader, '#include <common>', '#include <common>\n' + FRAG);
    f = need(f, '#include <lights_fragment_begin>', mat.isMeshLambertMaterial ? need(BEGIN, 'getAmbientLightIrradiance( ambientLightColor )', 'amb(inverseTransformDirection(normal,viewMatrix))') : BEGIN);
    f = need(f, '#include <lights_fragment_end>', `{ vec2 lm=vec2(${lamps}); irradiance+=uLamp*(lm.x*(1.+.7*uNight)+lm.y*uNight)+beam(vW,inverseTransformDirection(normal,viewMatrix)); }\n#include <lights_fragment_end>`);
    if (o.baked) f = need(f, '#include <color_fragment>', 'diffuseColor.rgb*=vColor.r;');
    s.fragmentShader = need(f, '#include <fog_fragment>', 'gl_FragColor.rgb=mist(gl_FragColor.rgb,vW);'); o.edit?.(s);
  };
  mat.customProgramCacheKey = () => key; return mat;
}

// Per time: gain of the final picture, mist [density, fade with height], sky and glow strength, headlight strength
const LOOK = {
  day: { gain: [1.42, 1.46, 1.52], mist: [.00150, .0050], fog: [1.02, 1.04, 1.06], glow: [.16, .155, .14], up: 1.15, side: .28, lamps: 0, beam: 0, stars: 0 },
  golden: { gain: [1.62, 1.55, 1.50], mist: [.00125, .0052], fog: [1.45, 1.36, 1.35], glow: [1.05, .56, .20], up: 1.25, side: .55, lamps: .35, beam: 2.2, stars: 0 },
  night: { gain: [3.3, 3.4, 3.7], mist: [.0014, .0052], fog: [.62, .72, .95], glow: [.012, .016, .022], up: 1.0, side: .1, lamps: 1, beam: 20, stars: 1 } };

// three.js turns its shadow samples by a random angle per pixel; after sharpening that shows as dots on smooth paint, so use one angle
THREE.ShaderChunk.shadowmap_pars_fragment = THREE.ShaderChunk.shadowmap_pars_fragment.replaceAll('interleavedGradientNoise( gl_FragCoord.xy ) * PI2', '.6')
  .replaceAll('return mix( 1.0, shadow, shadowIntensity );', 'return mix( farSh, shadow, shadowIntensity * ( 1.0 - smoothstep( .68, .97, length( shadowCoord.xy * 2.0 - 1.0 ) ) ) * ( 1.0 - smoothstep( 34.0, 62.0, 1.0 / gl_FragCoord.w ) ) );')
  .replace('#if NUM_SPOT_LIGHT_COORDS > 0', 'float farSh = 1.0;\n#if NUM_SPOT_LIGHT_COORDS > 0');                                    // live shadows end where the map ends, or where one pixel spans metres of leaf shadow and sparkles; the road goes on with the ones from bake()

const REACH = 44, TEXELS = 1152;                                                                                  // half width of the shadow map in metres, and its size
export class Light {
  constructor(scene, renderer, info) {
    this.scene = scene; this.r = renderer; this.info = info; this.sets = {}; this.gain = new V3(1, 1, 1); this.at = new V3();
    const l = this.sun = new THREE.DirectionalLight(0xffffff, 1); l.castShadow = true; l.shadow.mapSize.set(TEXELS, TEXELS); Object.assign(l.shadow.camera, { left: -REACH, right: REACH, top: REACH, bottom: -REACH, near: 1, far: 460 }); l.shadow.normalBias = .05; l.shadow.bias = -.0004; l.shadow.radius = 2.2; scene.add(l, l.target);
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { ...U, t: v(null), k: v(new THREE.Vector2(1, 1)), disc: v(0) },
      vertexShader: 'varying vec3 d; varying vec3 vW; varying float vSun; void main(){ d=position; vW=position; vSun=1.; vec4 p=projectionMatrix*mat4(mat3(modelViewMatrix))*vec4(position*100.,1.); gl_Position=p.xyww; gl_Position.z*=.999999; }',
      fragmentShader: `varying vec3 d; uniform sampler2D t; uniform vec2 k; uniform float disc; ${FRAG}
        void main(){ vec3 n=normalize(d); vec2 uv=vec2(atan(n.z,n.x)/6.2831853+.5, 1.-(.5-asin(n.y)/3.14159265)/k.y); vec3 c=textureLod(t,uv,0.).rgb*k.x; float s=max(dot(n,uS),0.);
        c+=disc*vec3(1.,.93,.82)*(smoothstep(.99985,.99996,s)*40.+pow(s,900.)*1.2); gl_FragColor=vec4(mix(haze(n),c,smoothstep(-.004,.10,n.y)),1.); }` }));
    this.sky.frustumCulled = false; this.sky.renderOrder = 10; scene.add(this.sky);                            // after everything solid, so covered sky costs nothing
  }
  async load(name) {                                                                                           // each sky is fetched the first time it is chosen
    if (this.sets[name]) return; const [sky, env] = await Promise.all([new THREE.TextureLoader().loadAsync(`assets/sky_${name}.jpg`), new HDRLoader().loadAsync(`assets/env_${name}.hdr`)]);
    Object.assign(sky, { colorSpace: THREE.SRGBColorSpace, wrapS: THREE.RepeatWrapping, generateMipmaps: true, anisotropy: 1 }); env.mapping = THREE.EquirectangularReflectionMapping; const pm = new THREE.PMREMGenerator(this.r), map = pm.fromEquirectangular(env).texture; pm.dispose(); env.dispose(); this.sets[name] = { sky, map };
  }
  // Red: the height above each grid point where the sun starts to be seen over the hills: marched once, line by line, away from the sun. Green: the ground.
  shadowHeights(field) {
    const { H, NX, NZ, cell } = field, S = U.uS.value, flat = Math.hypot(S.x, S.z), sx = S.x / flat, sz = S.z / flat, alongX = Math.abs(sx) >= Math.abs(sz), M = alongX ? NX : NZ, W = alongX ? NZ : NX, dir = Math.sign(alongX ? sx : sz), side = (alongX ? sz / Math.abs(sx) : sx / Math.abs(sz)), drop = S.y / flat * cell / Math.abs(alongX ? sx : sz);
    const out = new Float32Array(NX * NZ).fill(-60), at = (m, w) => alongX ? w * NX + m : m * NX + w;
    for (let q = 1; q < M; q++) { const m = dir > 0 ? M - 1 - q : q, p = m + dir; for (let w = 0; w < W; w++) { const f = Math.min(W - 1.001, Math.max(0, w + side)), i = f | 0, t = f - i, a = at(p, i), b = at(p, i + 1); out[at(m, w)] = Math.max(H[a] * (1 - t) + H[b] * t, out[a] * (1 - t) + out[b] * t) - drop; } }
    const half = new Uint16Array(out.length * 2); for (let i = 0; i < out.length; i++) { half[i * 2] = THREE.DataUtils.toHalfFloat(out[i]); half[i * 2 + 1] = THREE.DataUtils.toHalfFloat(H[i]); }
    U.tSh.value?.dispose(); const t = new THREE.DataTexture(half, NX, NZ, THREE.RGFormat, THREE.HalfFloatType); t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; U.tSh.value = t; U.uSw.value = Math.max(.6, drop);
  }
  set(name, field) {
    const i = this.info[name], k = LOOK[name], el = i.elev * Math.PI / 180, az = (i.az - 180) * Math.PI / 180, S = U.uS.value.set(Math.cos(az) * Math.cos(el), Math.sin(el), Math.sin(az) * Math.cos(el)), E = Math.max(...i.E);
    this.name = name; this.sun.color.setRGB(...i.E.map(x => x / E)); this.sun.intensity = E; U.uSE.value.fromArray(i.E); this.scene.environment = this.sets[name].map; this.scene.environmentIntensity = this.up = k.up;
    const u = this.sky.material.uniforms; u.t.value = this.sets[name].sky; u.k.value.set(i.skyScale, i.skyV); u.disc.value = name === 'day' ? 1 : 0; this.gain.fromArray(k.gain);
    U.uF.value.fromArray(i.fog.map((x, c) => x * k.fog[c])); U.uGl.value.fromArray(k.glow); U.uFd.value.fromArray(k.mist); U.uUp.value.fromArray(i.sky.map(x => x * k.up)); U.uDn.value.fromArray(i.sky.map((x, c) => (x + i.E[c] * S.y) * [.10, .115, .075][c])); U.uSd.value.fromArray(i.glow.map(x => x * k.side)); U.uNight.value = k.lamps; this.beam = k.beam;
    this.scene.fog = new THREE.Fog(new Color(...U.uF.value.toArray()), 60, 900);                              // for the few things tune() does not touch, such as smoke
    this.lx = new V3().crossVectors(new V3(0, 1, 0), S).normalize(); this.ly = new V3().crossVectors(S, this.lx); this.shadowHeights(field);
  }
  // The sun's shadows on the whole road, worked out once per time of day into one long strip (along the road, across it). Its smaller copies are averages, so far shadows neither sparkle nor appear out of nothing.
  bake(T, follow) {
    const { r, scene, sun } = this, wide = 24, tile = 110, c = sun.shadow.camera, box = q => { Object.assign(c, { left: -q, right: q, top: q, bottom: -q }); c.updateProjectionMatrix(); };
    if (!this.strip) {
      const n = Math.ceil(T.len / 5), p = [], uv = [], nor = [], ix = [], P = new V3(); for (let i = 0; i <= n; i++) for (let q = 0; q < 5; q++) { const s = i / n * T.len, d = (q / 4 - .5) * wide; T.point(s, d, P); p.push(P.x, P.y + .04, P.z); uv.push(i / n, q / 4); nor.push(0, 1, 0); if (i < n && q < 4) { const k = i * 5 + q; ix.push(k, k + 5, k + 1, k + 1, k + 5, k + 6); } }
      const g = new THREE.BufferGeometry(); for (const [k, a, z] of [['position', p, 3], ['normal', nor, 3], ['uv', uv, 2]]) g.setAttribute(k, new THREE.Float32BufferAttribute(a, z)); g.setIndex(ix);
      const m = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, depthTest: false, depthWrite: false, fog: false }); m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <fog_vertex>', 'gl_Position=vec4(uv*2.-1.,0.,1.);'); s.fragmentShader = s.fragmentShader.replace('#include <shadowmap_pars_fragment>', '#include <shadowmap_pars_fragment>\n#include <shadowmask_pars_fragment>').replace('#include <opaque_fragment>', 'gl_FragColor=vec4(getShadowMask());'); };
      this.strip = Object.assign(new THREE.Mesh(g, m), { receiveShadow: true, frustumCulled: false, matrixAutoUpdate: false }); this.strip.n = n;
      this.far = new THREE.WebGLRenderTarget(Math.min(16384, r.capabilities.maxTextureSize), 64, { format: THREE.RedFormat, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, wrapS: THREE.RepeatWrapping, anisotropy: 8 }); U.tFar.value = this.far.texture;
    }
    const { strip, far, sky } = this, eye = new THREE.PerspectiveCamera(60, 1, 1, 500), out = new THREE.PerspectiveCamera(1, 1, 1, 2), at = new V3(), tiles = Math.ceil(T.len / tile), auto = r.autoClear; out.position.y = 1e6; out.updateMatrixWorld(); box(88); sky.visible = false; scene.add(strip); r.autoClear = false;
    for (let i = 0; i < tiles; i++) { T.point((i + .5) / tiles * T.len, 0, at); eye.position.copy(at).y += 2; follow(eye); this.aim(at, 2 * 88 / TEXELS); const a = Math.floor(i / tiles * strip.n), b = Math.floor((i + 1) / tiles * strip.n); strip.geometry.setDrawRange(a * 24, (b - a) * 24); r.setRenderTarget(far); r.render(scene, out); }
    r.setRenderTarget(null); r.autoClear = auto; scene.remove(strip); sky.visible = true; box(REACH);
  }
  aim(at, snap) {                                                                                               // whole-texel steps keep shadow edges from crawling
    const S = U.uS.value, { lx, ly, sun } = this, a = Math.round(at.dot(lx) / snap) * snap, b = Math.round(at.dot(ly) / snap) * snap;
    sun.target.position.set(0, 0, 0).addScaledVector(lx, a).addScaledVector(ly, b).addScaledVector(S, at.dot(S)); sun.position.copy(sun.target.position).addScaledVector(S, 230); sun.target.updateMatrixWorld(); sun.updateMatrixWorld();
  }
  update(time, cam) {
    const at = cam.getWorldDirection(this.at).setY(0).normalize().multiplyScalar(REACH * .7).add(cam.position);                              // ahead of the camera: shadows behind it are never seen
    U.uT.value = time; this.aim(at, 2 * REACH / TEXELS);
  }
}
