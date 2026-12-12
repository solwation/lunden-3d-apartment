import assert from 'node:assert/strict';
import test from 'node:test';
import fs from 'node:fs';
import { FISHING, RIVER_FISH } from '../../src/config.js';
import { catchCm, fishSpec, riverPoint, riverProject, waterAt } from '../../src/riverfishswim.js';
import { unrealToWeb } from './coordinates.mjs';
import { fishingMeasurements, fishingProps, keptMeasurements } from './export-river-fishing.js';

const rows = fishingMeasurements(() => -5);
const contract = JSON.parse(fs.readFileSync(new URL('./fishing-contract.json', import.meta.url), 'utf8'));

test('fishing uses the existing rod address and the web cast rules', () => {
  const { home, cast, wait } = FISHING;
  assert.deepEqual(rows.homeCm, [home.x * 100, home.z * 100, -498.2]);
  assert.deepEqual([rows.cast.minCm, rows.cast.maxCm, rows.cast.edgeCm], [cast.min * 100, cast.max * 100, cast.edge * 100]);
  assert.deepEqual([rows.bite.minSeconds, rows.bite.windowSeconds, rows.bite.rate, rows.bite.radiusCm], [wait.min, wait.window, wait.rate, wait.radius * 100]);
  assert.equal(rows.respawnSeconds, FISHING.respawn);
});

test('#2696: the river line is the web river frame: water line and open half-width along every segment', () => {
  const { pointsCm, halfCm } = rows.river;
  assert.deepEqual(pointsCm, contract.river.points);
  assert.deepEqual(halfCm, contract.river.halfCm);
  for (let i = 1; i < pointsCm.length; i++) for (const k of [0.1, 0.5, 0.9]) {
    const a = unrealToWeb(pointsCm[i - 1]), b = unrealToWeb(pointsCm[i]), p = a.map((v, n) => v + (b[n] - v) * k);
    const { s } = riverProject(p[0], p[2]);
    assert.ok(Math.abs(p[1] - waterAt(s)) < 1e-4, `water at segment ${i}`);
    assert.ok(Math.abs((halfCm[i - 1] + (halfCm[i] - halfCm[i - 1]) * k) / 100 - riverPoint(s).hw) < 1e-4, `width at segment ${i}`);
  }
});

test('#2696: every river fish has the web species and caught length, the species their appetite and range', () => {
  assert.equal(rows.fish.length, RIVER_FISH.count);
  for (const f of rows.fish) {
    const name = fishSpec(f.id).spec.name, spec = rows.species[f.species];
    assert.equal(spec.name, name);
    assert.equal(f.cm, catchCm(f.id, 0, RIVER_FISH.seed, FISHING.species[name].cm));
    assert.ok(f.cm >= spec.cm[0] && f.cm <= spec.cm[1]);
  }
  assert.deepEqual(rows.species.map((s) => [s.name, s.bite, s.cm]), Object.entries(FISHING.species).map(([n, s]) => [n, s.bite, s.cm]));
  assert.deepEqual(rows.fish, contract.fish.map((f) => ({ id: f.id, species: rows.species.findIndex((s) => s.name === f.species), cm: f.cm })));
  assert.ok(new Set(rows.fish.map((f) => f.species)).size >= 4, 'several species swim in the river');
});

test('the render-only fishing props: the rod, the float and one caught fish per species with vertex colours', () => {
  const { root, triangles } = fishingProps(rows, 1, (material, key) => { material.name = key; return material; });
  assert.deepEqual(root.children.map(({ name }) => name), [rows.nodes.rod, rows.nodes.float, ...rows.species.map((s) => s.node)]);
  assert.ok(triangles > 0);
  for (const mesh of root.children) {
    assert.equal(mesh.userData.noCollision, true);
    assert.equal(mesh.userData.materialKeys[0], `${mesh.name}_vc`);
    assert.equal(mesh.geometry.attributes.color.count, mesh.geometry.attributes.position.count);
  }
  for (const s of rows.species) { // a unit body: the game scales it to the catch's length
    const mesh = root.getObjectByName(s.node);
    mesh.geometry.computeBoundingBox();
    const size = mesh.geometry.boundingBox.getSize(mesh.position.clone());
    assert.ok(Math.max(size.x, size.y, size.z) > 0.9 && Math.max(size.x, size.y, size.z) < 1.3, `${s.name} is about 1 m long`);
  }
});

test('#2696: the contract is current', async () => {
  const { execFileSync } = await import('node:child_process');
  execFileSync(process.execPath, [new URL('./fishing-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('#2697: the kept catches: the web keep count, the pan cooking and each species skin luminance as in the contract', async () => {
  const kept = await keptMeasurements(), k = contract.keep;
  assert.equal(kept.ids.length, FISHING.keep);
  assert.deepEqual([kept.cook.done, kept.cook.burn, kept.cook.bites, kept.cook.panRate], [k.done, k.burn, k.bites, k.panRate]);
  assert.deepEqual(kept.cook.goldenLinear, k.goldenLinear);
  assert.deepEqual(kept.cook.charLinear, k.charLinear);
  assert.deepEqual(kept.cook.lums, k.species.map((s) => s.lum));
  assert.deepEqual([kept.words.raw, kept.words.busy, kept.words.hobOff], [k.rawWords, k.busyWords, k.hobOffWords]);
  assert.ok(kept.held.location.every(Number.isFinite) && kept.held.hand?.parts?.hand, 'a held pose with the hand round the fish');
  // the paint() formula from the exported numbers gives the contract's colours
  for (const [i, s] of k.species.entries()) for (const look of s.looks) {
    const f = kept.cook.skin / Math.max(0.15, kept.cook.lums[i]), c = look.cook, { done, burn } = kept.cook;
    const g = kept.cook.goldenLinear, ch = kept.cook.charLinear;
    const colour = c < done ? [0, 1, 2].map((n) => 1 + (g[n] * f - 1) * (c / done))
      : [0, 1, 2].map((n) => (g[n] + (ch[n] - g[n]) * Math.min(1, (c - done) / (burn - done))) * f);
    colour.forEach((v, n) => assert.ok(Math.abs(v - look.colour[n]) < 2e-3, `${s.name} at ${c}: ${colour} vs ${look.colour}`));
    const surface = c > 0 ? [kept.cook.roughCooked, kept.cook.metalCooked] : [kept.cook.roughRaw, kept.cook.metalRaw];
    assert.deepEqual(surface, [look.roughness, look.metalness], `${s.name} surface at ${c}`);
  }
});
