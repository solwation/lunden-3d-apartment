// The web's washing up by hand for the Windows game (#2651, part of #2342; #2910: the cleanOnly stores and the rule).
// Writes dishes-contract.json from src/dishes.js (the `wash` action: something used / dirty in the hand at the running
// kitchen tap, a scrub of LIFE.wash.seconds, then clean), src/config.js LIFE.wash (seconds, the taps by name) and ITEMS
// (the types that keep a cleanliness: `clean` defined). build_dishes.py reads the JSON together with measurements.json
// (the carry items with a store type, the taps by name). `node tools/unreal-engine/dishes-contract.mjs --check` fails when
// the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { ITEMS, LIFE } from '../../src/config.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const dishesJs = read('src/dishes.js');
const sources = { 'src/dishes.js': hash(dishesJs), 'tools/unreal-engine/dishes-contract.mjs': hash(read('tools/unreal-engine/dishes-contract.mjs')) };

// The lines of src/dishes.js the port follows; a change there must be looked at again.
const LINES = {
  applies: 'applies: (c) => isWashTap(c.raw) && washable(c),',
  quiet: 'quiet: (c) => !c.raw.isOpen || isClean(c),',
  commit: "I.set(c.held, { clean: 'clean', machine: m });",
  emit: "life.emit('washed', { item: c.held, what: heldName(c), by: 'hand' });",
  washTap: 'const isWashTap = (t) => isBasinTap(t) && LIFE.wash.taps.includes(t.name);',
};
for (const [what, line] of Object.entries(LINES)) if (!dishesJs.includes(line)) throw new Error(`src/dishes.js changed its wash ${what}: ${line}`);

// items.js CLEAN: 'clean' | 'used' | 'dirty'; Unreal keeps them as 0, 1, 2 (missing = clean, as Life.restock gives)
const levels = ['clean', 'used', 'dirty'];
if (!read('src/items.js').includes("CLEAN = new Set(['clean', 'used', 'dirty'])")) throw new Error('src/items.js changed its cleanliness values');
const washable = Object.entries(ITEMS).filter(([, d]) => d.clean != null).map(([type, d]) => ({ type, name: d.name, start: d.clean }))
  .sort((a, b) => a.type.localeCompare(b.type));
if (washable.some((w) => !levels.includes(w.start))) throw new Error('An item starts with an unknown cleanliness');

// #2910: the stores that refuse a used / dirty thing ("Diska den först", life.js) while LIFE.rules.washFirst holds
const storesJs = read('src/stores.js'), lifeJs = read('src/life.js');
const refuse = "if (s.cleanOnly && LIFE.rules.washFirst && c.held?.clean && c.held.clean !== 'clean') return 'Diska den först';";
if (!lifeJs.includes(refuse)) throw new Error('src/life.js changed its cleanOnly refusal');
if (!LIFE.rules.washFirst) throw new Error('LIFE.rules.washFirst is off: the stores take dirty things');
const cleanOnly = [...storesJs.matchAll(/for \(const id of \[([^\]]*)\]\) if \(I\.store\(id\)\) I\.store\(id\)\.cleanOnly = true;|Object\.assign\(I\.store\('(\w+)'\), \{ cleanOnly: true/g)]
  .flatMap((m) => (m[1] ? [...m[1].matchAll(/'(\w+)'/g)].map((x) => x[1]) : [m[2]])).sort();
if (!cleanOnly.length) throw new Error('src/stores.js no longer marks cleanOnly stores');
sources['src/stores.js'] = hash(storesJs);

const cupsJs = read('src/cups.js');
const cupRing = cupsJs.match(/this\.ring\.visible = this\.dirty && f < ([\d.]+);/);
if (!cupRing || !cupsJs.includes('this.dirty = true;') || !cupsJs.includes('wash() { this.dirty = false; this.show(); }')
  || !cupsJs.includes("this.unwashed ? 'Diska den först'") || !dishesJs.includes('c.heldView.contents.clear(); c.heldView.heat = 0;')) {
  throw new Error('Review the Unreal coffee cup port after the web changed its dirty, wash, pour-out or cupboard behavior');
}
sources['src/cups.js'] = hash(cupsJs);

const contract = { formatVersion: 1, sources, washSeconds: LIFE.wash.seconds, taps: [...LIFE.wash.taps], levels, washable, cleanOnly,
  cupRingBelowFill: Number(cupRing[1]),
  // the task goals the web's 'washed' event completes (src/tasks.js); tasks-contract.mjs lists them under signals
  goals: [{ task: 'washDish', goal: 'wash' }, { task: 'resetKitchen', goal: 'dishes' }] };
const output = new URL('./dishes-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Dishes contract is out of date: run node tools/unreal-engine/dishes-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`dishes-contract: ${washable.length} washable types, wash ${contract.washSeconds} s at ${contract.taps.join(', ')}`);
