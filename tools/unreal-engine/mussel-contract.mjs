// #2969: the blue mussels a diver takes, puts down, puts back and cracks in Höje å, for the Windows game (the web's #1945 and
// #1950: src/mussels.js, src/musselfield.js, MUSSELS in src/config.js). Writes mussel-contract.json; python/river_mussels.py
// (BP_LundenRiverFishing) and python/fishing_hand.py (the carry rows of BPC_LundenHand) read it.
// `node tools/unreal-engine/mussel-contract.mjs --check` fails when the web code the port follows changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const THREE = await import('three');
const { MUSSELS, SWIM } = await import('../../src/config.js');
const { Mussel } = await import('../../src/mussels.js'), { musselGeometry, crackedGeometry } = await import('../../src/musselmodel.js');
const { pocketable, restPose } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };

// What the port transcribes: the take / put back / knock rules and the shell's state (hashed: a change fails --check).
const mussels = read('src/mussels.js'), field = read('src/musselfield.js'), main = read('src/main.js');
const TRANSCRIBED = {
  take: hash(body(mussels, '  take(spot) {', '\n  }\n')),
  aimed: hash(body(mussels, '  aimed(reach = C.reach) {', '\n  }\n')),
  strikeTarget: hash(body(mussels, '  strikeTarget(item, spot) {', '\n  }\n')),
  strike: hash(body(mussels, '  strike() {', '\n  }\n')),
  update: hash(body(mussels, '  update(dt) {', '\n  }\n')),
  tick: hash(body(mussels, '  tick(dt) {', '\n  }\n')),
  look: hash(body(mussels, '  look() {', '\n  }\n')),
  field: hash(body(field, 'export class MusselField {', '\n}\n')),
  bedSpot: hash(body(field, 'export function bedSpot(', '\n}\n')),
  shell: hash(body(field, 'export function closeShell(', '\n}\n') + body(field, 'export function mayStrike(', '\n}\n')
    + body(field, 'export function strike(', '\n}\n') + body(field, 'export function shellTick(', '\n}\n')),
  config: hash(body(read('src/config.js'), 'export const MUSSELS = {', '\n};\n')),
};
// main.js's wiring the port follows (checked as lines: main.js changes often)
const LINES = [
  "if (player.swim && item?.isMussel) return mussels.bedSpot(raycaster.ray);",
  'focused = mussels.strikeTarget(item, spot) ?? digging.aim(item, placeTarget) ?? placeTarget;',
];
for (const line of LINES) if (!main.includes(line)) throw new Error(`src/main.js no longer has: ${line}`);

const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const c100 = (v) => v.map((x) => r4(100 * x));

// One pooled mussel at the middle size (the carry row is one per pool slot; Unreal scales each to its spot's size).
const C = MUSSELS, size = (C.size[0] + C.size[1]) / 2;
const geometry = musselGeometry(), material = new THREE.MeshStandardMaterial();
const m = new Mussel(new THREE.Scene(), new THREE.PerspectiveCamera(), { time: 0 }, geometry, material, crackedGeometry());
m.broken = false; m.model.scale.setScalar(size);
m.model.position.set(0, 0, 0); m.model.quaternion.identity(); m.model.updateMatrixWorld(true);
const rest = restPose(m.model), heldQ = new THREE.Quaternion().setFromEuler(m.heldPose.rot);
const crackQ = new THREE.Quaternion().setFromEuler(new THREE.Euler(...C.crack.held.rot));

const contract = {
  version: 1,
  source: 'src/mussels.js Mussel / Mussels, src/musselfield.js MusselField / bedSpot / strike, src/main.js outdoorSpot / updateFocus, src/config.js MUSSELS',
  transcribed: TRANSCRIBED,
  // the carry row as export-scene.js carryData gives one (shark-contract.mjs fin): the pose in the view, how it lies put down
  carry: {
    ids: Array.from({ length: C.loose }, (_, n) => `river_mussel_${n}`), name: m.name, pocketable: pocketable(m), icon: inventoryIcon(m),
    held: { location: c100(view(m.heldPose.pos)), axes: axes(heldQ, view) },
    crackedHeld: { axes: axes(crackQ, view) },
    rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) },
    grab: { centre: [0, 0, 0], half: [r4(100 * C.pick), r4(100 * C.pick), r4(100 * C.pick)] },
    hand: handPose(m, m.heldPose.pos.clone(), heldQ, m.model.scale), size: r4(size),
  },
  // Mussels.aimed / take / update, MusselField, Mussel.tick / look, strike (cm, s, degrees)
  reachCm: r4(C.reach * 100), pickCm: r4(C.pick * 100), regrow: C.regrow, regrowFarCm: r4(C.regrowFar * 100), loose: C.loose,
  thickHalf: r4(C.shape.thick * 0.5), sinkCm: r4(C.sink * 100),
  crack: {
    hits: C.crack.hits, reachCm: r4(C.crack.reach * 100), gap: C.crack.gap,
    swing: { time: C.crack.swing.time, downCm: r4(C.crack.swing.down * 100), forwardCm: r4(C.crack.swing.forward * 100),
      tiltDeg: r4(C.crack.swing.tilt * 180 / Math.PI), at: C.crack.swing.at },
    hint: C.crack.hint,
  },
  // src/swim.js isDiving: the eye SWIM.dive.under under its floating height (SWIM.eye over the water line)
  dive: { underCm: r4(SWIM.dive.under * 100), eyeCm: r4(SWIM.eye * 100) },
  settle: 0.5, // s after a take in which a press is not a use of it (river_fishing_keep.py SETTLE)
};

const out = new URL('./mussel-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('mussel-contract.json is stale: run node tools/unreal-engine/mussel-contract.mjs and look at the port again'); process.exit(1); }
  console.log('mussel-contract.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log('wrote mussel-contract.json');
}
