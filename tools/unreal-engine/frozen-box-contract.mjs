// #3172: the frozen-meal cartons opening for the Windows game (src/frozenmealmodels.js box().show, src/icecreammodels.js
// buildIceCreamBox show, src/microwave.js nameHeated). Writes frozen-box-contract.json; build_frozen_meals.py reads it.
// `node tools/unreal-engine/frozen-box-contract.mjs --check` fails when the web changed.
//
// An open box (pkg not closed: Unreal's box outside the freezer) turns its lid, hinged along the far (+x) edge, by
// `lidRadians` about the web's z axis and shows its wrapped pieces left: piece i < amount at the slot box() gives it (stacked
// in layers along y, the Gorby's two by two across z). The slots are the web's piece origins in the box's own frame, in
// Unreal cm ([x, z, y] x 100, coordinates.mjs). The ice cream box shows miniature stand-in cones that Unreal does not have:
// only its lid turns. A warmed piece's name gets " (het)" / " (bränd)" after its hot name (nameHeated).
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { FROZEN_MEALS } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const files = ['src/frozenmealmodels.js', 'src/icecreammodels.js', 'src/microwave.js', 'tools/unreal-engine/frozen-box-contract.mjs'];
const sources = Object.fromEntries(files.map(path => [path, createHash('sha256').update(read(path)).digest('hex')]));

// the transcribed lines: each must still read so in the web
const rules = {
  'src/frozenmealmodels.js': ['hinge.rotation.z = open ? -1.9 : 0;', 'const t = 0.003,',
    'const pieces = [], [pl, ph, pw] = P.piece, across = Math.max(1, Math.floor((W - 0.01) / pw));',
    'p.position.set(0, t + layer * (ph + 2 * P.film), across > 1 ? (col - (across - 1) / 2) * (pw + 0.004) : 0);',
    "pieces.forEach((p, i) => { p.visible = open && i < item.amount; });"],
  'src/icecreammodels.js': ['hinge.rotation.z = open ? -1.9 : 0;'],
  'src/microwave.js': ["const w = it.machine.burnt ? 'bränd' : it.machine.hot ? 'het' : 'varm';", 'return `${base ?? I.defs[type].name} (${w})`;',
    'if (I.defs[type].hotName && !it.machine.hot && !it.machine.burnt) return base;'],
};
for (const [path, lines] of Object.entries(rules))
  for (const line of lines) if (!read(path).includes(line)) throw new Error(`${path} no longer has: ${line}`);

const t = 0.003;
const boxes = Object.fromEntries(['billys', 'gorbys'].map(kind => {
  const P = FROZEN_MEALS[kind], W = P.box[2], [, ph, pw] = P.piece, across = Math.max(1, Math.floor((W - 0.01) / pw));
  const slots = Array.from({ length: P.count }, (_, i) => {
    const layer = Math.floor(i / across), col = i % across;
    return webToUnrealRounded([0, t + layer * (ph + 2 * P.film), across > 1 ? (col - (across - 1) / 2) * (pw + 0.004) : 0]);
  });
  return [kind, { slots }];
}));

const contract = { formatVersion: 1, kind: 'lunden-frozen-box-contract', sources, lidRadians: -1.9, boxes,
  heatWords: { hot: 'het', burnt: 'bränd' } };
const output = new URL('./frozen-box-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Frozen box contract is out of date: run node tools/unreal-engine/frozen-box-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`frozen-box-contract: ${Object.keys(boxes).length} boxes`);
