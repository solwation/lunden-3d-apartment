import assert from 'node:assert/strict';
import test from 'node:test';
import { FISHING, SITE } from '../../src/config.js';
import { catchCm, riverPoint, riverProject, waterAt } from '../../src/riverfishswim.js';
import { unrealToWeb } from './coordinates.mjs';
import { fishingMeasurements, fishingProps } from './export-river-fishing.js';

const rows = fishingMeasurements(() => -5);

test('fishing uses the existing rod address and the actual water segment beneath the road bridge', () => {
  const { home, cast, wait } = FISHING;
  assert.deepEqual(rows.homeCm, [home.x * 100, home.z * 100, -498.2]);
  assert.deepEqual([rows.cast.minCm, rows.cast.maxCm, rows.cast.edgeCm], [cast.min * 100, cast.max * 100, cast.edge * 100]);
  assert.equal(rows.bite.minSeconds, wait.min);
  assert.equal(rows.bite.windowSeconds, wait.window);
  assert.equal(rows.catch.lengthCm, catchCm(0, 0, undefined, FISHING.species.abborre.cm));
  const qa = unrealToWeb(rows.channel.startCm), qb = unrealToWeb(rows.channel.endCm);
  const start = SITE.river.path.findIndex(([x, z]) => x === qa[0] && z === qa[2]);
  assert.ok(start >= 0);
  assert.ok(Math.hypot(SITE.river.path[start + 1][0] - qb[0], SITE.river.path[start + 1][1] - qb[2]) < 1e-8);
  for (const fraction of [0, .35, 1]) {
    const interpolated = qa.map((a, i) => a + (qb[i] - a) * fraction);
    const { s } = riverProject(interpolated[0], interpolated[2]);
    const [a, b] = rows.channel.halfWidthsCm;
    assert.ok(Math.abs(interpolated[1] - waterAt(s)) < 0.0001);
    assert.ok(Math.abs((a + (b - a) * fraction) / 100 - riverPoint(s).hw) < 1e-8);
  }
});

test('the three render-only fishing props export real meshes with stock vertex-colour keys', () => {
  const { root, triangles } = fishingProps(rows, 1, (material, key) => { material.name = key; return material; });
  assert.deepEqual(root.children.map(({ name }) => name), Object.values(rows.nodes));
  assert.ok(triangles > 0);
  for (const mesh of root.children) {
    assert.equal(mesh.userData.noCollision, true);
    assert.equal(mesh.userData.materialKeys[0], `${mesh.name}_vc`);
    assert.equal(mesh.geometry.attributes.color.count, mesh.geometry.attributes.position.count);
  }
});
