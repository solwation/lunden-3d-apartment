// #3450. Reproduce in the host, with Three r170. Compare the adapter's light samples as well as the raw tree in #3448.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { Box3 } from 'three';
import { FURNITURE } from '../../../src/config.js';
import { xmastree } from '../../../src/xmastree.js';

const ctx = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
globalThis.document = { createElement: () => ({ width: 0, height: 0, getContext: () => ctx }) };
let still = false;
globalThis.matchMedia = () => ({ get matches() { return still; } });
const lamps = [], item = FURNITURE.find(f => f.type === 'xmastree');
const tree = xmastree(item, lamps);
assert.equal(lamps.length, 1);
const { height, level, name, auto, offset, light, shade } = lamps[0];
const halos = tree.children.find(o => o.isPoints);
const wires = tree.children[0].children[0].children.filter(o => o.name.startsWith('Fairy lights'));
const frames = [];
for (const [t, k, fixed] of [[0, 0, false], [1, 1, false], [2, .5, false], [3, 1, true], [4, 1, true]]) {
  still = fixed;
  tree.userData.xmas.animate(t, k);
  frames.push([shade.emissive.toArray(), shade.emissiveIntensity, wires.map(o => o.material.emissiveIntensity),
    [...halos.geometry.attributes.color.array]]);
}
assert.deepEqual(frames[3], frames[4]);
const data = { item, box: new Box3().setFromObject(tree), footprint: tree.userData.footprint, bulbs: tree.userData.xmas.bulbs,
  lamp: {height, level, name, auto, offset, light} };
console.log(data);
const sha256 = createHash('sha256').update(JSON.stringify([data, [...halos.geometry.attributes.position.array], frames])).digest('hex');
assert.equal(sha256, '8376d131f423f7dd27bb3d78638ab060f00f3f57c3112b938a682375d789f5bb'); // 56cb9b4a2
console.log(sha256);
