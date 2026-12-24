// Loads the assets and puts the island together: light, land, road, town, woods.
import * as THREE from '../vendor/three.module.min.js';
import { GLTFLoader } from '../vendor/jsm/loaders/GLTFLoader.js';
import { Light, U } from './light.js';
import { heights, buildLand } from './land.js';
import { streetLamps, buildRoad } from './road.js';
import { buildTown } from './town.js';
import { plantForest, scatterRocks } from './nature.js';

export async function buildWorld(scene, renderer, T, time, progress) {
  let seed = 11, done = 0; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, total = 28, texL = new THREE.TextureLoader(), breathe = () => new Promise(r => setTimeout(r));
  const tick = p => p.then(v => (progress(++done / total), v)), json = f => tick(fetch(`assets/${f}`).then(r => { if (!r.ok) throw new Error(f + ' is missing'); return r.json(); }));
  const load = (f, srgb = true, o = {}) => tick(texL.loadAsync(`assets/${f}.webp`)).then(t => Object.assign(t, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, anisotropy: 4, colorSpace: srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace }, o));
  const edge = { wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping, anisotropy: 1 }, want = { floor: ['floor'], floorN: ['floor_n', false], grass: ['grass'], rock: ['rock'], rockN: ['rock_n', false], road: ['road', false, { anisotropy: 8 }], asphaltN: ['asphalt_n', false], noise: ['noise', false, { anisotropy: 1 }], concrete: ['concrete'], concreteN: ['concrete_n', false], water: ['water_n', false], walls: ['walls'], trees: ['trees', true, edge], treesN: ['trees_n', false, edge] }, tex = {}, rockTex = {};
  const [info, meta, rocks] = await Promise.all([json('light.json'), json('trees.json'), tick(new GLTFLoader().loadAsync('assets/rocks.glb')), ...Object.entries(want).map(async ([k, a]) => { tex[k] = await load(...a); }),
    ...['rock_face_01', 'boulder_01', 'namaqualand_cliff_02'].flatMap(n => [['_dif', true], ['_nor', false]].map(async ([k, srgb]) => { rockTex[n + k] = await load(n + k, srgb, { flipY: false }); }))]);
  const light = new Light(scene, renderer, info); await tick(light.load(time)); await breathe();

  const G = heights(T), lamps = streetLamps(T); progress(++done / total); await breathe();
  const spots = new Map, C = 32, cell = (x, z) => Math.floor(x / C) + ',' + Math.floor(z / C), claim = (x, z, r) => { for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) { const k = cell(x + i * C, z + j * C); (spots.get(k) || spots.set(k, []).get(k)).push([x, z, r]); } }, taken = (x, z, r) => (spots.get(cell(x, z)) || []).some(q => Math.hypot(q[0] - x, q[1] - z) < q[2] + r);
  const land = buildLand(scene, T, G, tex, lamps.at); progress(++done / total); await breathe();
  const kit = await buildRoad(scene, T, G, tex, lamps, { rnd }); progress(++done / total); await breathe();
  const town = await buildTown(scene, T, G, tex, kit, { rnd, claim, taken, lampAt: lamps.at, gravel: land.gravel, shade: land.shade }); await breathe();
  const woods = plantForest(scene, T, G, tex, meta, { rnd, shade: land.shade, taken, lampAt: lamps.at }), stones = scatterRocks(scene, T, G, rocks, rockTex, { rnd, taken }); land.finish();

  const follow = cam => { kit.update(cam); land.update(cam); woods.update(cam); stones.update(cam); };
  const setTime = async name => { await light.load(name); light.set(name, G); land.setSky(light.sky.material.uniforms); const on = U.uNight.value; kit.night(on); town.night?.(on); };
  await setTime(time);
  return { light, U, setTime, bake: () => light.bake(T, follow), trees: woods.count, update(time, cam) { cam.updateMatrixWorld(); light.update(time, cam); follow(cam); town.update?.(time, cam); } };
}
