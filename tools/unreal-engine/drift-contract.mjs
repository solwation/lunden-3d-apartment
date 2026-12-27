// #2969: the specks under the surface of Höje å a diver sees drifting with the current (the web's #1952: src/riverdriftview.js
// RiverDriftUnder, src/riverdrift.js DriftField.particle / driftDepth / driftHash, RIVER_DRIFT.under in src/config.js), for the
// Windows game. Writes drift-contract.json; python/river_drift_under.py (BP_LundenRiverSwim's `Drift` and M_LundenRiverDriftUnder)
// reads it. `node tools/unreal-engine/drift-contract.mjs --check` fails when the web code the port follows changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { RIVER_DRIFT, SITE, PLAYER } = await import('../../src/config.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };

// What the port transcribes (hashed: a change fails --check).
const view = read('src/riverdriftview.js'), drift = read('src/riverdrift.js'), config = read('src/config.js');
const TRANSCRIBED = {
  under: hash(body(view, 'export class RiverDriftUnder {', '\n}\n')),
  dot: hash(body(view, 'function dotTexture() {', '\n}\n')),
  particle: hash(body(drift, '  particle(i, t, sc, o = {}) {', '\n  }\n')),
  depth: hash(body(drift, 'export const driftDepth =', ';\n')),
  hash: hash(body(drift, 'export function driftHash(', '\n}\n')),
  config: hash(body(config, '  under: { count:', '},\n')),
};

const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const cm = (m) => r4(m * 100);
const U = RIVER_DRIFT.under, B = SITE.bridges;
const srgb = (hex) => [(hex >> 16) & 255, (hex >> 8) & 255, hex & 255];
const contract = {
  version: 1,
  source: 'src/riverdriftview.js RiverDriftUnder, src/riverdrift.js DriftField.particle / driftDepth / driftHash, src/config.js RIVER_DRIFT.under',
  transcribed: TRANSCRIBED,
  // the field: `count` specks within `rangeCm` along the river either side of the eye's station, drifting at `speedCm`/s; lanes use
  // `laneMax` of the half width less `marginCm`, faded over `fadeCm` at the window's ends; the field's seed is 2 (riverdriftview.js)
  count: U.count, rangeCm: cm(U.range), speedCm: cm(RIVER_DRIFT.speed), laneMax: U.laneMax, marginCm: cm(U.margin), fadeCm: cm(U.fade),
  seed: 2,
  // between `topCm` under the surface and `bedCm` over the bed, the bed `edgeCm` deep at the channel's edge and `poolCm` deeper at the
  // centre line (driftDepth with SITE.bridges waterY - bedY and pool)
  topCm: cm(U.top), bedCm: cm(U.bed), edgeCm: cm(B.waterY - B.bedY), poolCm: cm(B.pool ?? 0),
  // PointsMaterial `size` with sizeAttenuation: a dot `size` × tan(fov / 2) m high at a pixel ratio of 1 (export-paddock-ponies.js heartCm)
  sizeCm: r4(U.size * Math.tan(PLAYER.fov * Math.PI / 360) * 100),
  alpha: U.alpha, pale: srgb(U.color), silt: U.silt, siltColor: srgb(U.siltColor), bobCm: cm(U.bob), bobHz: U.bobHz, night: U.night,
};

const out = new URL('./drift-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('drift-contract.json is stale: run node tools/unreal-engine/drift-contract.mjs and look at the port again'); process.exit(1); }
  console.log('drift-contract.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log('wrote drift-contract.json');
}
