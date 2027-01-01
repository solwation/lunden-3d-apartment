// #3096 / #2966. Recover the two path views omitted from the pictures in #2664.
import { registerHooks } from 'node:module';
import { Scene, Vector3, DoubleSide, Raycaster, Mesh, MeshBasicMaterial } from 'three';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { unrealToWeb } from './coordinates.mjs';

const file = new URL('../../src/surroundings.js', import.meta.url).href;
const hook = registerHooks({
  load(url, context, next) {
    const mod = next(url, context);
    if (url === file) mod.source += '\nexport { terrainGeometry };';
    return mod;
  },
});
const { terrainGeometry, treeFeet, renderedTerrainY, groundY } = await import(file);
hook.deregister();
const { parkTreeSpots, parkInfillSpots, parkRampFill, parkDeckAt } = await import('../../src/riverpark.js');
const { SITE } = await import('../../src/config.js');
const { RiverFlora } = await import('../../src/riverfloraview.js');
const { swimWater, swimBedY } = await import('../../src/farwalk.js');
const { presentAt } = await import('../../src/riverfishschool.js');
const { fishContext, footpathViews } = await import('./river-fish-day.mjs');
// Both sets of triangles of site-terrain, before its material and desktop cell split.
const terrain = [terrainGeometry([]), parkRampFill(renderedTerrainY)].map(geometry =>
  new Mesh(geometry, new MeshBasicMaterial({ side: DoubleSide })));
const trees = parkTreeSpots(renderedTerrainY);
treeFeet.push(...trees, ...parkInfillSpots(renderedTerrainY, trees));
const { cover } = new RiverFlora({ scene: new Scene(), bedY: swimBedY, open: swimWater });
const ctx = fishContext({ ...cover, leaves: true });
const schools = [...ctx.groups.values()].filter(g => g.rank === 0 && g.size > 1).map(g => g.members);
const views = footpathViews(ctx, 0, 3200, schools);
// #2664 logged only blocker names for the paths. These eyes were recovered by
// running footpathViews before the fix (8ce867745), with the same loop and trees.
const original = [
  { clock: 395, fish: [0, 3, 10], lookCm: [-14945.7, 20489.42, -733.39], eyes: [[-13105, 19916, -407.71]] },
  null,
  { clock: 1295, fish: [2], lookCm: [-13041.08, 20450.56, -731.63],
    eyes: [[-12350, 21275.75, -407.05], [-12234, 21415.25, -406.95]] },
  null,
];
const old = JSON.parse(readFileSync(new URL('../../docs/verification/2664/unreal-result.json', import.meta.url)));
assert.equal(views.length, 4);

function trace(eyeCm, lookCm) {
  const eye = new Vector3(...unrealToWeb(eyeCm));
  // PIE aims 25 cm above lookCm, which is 15 cm below the surface.
  const delta = new Vector3(...unrealToWeb(lookCm)).add(new Vector3(0, 0.25, 0)).sub(eye);
  const hits = new Raycaster(eye, delta.clone().normalize(), 0, delta.length()).intersectObjects(terrain);
  return hits.map(hit => ({
    mesh: hit.object === terrain[1] ? 'parkRampFill' : 'terrainGeometry',
    side: hit.face.normal.dot(delta) > 0 ? 'back' : 'front',
    point: hit.point.toArray(),
  }));
}

// Sample the segment independently of the exporter's plane intersection.
function crossesDeck(eyeCm, lookCm) {
  const eye = new Vector3(...unrealToWeb(eyeCm)), target = new Vector3(...unrealToWeb(lookCm));
  for (let i = 1; i < 2000; i++) {
    const { x, y, z } = eye.clone().lerp(target, i / 2000), top = parkDeckAt(x, z);
    if (top !== null && y <= top && y >= top - SITE.riverPark.woodBridge.slab) return true;
  }
  return false;
}

for (const [i, v] of views.entries()) {
  const prior = old.views[i], fixed = original[i];
  if (!fixed) {
    assert.equal(v.clock, prior.clock);
    assert.deepEqual(v.eyeCm, prior.camera.eyeCm);
    continue;
  }
  assert.equal(fixed.eyes.length, prior.blocked.length);
  assert.deepEqual(v.fish, fixed.fish);
  for (const eye of v.eyes) {
    assert.deepEqual(trace(eye, v.lookCm), []);
    assert.equal(crossesDeck(eye, v.lookCm), false);
    const [x, y, z] = eye;
    assert.ok(Math.abs(z - groundY(x / 100, y / 100) * 100 - 160) < 0.01);
  }
  fixed.comparison = fixed.eyes.map(before => {
    const [x, y] = before, groundCm = groundY(x / 100, y / 100) * 100;
    const after = [x, y, Number((groundCm + 160).toFixed(2))];
    const hits = trace(before, fixed.lookCm);
    assert.equal(hits[0].mesh, 'parkRampFill');
    assert.ok(hits.every(hit => hit.side === 'back'));
    assert.ok(before[2] < groundCm);
    const correctedHits = trace(after, fixed.lookCm), deck = crossesDeck(after, fixed.lookCm);
    assert.deepEqual(correctedHits, []);
    assert.equal(deck, i === 2);
    return { before, after, groundCm, hits, correctedHits, deck };
  });
}
writeFileSync(process.argv[2], JSON.stringify({ original, views }, null, 2) + '\n');
