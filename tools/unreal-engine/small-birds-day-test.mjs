// #2945: node tools/unreal-engine/small-birds-day-test.mjs — the small-bird and corvid loops on a small synthetic site (the real site's
// perches need the export page's world): every flock's loop closes on its first pose, its keys stay few, the rotator follows the
// web's pose and a flush window lies inside the loop.
import test from 'node:test';
import assert from 'node:assert/strict';
import { COURTYARD } from '../../src/config.js';
import { Roofs } from '../../src/roofs.js';
import { birdLoops, birdRotator } from './small-birds-day.mjs';

const roofs = new Roofs([{ id: 'hip', x0: -40, x1: -20, z0: 10, z1: 20, poly: [[-40, 10], [-20, 10], [-20, 20], [-40, 20]], y: (x, z) => 12 + 3 * (1 - Math.abs(z - 15) / 5) },
  { id: 'flat', x0: -110, x1: -95, z0: 130, z1: 140, y: 9 }], []);
const inRect = (r, x, z) => x > r.x0 && x < r.x1 && z > r.z0 && z < r.z1;
const src = {
  crowns: [{ x: -10, z: 40, r: 4, y: 7 }, { x: 0, z: 10, r: 3, y: 6 }, { x: -90, z: 160, r: 4, y: 8 }, { x: -120, z: 150, r: 3.5, y: 7 }],
  roofs, rails: [[-20, 3, 30, -14, 3, 30], [-100, 2, 170, -92, 2, 170]], groundY: () => 0.02, topAt: (x, z) => roofs.topAt(x, z), clear: () => true,
  groundOk: (x, z) => !COURTYARD.paths.some((r) => inRect(r, x, z)) && !COURTYARD.sandboxes.some((r) => inRect(r, x, z)),
  patches: (f) => (f.gravel ? COURTYARD.gravel.map((g) => ({ kind: 'gravel', ...g })) : [{ kind: 'grass', x0: -110, x1: -95, z0: 145, z1: 160 }]),
};

test('the web pose becomes the Unreal rotator', () => {
  assert.deepEqual(birdRotator(0, 0, 0).map((v) => v + 0), [0, 0, 0]);
  assert.equal(birdRotator(Math.PI / 2, 0, 0)[1], -90); // facing web +x (east, Unreal +X): the bill (local +Y) turned to +X
  // the local axes FRotator gives (FRotationMatrix): the bill is local +Y, up local +Z
  const axes = ([P, Y, R]) => { const [p, y, r] = [P, Y, R].map((d) => (d * Math.PI) / 180), [sp, cp, sy, cy, sr, cr] = [Math.sin(p), Math.cos(p), Math.sin(y), Math.cos(y), Math.sin(r), Math.cos(r)];
    return { bill: [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], up: [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp] }; };
  const flare = axes(birdRotator(0.7, -0.45, 0)); // the landing flare (negative pitch): the bill up by 0.45 rad, still heading along yaw 0.7
  assert.ok(Math.abs(flare.bill[2] - Math.sin(0.45)) < 1e-3 && Math.abs(Math.atan2(flare.bill[0], flare.bill[1]) - 0.7) < 1e-3);
  // bank: birds.js rolls the bird's local +x side (the shader's right = (-f.z, 0, f.x)) up by sin(bank)
  const yaw = 0.3, b = axes(birdRotator(yaw, 0, 0.5)), right = [-Math.cos(yaw), Math.sin(yaw), 0]; // (Unreal X, Y of the web's (-f.z, 0, f.x))
  const side = [b.bill[1] * b.up[2] - b.bill[2] * b.up[1], b.bill[2] * b.up[0] - b.bill[0] * b.up[2], b.bill[0] * b.up[1] - b.bill[1] * b.up[0]];
  const along = side[0] * right[0] + side[1] * right[1]; // that side's axis, whichever sign it has here
  assert.ok(Math.abs(Math.abs(side[2]) - Math.sin(0.5)) < 1e-3 && Math.sign(side[2]) === Math.sign(along), 'the web\'s right side goes up');
});

test('every flock loops back to its first pose with few keys', () => {
  const t0 = performance.now(), rows = birdLoops(src);
  console.log(`bake ${Math.round(performance.now() - t0)} ms`);
  assert.ok(rows.flocks.length >= 4, 'small birds and corvids in both homes');
  for (const f of rows.flocks) {
    const keys = f.birds.reduce((a, b) => a + b.times.length, 0);
    console.log(f.name, f.kind, f.birds.length, 'birds', f.length, 's', keys, 'keys', f.stays.length, 'stays', f.stays.map((s) => s.kind).join(','));
    for (const b of f.birds) {
      assert.equal(b.times[0], 0); assert.equal(b.times.at(-1), f.length);
      assert.ok(Math.hypot(...[0, 1, 2].map((j) => b.cm[0][j] - b.cm.at(-1)[j])) < 0.5, 'the loop ends where it began');
      assert.equal(b.sit[0], 1); assert.equal(b.sit.at(-1), 1);
    }
    if (!f.stays.every((s) => s.settled < s.until && s.until <= f.length)) console.log("BAD", JSON.stringify(f.stays.map((s) => [s.settled, s.until])));
    assert.ok(f.stays.length >= 3 && f.stays.every((s) => s.settled < s.until && s.until <= f.length));
  }
});
