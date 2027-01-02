// #2696: the rules of the river fishing for the Unreal port (python/river_fishing_*.py), from the real web code: src/fishing.js
// (Fishing.appetite: which fish bites and how often), src/riverfishswim.js (riverProject, riverPoint, waterAt: the river frame the
// cast lands in; fishSpec and catchCm: each fish's species and the length it is caught at) and src/config.js FISHING / RIVER_FISH.
// Everything Unreal is in cm (webToUnreal). The fixtures run the web's own appetite() on fish lists round a float, so the PIE test
// can compare the game's weights with the web's.
//   node tools/unreal-engine/fishing-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { webToUnreal } from './coordinates.mjs';

// src/fishing.js pulls in the page's audio and stats: a minimal page for Node
const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {} })), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.addEventListener ??= () => {};
globalThis.removeEventListener ??= () => {};
globalThis.document ??= { createElement: () => ({ getContext: () => ctx, width: 0, height: 0, style: {} }), addEventListener() {},
  body: { appendChild() {} }, getElementById: () => null, querySelector: () => null };
const { FISHING: F, RIVER_FISH: RF, SITE } = await import('../../src/config.js');
const THREE = await import('three');
const { Fishing, CaughtFish } = await import('../../src/fishing.js');
const { cookRate } = await import('../../src/cookrules.js');
const { riverProject, riverPoint, waterAt, catchCm, fishSpec } = await import('../../src/riverfishswim.js');

const hash = (input) => createHash('sha256').update(input).digest('hex');
export const SOURCES = ['src/config.js', 'src/fishing.js', 'src/riverfishswim.js', 'src/cookrules.js', 'src/riverfishmodel.js', 'src/keep.js',
  'tools/unreal-engine/coordinates.mjs',
  'tools/unreal-engine/fishing-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const ue = (x, y, z) => webToUnreal([x, y, z]).map(r4);
/** The Swedish word with a capital first letter, as the prompt shows it ("Abborre · 23 cm"). */
const label = (name) => name[0].toUpperCase() + name.slice(1);

/** The river's centre line as the cast and the bite see it: each vertex (Unreal cm, the water line as Z), its distance along
 *  the river and half the open channel there (riverPoint at the vertex: the width the segment interpolates). */
function river() {
  const path = SITE.river.path, out = { points: [], sCm: [], halfCm: [] };
  let s = 0;
  path.forEach(([x, z], i) => {
    if (i) s += Math.hypot(x - path[i - 1][0], z - path[i - 1][1]);
    const half = (SITE.river.widths ? SITE.river.widths[i] : SITE.river.width) / 2;
    out.points.push(ue(x, waterAt(s), z));
    out.sCm.push(r4(s * 100));
    out.halfCm.push(r4(half * 100));
  });
  return out;
}

/** The web's appetite() on a list of fish round a float at (x, z) (web m), with a fixed draw `u` for the pick. */
function appetite(at, fish, u, shy = []) {
  const now = 1e6, near = (x, z, r) => fish.filter((f) => Math.hypot(f.x - x, f.z - z) <= r);
  const self = { riverFish: { near, shark: null }, shy: new Map(shy.map((id) => [id, now + 10])), at, rnd: () => u };
  const real = performance.now;
  performance.now = () => now * 1000;
  try { return Fishing.prototype.appetite.call(self); } finally { performance.now = real; }
}

function fixtures(rows) {
  // float positions in open water a little off the centre line, with fish of several species round them
  const cases = [];
  const spots = [[60, 1.2], [140, -0.8], [215, 0.4]];
  const kinds = [['abborre', 'mört', 'gädda'], ['braxen', 'öring', 'ål', 'mört'], ['gädda', 'abborre']];
  spots.forEach(([s, d], n) => {
    const c = riverPoint(s), x = c.x + c.nx * d, z = c.z + c.nz * d, y = waterAt(s);
    const fish = kinds[n].map((species, i) => {
      const along = (i - 1) * 3.1 + n, across = ((i % 2) ? 1 : -1) * 0.9, cc = riverPoint(s + along);
      const fx = cc.x + cc.nx * across, fz = cc.z + cc.nz * across;
      return { id: 100 + 10 * n + i, born: 0, species, x: fx, y: y - 0.4, z: fz };
    });
    fish.push({ id: 199 - n, born: 0, species: 'mört', x: x + F.wait.radius + 0.5, y: y - 0.4, z }); // just outside the radius
    for (const [name, u, shy] of [['low draw', 0.05, []], ['high draw', 0.95, []], ['the first one shy', 0.5, [fish[0].id]]]) {
      const got = appetite({ x, z }, fish, u, shy);
      cases.push({ name: `${s} m, ${name}`, floatCm: ue(x, y, z), draw: u, shy, fish: fish.map((f) => ({ id: f.id, species: f.species, cm: ue(f.x, f.y, f.z) })),
        rate: r4(got.rate), pick: got.pick ? got.pick.id : -1 });
    }
  });
  // the river frame: points on the water, on a bank and past an end, as the cast tests them
  const frames = [[30, 0], [120, 2.5], [200, -6], [250, 0.5]].map(([s, d]) => {
    const c = riverPoint(s), x = c.x + c.nx * d, z = c.z + c.nz * d, p = riverProject(x, z), q = riverPoint(p.s);
    return { pointCm: ue(x, 0, z), sCm: r4(p.s * 100), absCm: r4(p.abs * 100), halfCm: r4(q.hw * 100), waterCm: r4(waterAt(p.s) * 100),
      castable: p.abs <= q.hw - F.cast.edge };
  });
  return { appetite: cases, frames, catches: rows.slice(0, 6).map((f) => ({ id: f.id, species: f.species, cm: f.cm })) };
}

/** #2697: keeping, cooking and eating a catch (src/fishing.js CaughtFish: paint, rename, setBites, onUse; Fishing.addFish's
 *  keep rule and saveState's entry for keep.js), run on real CaughtFish objects. Colours are linear (three.js's working space),
 *  as Unreal's material parameters take them. */
function keeping() {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(), said = [];
  const host = { onMessage: (m) => said.push(m), eaten() {}, takenOff() {} };
  const lin = (c) => c.toArray().map(r4);
  const levels = [0, F.cook.done / 2, F.cook.done, (F.cook.done + F.cook.burn) / 2, F.cook.burn];
  const species = Object.keys(F.species).map((name) => {
    const fish = new CaughtFish(scene, camera, host, { species: name, cm: F.species[name].cm[0] }, new THREE.Vector3());
    fish.by = 'pan';
    const looks = levels.map((cook) => { fish.cook = cook; fish.paint();
      return { cook, colour: lin(fish.mat.color), roughness: fish.mat.roughness, metalness: fish.mat.metalness, name: fish.name, state: fish.cookState }; });
    return { name, lum: r4(fish.mesh.geometry.userData.lum ?? F.cook.skin), looks };
  });
  // the bites: the body shortens along its length; the last one eats it
  const eater = new CaughtFish(scene, camera, host, { species: 'abborre', cm: 23, raw: false }, new THREE.Vector3());
  eater.held = true;
  const bites = [];
  for (let n = 0; n < F.cook.bites; n++) { const before = eater.mesh.scale.z; eater.onUse(); bites.push({ bite: n + 1, lengthBefore: r4(before), lengthAfter: r4(eater.mesh.scale.z), gone: !!eater.broken }); }
  const raw = new CaughtFish(scene, camera, host, { species: 'gädda', cm: 55 }, new THREE.Vector3());
  raw.held = true; said.length = 0; raw.onUse();
  const rawWords = said[0];
  // saveState's entry for a fish frying in the pan, half done (keep.js `fishing`)
  const pan = {}, fry = new CaughtFish(scene, camera, host, { species: 'mört', cm: 14 }, new THREE.Vector3());
  fry.cook = 8.04; fry.by = 'pan'; fry.heat = { kind: 'pan', pan };
  const saved = Fishing.prototype.saveState.call({ keptFish: () => [fry], keptFins: () => [], cookers: { grills: [], pan }, awaySince: null, dropReceipts: [] });
  const entry = { ...saved.fish[0], id: '<32 hex>' };
  return {
    count: F.keep, done: F.cook.done, burn: F.cook.burn, bites: F.cook.bites, panRate: cookRate('caughtFish', 'pan'),
    golden: F.cook.golden, char: F.cook.char, skin: F.cook.skin, cookedWord: { pan: 'stekt' }, burntWord: 'bränd',
    rawWords, busyWords: 'Stekpannan är upptagen', hobOffWords: 'Slå på plattan så steks fisken',
    heldPose: { pos: [0.06, -0.2, '-0.42 - L * 0.15'], rot: [0.25, 'PI/2 - 0.15', 0] }, species, biteSteps: bites, panEntry: entry,
    goldenLinear: lin(new THREE.Color(F.cook.golden)), charLinear: lin(new THREE.Color(F.cook.char)),
  };
}

export function contract() {
  const species = Object.entries(F.species).map(([name, s]) => ({ name, label: label(name), bite: s.bite, cm: s.cm, points: F.points[name] }));
  const fish = Array.from({ length: RF.count }, (_, id) => {
    const name = fishSpec(id).spec.name;
    return { id, species: name, cm: catchCm(id, 0, RF.seed, F.species[name]?.cm ?? [15, 40]) };
  });
  const sources = Object.fromEntries(SOURCES.map((f) => [f, hash(fs.readFileSync(new URL(`../../${f}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))]));
  return {
    version: 1,
    sources,
    wait: { minSeconds: F.wait.min, rate: F.wait.rate, radiusCm: F.wait.radius * 100, windowSeconds: F.wait.window,
      shySeconds: F.wait.shy, idleHintSeconds: F.wait.idleHint },
    cast: { minCm: F.cast.min * 100, maxCm: F.cast.max * 100, edgeCm: F.cast.edge * 100, reachCm: F.reach * 100 },
    respawnSeconds: F.respawn,
    species,
    fish,
    river: river(),
    keep: keeping(),
    fixtures: fixtures(fish),
  };
}

const out = new URL('./fishing-contract.json', import.meta.url);
if (import.meta.url === `file://${process.argv[1]}`) {
  const stored = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  const text = JSON.stringify(settleSources(contract(), stored, 'tools/unreal-engine/fishing-contract.mjs'), null, 1) + '\n';
  if (process.argv.includes('--check')) {
    if (stored !== text) { console.error('fishing-contract.json is stale: run node tools/unreal-engine/fishing-contract.mjs'); process.exit(1); }
    console.log('fishing-contract.json is current');
  } else { fs.writeFileSync(out, text); console.log('wrote', out.pathname); }
}
