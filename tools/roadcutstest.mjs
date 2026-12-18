// #3171: node tools/roadcutstest.mjs [pre-change Git revision] with Node 24 and Three r170.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { registerHooks } from 'node:module';
import { SITE } from '../src/config.js';
import { pathStrip, isVehicleWay } from '../src/roads.js';

const left = w => -w / 2, right = w => w / 2;
// The first of the five transverse lines has a ridge at z=0. Its height
// falls to zero at the other end of the strip. Exactly 1 cm still fits.
function ridge(strip, rise) {
  let calls = 0;
  const ground = (x, z) => {
    calls++;
    return (x - 100) * .125 + rise * (101 - x) * (1 - Math.abs(z));
  };
  const geometry = strip({ path: [[100, 0], [101, 0]], w: 2 }, left, right, 0, ground,
    false, { X: [99, 102], Z: [-2, 0, 2] });
  return { geometry, calls };
}
for (const rise of [.00999, .01, .01001]) {
  const { geometry, calls } = ridge(pathStrip, rise);
  assert.equal(geometry.attributes.position.count / 3, rise <= .01 ? 2 : 4);
  // At most one sample per cut and midpoint on each line. This grid has
  // 9 transverse cuts, then 4 longitudinal cuts (or 5 and 10 if split).
  // Allow 6 slope checks and 4 vertex samples per emitted quad.
  const cuts = rise <= .01 ? [9, 4] : [9, 5, 10];
  const limit = cuts.reduce((n, k) => n + 5 * (2 * k - 1), 6 + 4 * (cuts.length - 1));
  assert(calls <= limit, `repeated height probes at rise ${rise}: ${calls}`);
  geometry.dispose();
}
console.log('PASS 1 cm threshold and probe count');

const revision = process.argv[2];
if (revision) {
  // Expose the real terrain builder to this test only. Both strips use the
  // same emitted surface, startup cache, paths, lift and dependencies.
  const source = execFileSync('git', ['show', revision + ':src/roads.js'], { encoding: 'utf8' });
  const reference = new URL('../src/roads.js?reference', import.meta.url).href;
  const terrain = new URL('../src/surroundings.js', import.meta.url).href;
  const hook = registerHooks({
    load(url, context, next) {
      if (url === reference) return { format: 'module', source, shortCircuit: true };
      const loaded = next(url, context);
      if (url === terrain) loaded.source += '\nexport { terrainGeometry };';
      return loaded;
    },
  });
  const { pathStrip: original } = await import(reference);
  const { renderedTerrainY, terrainGeometry } = await import(terrain);
  hook.deregister();
  terrainGeometry().dispose();
  const roads = [...SITE.east.paths, ...SITE.east.access].filter(isVehicleWay);
  function build(strip) {
    let calls = 0;
    const ground = (x, z) => { calls++; return renderedTerrainY(x, z); };
    const start = performance.now();
    const meshes = roads.map(r => strip(r, left, right, SITE.east.pathLift, ground, false, renderedTerrainY.grid()));
    return { meshes, calls, ms: performance.now() - start };
  }
  const times = new Map([[original, []], [pathStrip, []]]);
  for (let round = 0; round < 8; round++) {
    const [before, after] = round % 2 ? [build(pathStrip), build(original)].reverse() : [build(original), build(pathStrip)];
    if (!round) {
      let triangles = 0;
      for (const [i, mesh] of after.meshes.entries()) {
        for (const key of ['position', 'normal', 'uv']) {
          assert.deepEqual(mesh.attributes[key].array, before.meshes[i].attributes[key].array);
        }
        triangles += mesh.attributes.position.count / 3;
      }
      console.log(roads.length, 'roads,', triangles, 'identical triangles. Height calls:', before.calls, '->', after.calls);
      assert(after.calls < before.calls);
    } else {
      times.get(original).push(before.ms);
      times.get(pathStrip).push(after.ms);
    }
    for (const mesh of [...before.meshes, ...after.meshes]) mesh.dispose();
  }
  for (const [strip, runs] of times) {
    console.log(strip === original ? revision : 'candidate', runs.sort((a,b) => a - b)[3].toFixed(2), 'ms median');
  }
}
