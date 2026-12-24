// Car models: one full-detail body for the player, light ones for rivals. Materials are rebuilt here; geometry comes from Blender.
import * as THREE from '../vendor/three.module.min.js';
import { GLTFLoader } from '../vendor/jsm/loaders/GLTFLoader.js';
import { tune } from './light.js';
import { mergeGeometries } from '../vendor/jsm/utils/BufferGeometryUtils.js';
const FAR = { edit: s => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance*=smoothstep(22.,7.,distance(vW,cameraPosition));'); } };              // farther rear lights are drawn by Bars in fx.js
const CG = .44, R = .384, WH = [[.98, 1.555], [-.98, 1.555], [.98, -1.244], [-.98, -1.244]];

export async function loadCars() {
  const [g, ao] = await Promise.all([new GLTFLoader().loadAsync('assets/car.glb'), new THREE.TextureLoader().loadAsync('assets/car_ao.webp'), document.fonts.load('700 62px "Saltline Condensed"')]); ao.flipY = false; ao.channel = 1;
  const node = n => g.scene.getObjectByName(n), std = o => tune(new THREE.MeshStandardMaterial(o)), phy = o => tune(new THREE.MeshPhysicalMaterial(o));
  const twill = Object.assign(document.createElement('canvas'), { width: 32, height: 32 }), c = twill.getContext('2d');
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { c.fillStyle = (x + y) % 4 < 2 ? '#4a4d50' : '#191a1c'; c.fillRect(x * 4, y * 4, 4, 4); }
  const tw = new THREE.CanvasTexture(twill); tw.wrapS = tw.wrapT = THREE.RepeatWrapping; tw.repeat.set(4, 4); tw.colorSpace = THREE.SRGBColorSpace; tw.anisotropy = 4;
  const plate = Object.assign(document.createElement('canvas'), { width: 256, height: 76 }), p = plate.getContext('2d'); p.fillStyle = '#e9e9e4'; p.fillRect(0, 0, 256, 76); p.fillStyle = '#15181b'; p.font = '700 62px "Saltline Condensed", sans-serif'; p.textAlign = 'center'; p.fillText('SLT 07', 128, 60);
  const plateT = new THREE.CanvasTexture(plate); plateT.colorSpace = THREE.SRGBColorSpace; plateT.flipY = false;
  const M = {
    Trim: phy({ color: 0x0b0c0d, metalness: .3, roughness: .32, clearcoat: 1, clearcoatRoughness: .05, aoMap: ao }), Black: std({ color: 0x0c0d0e, roughness: .62, aoMap: ao }), Accent: std({ color: 0x6d1a10, roughness: .55, aoMap: ao }),
    Metal: std({ color: 0xb8babd, metalness: 1, roughness: .22 }), Headlight: std({ color: 0x111111, emissive: 0x8fbcff, emissiveIntensity: 8 }), Signal: std({ color: 0x1a0c02, emissive: 0xff7a10, emissiveIntensity: .25 }), Plate: std({ map: plateT, roughness: .5 }),
    Rim: phy({ color: 0x101113, metalness: .7, roughness: .34, clearcoat: .6 }), RimEdge: std({ color: 0xc9cccf, metalness: 1, roughness: .16 }), Disc: std({ color: 0x77797b, metalness: 1, roughness: .38 }), Tyre: std({ color: 0x0e0e0f, roughness: .78 }), Tread: std({ color: 0x0b0b0c, roughness: .92 }),
    Caliper: std({ color: 0xd8401c, roughness: .35, metalness: .2 }), Carbon: phy({ map: tw, metalness: .2, roughness: .4, clearcoat: 1, clearcoatRoughness: .04 }),
    Glass: phy({ color: 0x030506, metalness: 0, roughness: .03, transparent: true, opacity: .74, envMapIntensity: 1.5, specularIntensity: 1 }), GlassLo: phy({ color: 0x06080a, roughness: .04, envMapIntensity: 1.3 }) };
  const shadowG = new THREE.PlaneGeometry(3.3, 6).rotateX(-Math.PI / 2), sc = Object.assign(document.createElement('canvas'), { width: 64, height: 128 }), s = sc.getContext('2d'), im = s.createImageData(64, 128);
  for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) { const a = Math.max(0, Math.abs(x - 31.5) / 32 - .46) / .5, b = Math.max(0, Math.abs(y - 63.5) / 64 - .6) / .38; im.data[(y * 64 + x) * 4 + 3] = 225 * Math.max(0, 1 - Math.hypot(a, b)) ** 1.6; } s.putImageData(im, 0, 0);
  const shadowM = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });

  // Light thrown on the road by rival headlights and by every tail light
  const glow = f => { const c = Object.assign(document.createElement('canvas'), { width: 64, height: 128 }), g = c.getContext('2d'), im = g.createImageData(64, 128); for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) im.data.set([255, 255, 255, 255 * f((x - 31.5) / 32, 1 - y / 127)], (y * 64 + x) * 4); g.putImageData(im, 0, 0); return new THREE.CanvasTexture(c); };
  const poolG = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2).rotateY(Math.PI), lampMat = (map, color) => new THREE.MeshBasicMaterial({ map, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const poolM = lampMat(glow((x, y) => { const w = .16 + .8 * y; return Math.max(0, 1 - (x / w) ** 2) ** 2 * Math.min(1, y * 8) * (1 - y) ** 1.6; }), new THREE.Color(.052, .071, .105)), tailM = lampMat(glow((x, y) => Math.max(0, 1 - Math.hypot(x, y * 2 - 1)) ** 2), new THREE.Color(.05, .003, .0015));

  // Rival cars: fold every small matt part into one mesh with vertex colours, so a car costs a handful of draw calls instead of 35
  const fold = names => { const list = []; for (const n of names) node(n).traverse(m => { if (!m.isMesh) return; const k = m.material.name.slice(2); if (/Paint|Glass|Brakelight|Headlight/.test(k)) return; const g = new THREE.BufferGeometry(), c = (M[k] || M.Black).color, a = new Float32Array(m.geometry.attributes.position.count * 3); for (let i = 0; i < a.length; i += 3) a.set(k === 'Plate' ? [.75, .75, .72] : k === 'Carbon' ? [.03, .031, .033] : [c.r, c.g, c.b], i); g.setAttribute('position', m.geometry.attributes.position.clone()); g.setAttribute('normal', m.geometry.attributes.normal.clone()); g.setAttribute('color', new THREE.BufferAttribute(a, 3)); g.setIndex(m.geometry.index.clone()); list.push(g); }); return mergeGeometries(list); };
  const partM = std({ vertexColors: true, metalness: .35, roughness: .42 }), folded = { wheel: fold(['wheel_lo']), body: fold(['body_lo', 'rear']), wing: fold(['wing']) };
  const ghost = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });

  return function make({ color, lod = false, wing = true }) {
    const paint = phy({ color, metalness: .55, roughness: .36, clearcoat: 1, clearcoatRoughness: .025, envMapIntensity: 1.15, aoMap: ao }), plain = phy({ color, metalness: .55, roughness: .36, clearcoat: 1, clearcoatRoughness: .025, envMapIntensity: 1.15 });
    const brake = lod ? tune(new THREE.MeshStandardMaterial({ color: 0x250203, emissive: 0xff1408, emissiveIntensity: 1.6 }), FAR) : std({ color: 0x250203, emissive: 0xff1408, emissiveIntensity: 1.6 }), flame = [];
    const dress = (n, solid) => { const o = node(n).clone(true); o.traverse(m => { if (!m.isMesh) return; const k = m.material.name.slice(2); m.material = k === 'Paint' ? (solid ? plain : paint) : k === 'Brakelight' ? brake : k === 'Glass' && lod ? M.GlassLo : M[k] || M.Black; if (solid && k === 'Black') m.material = M.Tyre; m.castShadow = k !== 'Glass' && !/wheel|caliper|rear/.test(n); m.receiveShadow = !lod; if (k === 'Glass') m.renderOrder = 2; }); if (lod) { const gone = []; o.traverse(m => { if (m.isMesh && !(m.material === paint || m.material === plain || m.material === brake || m.material === M.GlassLo || m.material === M.Headlight)) gone.push(m); }); for (const m of gone) m.isMesh && m !== o ? m.removeFromParent() : m.visible = false; } return o; };
    const part = g => Object.assign(new THREE.Mesh(g, partM), { castShadow: g !== folded.wheel });
    const root = new THREE.Group(), body = new THREE.Group(); body.position.set(0, -CG, .07); body.add(dress(lod ? 'body_lo' : 'body_hi'), dress('rear', true)); if (wing) body.add(dress('wing', true)); if (lod) { body.add(part(folded.body)); if (wing) body.add(part(folded.wing)); } root.add(body);
    if (!lod) { body.children[0].traverse(m => { m.castShadow = false; }); const cast = dress('body_lo'); cast.traverse(m => { if (m.isMesh) { m.material = ghost; m.receiveShadow = false; } }); body.add(cast); }   // the light body throws the shadow
    const wheels = WH.map(([x, z], i) => { const piv = new THREE.Group(), spin = lod ? part(folded.wheel) : dress('wheel_hi'), side = new THREE.Group(); if (x < 0) side.rotation.y = Math.PI; side.add(spin); if (!lod) side.add(dress('caliper')); piv.add(side); piv.position.set(x, 0, z); root.add(piv); return { piv, spin, s: x < 0 ? -1 : 1, front: i < 2 }; });
    for (const x of [-.36, .36]) { const f = new THREE.Mesh(new THREE.ConeGeometry(.075, 1, 14, 6, true).translate(0, .5, 0).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { a: { value: 0 }, t: { value: 0 } },
      vertexShader: 'varying float v; uniform float t; void main(){ v=-position.z; vec3 p=position; p.xy*=1.+.25*sin(v*18.-t*70.); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); }', fragmentShader: 'varying float v; uniform float a; void main(){ vec3 c=mix(vec3(.35,.9,3.6),vec3(4.5,1.3,.25),smoothstep(.05,.7,v)); gl_FragColor=vec4(c*pow(1.-v,1.7)*a,1.); }' })); f.position.set(x, .47, -1.95); f.visible = false; body.add(f); flame.push(f); }
    root.traverse(m => { if (m.isMesh && !m.material.transparent) m.renderOrder = -1; });                       // drawn first, so no work goes into the road hidden behind the car
    const blob = new THREE.Mesh(shadowG, shadowM.clone()); blob.renderOrder = 1; const up = new THREE.Vector3(), q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), g = {};
    const pool = new THREE.Mesh(poolG, poolM), tail = new THREE.Mesh(poolG, tailM); for (const m of [pool, tail]) { m.renderOrder = 2; m.visible = false; root.add(m); } pool.position.set(0, .03 - CG, 13); pool.scale.set(7, 1, 22); tail.position.set(0, .03 - CG, -4); tail.scale.set(3.4, 1, 3.6);
    return { root, blob, brake, night(on) { pool.visible = lod && on > 4; tail.visible = on > 4; brake.emissive.setHex(0xff1408); this.dim = on > 4; }, paint: c => { paint.color.set(c); plain.color.set(c); }, sync(car, time) {
      root.position.copy(car.p); root.quaternion.copy(car.q); root.userData.wheels = car.wheels;
      wheels.forEach((w, i) => { const k = car.wheels[i]; w.piv.position.y = R - CG + Math.min(.1, k.comp - .07); if (w.front) w.piv.rotation.y = -Math.max(-.6, Math.min(.6, car.steer * (car.fwd < 12 ? 1 : 1.8) + car.beta * .85)); w.spin.rotation.x = k.angle * w.s; });
      brake.emissiveIntensity = car.in.brake > .1 || car.in.hand ? 13 : this.dim ? 3.2 : 1.6;
      const pop = car.shift > .05 && car.rpm > 6500 ? .5 : 0, a = Math.max(car.boost, pop); for (const f of flame) { f.visible = a > .03; f.material.uniforms.a.value = a; f.material.uniforms.t.value = time; f.scale.set(1, 1, a * (.75 + .3 * Math.sin(time * 91 + f.position.x * 9))); }
      car.T.ground(car.p.x, car.p.z, car.idx, g); up.set(g.nx, g.ny, g.nz); const h = car.p.y - CG - g.h; blob.visible = h < 2.2; blob.material.opacity = Math.max(0, 1 - h / 1.6) * .92; blob.position.set(car.p.x, g.h + .02, car.p.z); blob.quaternion.setFromUnitVectors(Y, up).multiply(q.setFromAxisAngle(Y, Math.atan2(2 * (car.q.x * car.q.z + car.q.w * car.q.y), 1 - 2 * (car.q.x ** 2 + car.q.y ** 2))));
    } };
  };
}
