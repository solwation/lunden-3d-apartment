// The Christmas tree (#3444): Foundry's shared winter tree in the living-room corner.
//   node --test tools/xmastreetest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';

const ctx = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
globalThis.document ??= { createElement: () => ({ width: 0, height: 0, getContext: () => ctx }) };
let still = false;
globalThis.matchMedia = () => ({ get matches() { return still; } });
const { XMAS_TREE: X, FURNITURE } = await import('../src/config.js');
const { xmastree, crownRadius, bulbCentres } = await import('../src/xmastree.js');

const { mergedInstances } = await import('./unreal-engine/export-instances.js');

const item = FURNITURE.find((f) => f.type === 'xmastree'), lamps = [];
const tree = xmastree(item, lamps);
const place = new THREE.Matrix4().makeRotationY(THREE.MathUtils.degToRad(item.rot) + Math.PI).setPosition(item.x, 0, item.z);

/** Every vertex of the visible geometry (instances too) in the room, as (x, y, z, distance from the piece's axis). */
function vertices(visit) {
  tree.updateMatrixWorld(true);
  const v = new THREE.Vector3(), m = new THREE.Matrix4(), i4 = new THREE.Matrix4();
  tree.traverse((o) => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position;
    for (let k = 0; k < (o.isInstancedMesh ? o.count : 1); k++) {
      m.copy(place).multiply(o.matrixWorld);
      if (o.isInstancedMesh) { o.getMatrixAt(k, i4); m.multiply(i4); }
      for (let j = 0; j < p.count; j++) { v.fromBufferAttribute(p, j).applyMatrix4(m); visit(v, o); }
    }
  });
}

test('stands in the corner: tall under the ceiling, only the outermost tips at the walls', () => {
  let west = Infinity, north = Infinity, south = -Infinity, east = -Infinity, top = 0, bottom = Infinity;
  vertices((v) => { west = Math.min(west, v.x); north = Math.min(north, v.z); south = Math.max(south, v.z); east = Math.max(east, v.x); top = Math.max(top, v.y); bottom = Math.min(bottom, v.y); });
  assert.ok(top > 2.6 && top < 2.95, `top ${top}`);
  assert.ok(Math.abs(bottom) < 1e-3, `bottom ${bottom}`);
  assert.ok(west > 0.2 - 0.05 && north > 7.8 - 0.05, `walls: ${west}, ${north}`); // the old tree reached 4 cm in
  assert.ok(east < 2.15 && south < 9.95, `doorway and BESTÅ: ${east}, ${south}`);
});

test('crownRadius follows the crown (its longest twigs reach past it)', () => {
  let n = 0, out = 0, worst = 0;
  vertices((v, o) => {
    if (o.name !== 'Fir sprigs' && o.name !== 'Fir') return;
    const over = Math.hypot(v.x - item.x, v.z - item.z) - crownRadius(v.y); n++;
    if (over > 0) out++; worst = Math.max(worst, over);
  });
  console.log(`outside the envelope: ${(100 * out / n).toFixed(1)} %, at most ${worst.toFixed(3)} m`);
  assert.ok(out / n < 0.2 && worst < 0.3); // a shoot is a flat card with see-through corners, which count here
});

test('a halo on every bulb', () => {
  const meshes = tree.children[0].children[0].children.filter((o) => o.name.startsWith('Fairy lights'));
  const at = bulbCentres(meshes), v = new THREE.Vector3();
  let k = 0;
  for (const { geometry: { attributes: { position: p } } } of meshes) for (let i = 0; i < p.count; i++, k++)
    assert.ok(v.fromBufferAttribute(p, i).distanceTo(at[Math.floor(k / 45)]) < 0.0085); // a lens 7 mm across and 14 mm long
  assert.equal(k / 45, at.length);
  assert.equal(tree.userData.xmas.bulbs, at.length);
  assert.ok(at.length > 100, `${at.length} bulbs`);
});

test('lamp, shimmer, off and reduced motion', () => {
  const lamp = lamps[0], halos = tree.children.find((o) => o.isPoints), star = lamp.shade;
  assert.equal(lamp.name, 'julgranen'); assert.equal(star.name, 'Star');
  const look = (t, k) => { tree.userData.xmas.animate(t, k); return [...halos.geometry.attributes.color.array]; };
  assert.notDeepEqual(look(1, 1), look(2, 1));
  const lit = star.emissive.getHex() && star.emissiveIntensity;
  assert.ok(look(2, 0).every((c) => c === 0) && star.emissive.getHex() === 0 && lit > 0.1);
  look(2, 1.2); // a fade past full does not throw
  still = true;
  assert.deepEqual(look(3, 1), look(4, 1)); assert.ok(look(4, 1).some((c) => c > 0.3)); assert.ok(star.emissive.getHex() !== 0);
  still = false;
});

test('the Unreal export gets the needles as one mesh with the same surface', () => {
  const needles = tree.children[0].children[0].children.find((o) => o.name === 'Fir sprigs');
  const one = mergedInstances(needles), p = one.geometry.attributes.position, q = needles.geometry.attributes.position;
  assert.ok(!one.isInstancedMesh && needles.userData.exportMerged);
  assert.equal(p.count, q.count * needles.count);
  const m = new THREE.Matrix4(), v = new THREE.Vector3(), w = new THREE.Vector3(), c = new THREE.Color(), own = needles.geometry.attributes.color, k = needles.count - 1;
  needles.getMatrixAt(k, m); needles.getColorAt(k, c);
  for (let j = 0; j < q.count; j++) assert.ok(v.fromBufferAttribute(q, j).applyMatrix4(m).distanceTo(w.fromBufferAttribute(p, k * q.count + j)) < 1e-5);
  assert.ok(Math.abs(one.geometry.attributes.color.getX(k * q.count) - c.r * own.getX(0)) < 1e-6 && one.material.vertexColors);
  assert.equal(one.geometry.attributes.uv.getX(k * q.count + 2), needles.geometry.attributes.uv.getX(2)); // for the needles' picture
  assert.equal(one.material.map, needles.material.map); assert.equal(one.material.alphaTest, needles.material.alphaTest);
  assert.equal(one.material.name, needles.material.name);
});

test('felt and ribbons keep linear fibre maps, bounded cost and separate roughness in the Windows export', () => {
  const maps = new Set();
  for (const [name, rough] of [['Felt', .90], ['Velvet', .48]]) {
    const { material: m, geometry: g } = tree.getObjectByName(name);
    assert.equal(g.attributes.tangent.count, g.attributes.position.count);
    assert.ok(g.attributes.tangent.array.every(Number.isFinite));
    assert.equal(m.metalnessMap, m.roughnessMap);
    for (const map of [m.normalMap, m.roughnessMap]) {
      assert.equal(map.colorSpace, THREE.NoColorSpace);
      assert.equal(map.image.data.length, 48 * 48 * 4);
      maps.add(map);
    }
    assert.equal(m.userData.exportMeanRoughness, true);
    const green = m.roughnessMap.image.data.filter((_, i) => i % 4 === 1);
    const mean = green.reduce((sum, value) => sum + value, 0) / (green.length * 255);
    assert.ok(Math.abs(m.roughness * mean - rough) < .001);
  }
  assert.ok(maps.size <= 4);
  assert.equal(tree.getObjectByName('Paper and trunk').material.userData.exportMeanRoughness, undefined);
});
