// #2898: L1007's rubbish for Unreal (src/waste.js, src/cooking.js throwAway, src/stores.js the bins under the sink). The bins'
// bodies are the sink cabinet's own boxes (src/interior.js, already exported with the kitchen) and their doors are storage
// rows, so this writes rows only: each bin's opening (its bag's rim, the heap and the pick box), the web's ITEMS rules
// (label, capacity, fullText), the tied bag's held pose and hand, the drop-off containers in the portik (LIFE_WASTE.dropoff,
// src/waste.js buildDropoff) and the refusal texts. Unreal draws the rim, heap, bag and containers from engine shapes.
import * as THREE from 'three';
import { ITEMS, LIFE, LIFE_WASTE } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

// the order of every per-sort array in Unreal (the web's three game categories)
export const WASTE_SORTS = ['food', 'package', 'rest'];
const BIN_TYPE = { food: 'binFood', package: 'binPack', rest: 'bin' };
const BAG_NAMES = { food: 'matavfallspåsen', package: 'förpackningspåsen', rest: 'soppåsen' }; // src/waste.js BAG_NAMES
// lifemodels.js BAGS / HEAPS colours (sRGB hex) and the drop-off lids (waste.js CONTAINERS)
const BAG_COLOURS = { paper: '#b48a58', clear: '#dfe8ee', black: '#1d1d1f' };
const HEAP_COLOURS = { food: '#6b4a2a', package: '#c9d3da', rest: '#2a2a2c' };
const LID_COLOURS = { food: '#7a5530', package: '#2f6fc4', rest: '#4a4d50' };
const CONTAINER_NAMES = { food: 'matavfallsbehållaren', package: 'förpackningsbehållaren', rest: 'restavfallsbehållaren' };

const at = (v) => webToUnrealRounded(v.toArray());
const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map((n) => Math.round(n * 1e4) / 1e4)]));
const cm = (m) => roundCm(m * 100);

/** sink: the sink unit's bins front (world.lids, with `bins`). */
export function wasteRows(sink) {
  if (!sink?.bins || sink.bins.length !== 3) throw Error('Missing the three bins under the L1007 sink');
  // interior.js orders the bins blue (Förpackningar), green (Matavfall), grey (Restavfall); stores.js maps them so
  const bySort = { package: sink.bins[0], food: sink.bins[1], rest: sink.bins[2] };
  const bins = WASTE_SORTS.map((sort) => {
    const b = bySort[sort], d = ITEMS[BIN_TYPE[sort]];
    if (d.sort !== sort) throw Error(`ITEMS.${BIN_TYPE[sort]} is no longer the ${sort} bin`);
    const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), b.yaw);
    return {
      sort, type: BIN_TYPE[sort], name: d.name, label: d.label, capacity: d.capacity, fullText: d.fullText,
      bag: BAG_COLOURS[d.bag], heap: HEAP_COLOURS[sort],
      base: at(b.pos), axes: axes(q, swap), sizeCm: [cm(b.w), cm(b.d), cm(b.h)], door: b.door,
    };
  });
  // the tied bag (lifemodels.js rubbishBag, ~30 cm: its body a sphere 13 cm round 13.5 cm up), held as ITEMS.rubbishBag.held;
  // Unreal's bag is rooted at the body's centre, so the held pose is moved there and the grip measured from it
  const held = ITEMS.rubbishBag.held, q = new THREE.Quaternion().setFromEuler(new THREE.Euler(...held.rot));
  const lift = 0.135, pos = new THREE.Vector3(...held.pos).add(new THREE.Vector3(0, lift, 0).applyQuaternion(q));
  const bag = {
    names: WASTE_SORTS.map((s) => BAG_NAMES[s]), bodyCm: [26, 23.4, 27.3], neckCm: 15.5, size: ITEMS.rubbishBag.size,
    held: { location: view(pos).map((n) => roundCm(n * 100)), axes: axes(q, view),
      hand: handPose({ grip: [0, 0.31 - lift, 0] }, pos, q) },
    pickHalfCm: [14, 14, 17],
  };
  // the drop-off (waste.js buildDropoff): three containers side by side along the row's x, fronts to the passage
  const W = LIFE_WASTE.dropoff, g = new THREE.Object3D();
  g.position.set(W.x, W.y ?? 0, W.z);
  g.rotation.y = THREE.MathUtils.degToRad(W.yaw ?? 0);
  g.updateMatrixWorld(true);
  const rowQ = g.getWorldQuaternion(new THREE.Quaternion());
  const containers = WASTE_SORTS.map((sort, i) => ({
    sort, name: CONTAINER_NAMES[sort], label: ITEMS[BIN_TYPE[sort]].label, lid: LID_COLOURS[sort],
    base: at(new THREE.Vector3((i - 1) * W.gap, 0, 0).applyMatrix4(g.matrixWorld)), axes: axes(rowQ, swap),
    sizeCm: [cm(W.width), cm(W.depth), cm(W.h)],
  }));
  return {
    bins, bag, containers, strictSorting: !!LIFE.rules.strictSorting,
    volumes: { food: 1, package: 2, rest: 1 }, // cooking.js volume(): ITEMS binVolume, else 1 (2 a package)
    texts: { notWaste: 'Det där ska inte slängas', noBag: 'Sätt i en ny påse först', onlyBags: 'Bara soppåsar här',
      dropInfo: 'Här lämnar du soppåsarna', bagOut: 'Bär ut den förra påsen först' },
    // #2912's hook: a carry thing is waste of a kind while it has the actor tag `waste:<kind>` (src/cooking.js wasteKind)
    hook: 'actor tag waste:food | waste:package | waste:rest',
    source: 'src/waste.js, src/cooking.js throwAway / wasteKind, src/stores.js sinkBins / binsFood / binsPack, src/interior.js bins, src/config.js ITEMS bin* / rubbishBag, LIFE_WASTE, LIFE.rules.strictSorting',
  };
}
