// Node 24, Three.js r170. Compare the browser ESM with the verified snapshot,
// including the lower segment count shared by all eleven cups in the kitchen.
import assert from 'node:assert/strict';
import { mug } from '../src/foundry-mug.js';
import { mug as locked } from '../src/realism-foundry-3d/mug.js';

for (const opts of [{}, { height: .06, radius: .031, handle: .015, tube: .005, attachment: .033, glaze: 'celadon' },
  { height: .15, radius: .058, wall: .006, attachment: .082, interior: 'celadon' }]) {
  const config = { ...opts, segments: 32 };
  const { root } = mug(config), original = locked(config).root;
  const { height = .09, radius = .04, wall = .004, attachment = .0495 } = config;
  for (const mesh of root.children) {
    const source = original.getObjectByName(mesh.name);
    for (const key of ['position', 'normal', 'uv']) {
      const actual = mesh.geometry.attributes[key].array;
      assert.ok(actual.every(Number.isFinite));
      assert.deepEqual(actual, source.geometry.attributes[key].array);
    }
    assert.deepEqual(mesh.geometry.index.array, source.geometry.index.array);
    assert.ok(mesh.material.color.equals(source.material.color));
    assert.equal(mesh.material.roughness, source.material.roughness);
  }
  // Recover the straight outer wall from the +X seam. Check the two buried
  // ends independently, accounting for the chord error of a 32-sided body.
  const body = root.getObjectByName('Body').geometry.attributes.position;
  const profile = [];
  for (let i = 0; i < body.count; i++) {
    if (body.getZ(i) === 0 && body.getX(i) > 0) profile.push([body.getY(i), body.getX(i)]);
  }
  const spans = profile.slice(1).map((p, i) => [profile[i], p]);
  const [[y0, r0], [y1, r1]] = spans.sort(([a, b], [c, d]) => (d[0] - c[0]) - (b[0] - a[0]))[0];
  const slope = (r1 - r0) / (y1 - y0);
  const handle = root.getObjectByName('Handle').geometry.attributes.position;
  const joints = [0, 0];
  for (let i = 0; i < handle.count; i++) {
    const y = handle.getY(i), r = Math.hypot(handle.getX(i), handle.getZ(i));
    const outer = r0 + (y - y0) * slope;
    assert.ok(r > outer - wall, 'handle penetrates the cavity');
    if (r < outer * Math.cos(Math.PI / 32) - .0005) joints[Number(y > attachment)]++;
  }
  assert.ok(joints.every(n => n >= 24), 'both ends must enter the wall');
  console.log({ height, radius, joints });
}
for (const bad of [{ radius: NaN }, { height: Infinity }, { floor: 0 }, { taper: -.001 }, { wall: .04 },
  { handle: .014, tube: .009 }, { attachment: .03 }, { height: .08 }, { glaze: 'missing' }]) {
  assert.throws(() => mug(bad), RangeError);
}
