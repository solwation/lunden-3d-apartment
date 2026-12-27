// #2752: the web's curtain draught (src/curtainwind.js, #2198) for the Unreal port, read from the web's own modules.
// Writes tools/unreal-engine/curtain-wind-params.json:
// - `wind`: src/config.js CURTAIN_WIND and WIND.power (the site wind's speed → power curve, src/windsim.js windPower);
// - `curtains`: per L1007 curtain (furnishing.curtains id = CURTAINS materialId) its rail top y and drop (m, the web's
//   Curtain yTop and yTop - y0), the room direction along z (CurtainDraught uCtSpan.z = -curtain.out) and the openings
//   that feed it: the web's own windowsFor over the window sashes (pivot) and the exterior doors (hinge) of
//   measurements.json, which are the positions of world.lids 'fönstret' and world.doors exterior in the web;
// - `cases`: curtainSway's answers (t, strength, h, x, len → z, x), which python/curtain_wind.py's mirror is checked with.
//
//   node tools/unreal-engine/export-curtain-wind.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'curtain-wind-params.json');
const MEASUREMENTS = path.join(root, 'unreal/Lunden/Import/measurements.json');
const { CURTAIN_WIND, CURTAINS, LEVELS, WIND } = await import(pathToFileURL(path.join(root, 'src/config.js')).href);
const { windowsFor, curtainSway, curtainWindStrength } = await import(pathToFileURL(path.join(root, 'src/curtainwind.js')).href);

const m = JSON.parse(fs.readFileSync(MEASUREMENTS, 'utf8'));
const items = [];
for (const w of m.windows) for (const s of w.sashes) {
  const [x, y, z] = s.pivot.web; items.push({ id: s.id, kind: 'window', pos: { x, y, z } });
}
for (const d of m.doors) {
  if (d.zone !== 'l1007' || d.kind !== 'swing' || d.name !== 'ytterdörren') continue; // src/world.js door.exterior
  const [x, , z] = d.hinge.web; items.push({ id: d.id, kind: 'door', pos: { x, y: LEVELS[d.level].floor, z } });
}
const curtains = CURTAINS.map((spec) => {
  const fl = LEVELS[spec.level].floor, top = fl + spec.top, y0 = fl + spec.drop;
  const out = spec.out ?? (spec.facade === 'south' ? 1 : -1);
  return { id: spec.materialId, level: spec.level, railY: top, drop: top - y0, room: -out,
    openings: windowsFor(spec, fl, items).map((w) => w.id) };
});

const cases = [];
for (let i = 0; i < 48; i++) {
  const t = 0.37 + i * 1.913, strength = curtainWindStrength((i % 5) / 4, (i % 7) / 6), h = (i % 9) / 8;
  const x = -0.5 + (i % 11) * 0.61, len = [0.51, 2.34, 2.74, 2.94][i % 4];
  const s = curtainSway(t, strength, h, x, len);
  cases.push([t, strength, h, x, len, s.z, s.x]);
}

const r = (v) => (typeof v === 'number' ? Number(v.toPrecision(12)) : v);
const params = JSON.parse(JSON.stringify({
  formatVersion: 1,
  kind: 'lunden-curtain-wind',
  generator: 'tools/unreal-engine/export-curtain-wind.mjs',
  source: 'src/curtainwind.js (CurtainDraught, windowsFor, curtainSway), src/config.js CURTAIN_WIND, CURTAINS, WIND.power',
  units: { length: 'm, web scene (x east, y up, z south)', time: 's' },
  wind: CURTAIN_WIND,
  power: WIND.power,
  curtains,
  columns: ['t', 'strength', 'h', 'x', 'len', 'z', 'dx'],
  cases,
}, (_, v) => r(v)));

const text = JSON.stringify(params, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (have !== text) { console.error(`export-curtain-wind: ${path.relative(root, OUT)} is stale; run without --check`); process.exit(1); }
  console.log('export-curtain-wind: curtain-wind-params.json is current');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`export-curtain-wind: wrote ${path.relative(root, OUT)} (${curtains.length} curtains, ${cases.length} cases)`);
}
