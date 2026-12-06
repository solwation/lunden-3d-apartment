// The web's own statistics and medal tiers for the Windows game (#2644, part of #2343).
// Writes stats-contract.json from src/medalcatalog.js (every medal, its counter and the counter value of each of its
// MAX_LEVEL levels from thresholdOf) and the stat rows of src/stats.js statRows that the Windows game can count today.
// build_stats.py reads the JSON; `node tools/unreal-engine/stats-contract.mjs --check` fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { MEDALS, MAX_LEVEL, thresholdOf, levelOf } from '../../src/medalcatalog.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/medalcatalog.js', 'src/stats.js', 'src/main.js', 'tools/unreal-engine/stats-contract.mjs'];
const sources = Object.fromEntries(files.map(path => [path, hash(read(path))]));

const medals = MEDALS.map(m => {
  const thresholds = Array.from({ length: MAX_LEVEL }, (_, i) => thresholdOf(m, i + 1));
  thresholds.forEach((t, i) => { if (levelOf(m, t) !== i + 1) throw new Error(`${m.id}: level ${i + 1} is not reached at ${t}`); });
  return { id: m.id, counter: m.counter, name: m.name, unit: m.unit, secret: !!m.secret, thresholds };
});

// The rows of src/stats.js statRows whose counters the Windows game counts (the label without its emoji). A counter is
// raised by the same use as on the web (src/main.js): `doors` when a door opens (useDoor, not a visited flat's door),
// `taps` when a tap is turned on, `lights` when a room switch turns on, `fridge` when the fridge or freezer opens.
// `cabinets` (cupboards, drawers and window sashes opening, the web's Openable kind 'cabinet') is counted too but, as
// on the web, has no row and no medal.
const ROWS = [['🚪', 'Dörrar öppnade', 'doors'], ['💧', 'Kranar påslagna', 'taps'],
  ['🍗', 'Kylskåpet öppnat', 'fridge'], ['💡', 'Lampor tända', 'lights']];
const stats = read('src/stats.js');
const rows = ROWS.map(([icon, label, counter]) => {
  if (!stats.includes(`['${icon} ${label}', \`\${stats.${counter}}\`]`)) throw new Error(`src/stats.js has no row ${label} for ${counter}`);
  return { label, counter };
});
const main = read('src/main.js');
for (const rule of ["if (opening) bump('doors', 1, idOf(door));", "if (thing.isOpen) bump('taps', 1, idOf(thing));",
  "if (thing.isOpen && !thing.unit) bump('lights', 1, idOf(thing));", "if (thing.isOpen) bump('fridge', 1, idOf(thing));",
  "if (thing.isOpen) bump('cabinets', 1, idOf(thing));"])
  if (!main.includes(rule)) throw new Error(`src/main.js no longer counts with: ${rule}`);

// toLocaleDateString('sv-SE', { day: 'numeric', month: 'short', year: 'numeric' }), as src/medals.js shows a level's day
const months = Array.from({ length: 12 }, (_, i) => new Date(Date.UTC(2026, i, 15)).toLocaleDateString('sv-SE', { month: 'short', timeZone: 'UTC' }));

const contract = { formatVersion: 1, sources, maxLevel: MAX_LEVEL, medals, rows, months };
const output = new URL('./stats-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Stats contract is out of date: run node tools/unreal-engine/stats-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`stats-contract: ${medals.length} medals, ${rows.length} rows`);
