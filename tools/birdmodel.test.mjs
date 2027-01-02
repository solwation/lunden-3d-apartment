// #3555: the flocks' bodies from Foundry's birds (src/birdmodel.js).   node --test tools/birdmodel.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { Box3, Vector3 } from 'three';
import { bird } from '../src/realism-foundry-3d/bird.js';
import { birdBody } from '../src/birdmodel.js';
import { BIRDS, BIRD_LIFE as L, CORVIDS, GULL_SURFACE } from '../src/config.js';

const size = { gull: BIRDS.span, sparrow: L.size }, stand = { gull: L.gull.standY, sparrow: L.standY };
for (const [k, s] of Object.entries(CORVIDS.species)) { size[k] = s.size; stand[k] = s.standY; }
for (const species of Object.keys(size)) test(`${species}: both poses, both levels, and feet on the ground`, () => {
  for (const near of [false, true]) {
    const g = birdBody(species, near), n = g.attributes.position.count, part = g.attributes.aPart, sit = g.attributes.aSit, at = g.attributes.position;
    assert.equal(birdBody(species, near), g, 'shared'); assert.ok(g.index.count / 3 <= (near ? 2800 : 240));
    for (const [k, a] of Object.entries(g.attributes)) { assert.equal(a.count, n, k); assert.ok(a.array.every(Number.isFinite), k); }
    assert.ok(Math.abs(g.userData.stand * size[species] - stand[species]) < .002, `standY ${stand[species]}: ${g.userData.stand * size[species]}`);
    const span = new Box3().setFromBufferAttribute(sit).getSize(new Vector3()), air = g.boundingBox.getSize(new Vector3());
    assert.ok(span.x < .5 * air.x, 'folded'); assert.ok(-g.boundingBox.min.y < .7 * g.userData.stand, 'feet tucked up in the air');
    const kinds = new Set(); for (let i = 0; i < n; i++) { const x = part.getX(i); kinds.add(x); if (x && Math.abs(x) < 3) assert.ok(at.getX(i) * x > -1e-4, 'its own side'); }
    assert.deepEqual([...kinds].sort((a, b) => a - b), [-3, -2, -1, 0, 1, 2, 3]);
    // Foundry's own size, so that ours is the same bird
    const { mesh, root } = bird({ species, pose: 'glide', detail: near ? 'full' : 'light' }); root.updateMatrixWorld(true);
    const wide = new Box3().setFromObject(mesh, true).getSize(new Vector3()).x; assert.ok(Math.abs(wide - air.x * size[species]) < .005 * wide, `${wide} ${air.x * size[species]}`);
  }
});
test('the near flock is drawn from closer than the gulls\' near level', () => assert.ok(GULL_SURFACE.feathers < GULL_SURFACE.lodNear));
