import assert from 'node:assert/strict';
import fs from 'node:fs';
import { CORE_A, CORE_B, CORE_C, GARAGE } from '../../../src/config.js';
import { Core } from '../../../src/core.js';
import { CoreHouse } from '../../../src/corehouse.js';
import { Garage } from '../../../src/garage.js';
import { Player } from '../../../src/player.js';
import { garageExposureContract } from '../export-garage-lighting.js';
import { webToUnreal } from '../coordinates.mjs';
import { validate } from '../json-schema.mjs';

// The constructors make labels while building the real stair and doorway geometry.
globalThis.document = { createElement: () => {
  const canvas = { width: 0, height: 0 };
  const ctx = new Proxy({
    canvas, measureText: text => ({ width: text.length * 12 }),
    getImageData: (_x, _y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} })
  }, { get: (o, key) => key in o ? o[key] : () => {} });
  canvas.getContext = () => ctx;
  return canvas;
} };

const own = new Core(), core = new Core();
const parts = [CORE_A, CORE_B, CORE_C].map(spec => new CoreHouse(spec));
parts.forEach(part => core.attach(part));
const garage = Object.create(Garage.prototype);
const player = Object.create(Player.prototype);
player.world = { core, garage };
const contract = garageExposureContract(core);
const schema = JSON.parse(fs.readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));
assert.deepEqual(validate(contract, { ...schema.properties.site.properties.garageExposure, $defs: schema.$defs }), []);

const insideCore = (p, volume) => volume.boxes.some(({ min, max, includeMin }) =>
  p.every((v, i) => (includeMin[i] ? v >= min[i] : v > min[i]) && v < max[i]));
const insideGarage = ([x, y]) => contract.garage.some(({ min, max }) => x >= min[0] && x <= max[0] && y >= min[1] && y <= max[1]);
const feetLimit = GARAGE.floor + GARAGE.exposure.feetAboveFloor;
let checks = 0;
const probe = (x, y, z) => {
  const p = webToUnreal([x, y, z]);
  const here = { x, y, z };
  player.pos = here;
  for (const [i, source] of [own, ...parts].entries()) {
    const expected = y < feetLimit && source.contains(x, z, y);
    const exported = insideCore(p, contract.cores[i]);
    assert.equal(exported, expected, JSON.stringify({ here, house: contract.cores[i].house }));
    checks++;
  }
  assert.equal(insideGarage(p), garage.inside(x, z), JSON.stringify(here));
  const below = p[2] < contract.feetBelowCm && (insideGarage(p) || contract.cores.some(row => insideCore(p, row)));
  assert.equal(below, player.below || (player.inCore && y < feetLimit), JSON.stringify(here));
  checks += 2;
};

const edge = 0.00001;
const points = (low, high) => [low - edge, low, low + edge, (low + high) / 2, high - edge, high, high + edge];
for (const rect of GARAGE.rects) {
  for (const x of points(rect.x0, rect.x1)) for (const z of points(rect.z0, rect.z1)) {
    for (const y of [GARAGE.floor, feetLimit - edge, feetLimit, feetLimit + edge, 0]) probe(x, y, z);
  }
}
for (const { boxes } of core.garageExposureBoxes(feetLimit)) {
  for (const { min, max } of boxes) {
    for (const x of points(min[0], max[0])) for (const y of points(min[1], max[1])) {
      for (const z of points(min[2], max[2])) probe(x, y, z);
    }
  }
}
for (const [x, y, z, under] of [[-71, -3, 44, 0], [-70.5, -3, 44, 0], [-67, -3, 44, .46], [-63, -3, 44, .92],
  [-67, 0, 44, 0], [-39.4, -3, 5.6, .92], [2.5, 0, 8.2, 0]]) {
  const u = webToUnreal([x, y, z]);
  const applies = u[2] < contract.feetBelowCm && (insideGarage(u) || contract.cores.some(row => insideCore(u, row)));
  const target = applies ? contract.dim * Math.min(1, Math.max(0, (u[0] - contract.entranceXCm) / contract.entranceLengthCm)) : 0;
  assert.ok(Math.abs(target - under) < 1e-10);
}

if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(contract, null, 2) + '\n');
console.log(`Garage exposure contract: ${checks} source comparisons, ${contract.garage.length} garage rectangles, ${contract.cores.map(c => c.boxes.length).join('/')} core volumes.`);
