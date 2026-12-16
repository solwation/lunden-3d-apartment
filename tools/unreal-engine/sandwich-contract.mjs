// The web's sandwich for the Windows game (#2916, part of #2641). Writes sandwich-contract.json from src/cooking.js
// (dispense, dab, spread, slice, cut, addTopping, eat), src/config.js ITEMS / LIFE / LIFE_FOOD and src/tasks.js
// (makeSandwich prep / eat). build_sandwich.py reads it together with measurements.json (the carry items by store type).
// `node tools/unreal-engine/sandwich-contract.mjs --check` fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { ITEMS, LIFE } from '../../src/config.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const cooking = read('src/cooking.js');
const sources = { 'src/cooking.js': hash(cooking), 'tools/unreal-engine/sandwich-contract.mjs': hash(read('tools/unreal-engine/sandwich-contract.mjs')) };

// The lines of src/cooking.js the port follows; a change there must be looked at again.
const LINES = {
  dispense: 'I.consume(c.target, 1);',
  dab: 'const got = I.consume(c.target, LIFE.butter.g);',
  dabDirty: "I.set(c.held, { machine: { load: got, loadType: c.target.type }, clean: 'dirty' });",
  under: "if (c.target.parts.length) return 'Smöret ska ligga under pålägget';",
  slice: "I.set(c.held, { clean: 'dirty' }); // cheese on it (#383)",
  cut: "for (const t of [c.held, boardUnder(food)]) if (t && t.clean !== 'dirty') I.set(t, { clean: 'dirty' });",
  bite: 'const it = c.target, d = I.def(it), bite = d.amount / d.bites;',
  max: "if (c.target.parts.length >= LIFE.sandwich.max) return 'Mackan rymmer inte mer';",
};
for (const [what, line] of Object.entries(LINES)) if (!cooking.includes(line)) throw new Error(`src/cooking.js changed its ${what}: ${line}`);
const tasksJs = read('src/tasks.js');
if (!tasksJs.includes("const sandwich = (data.type ?? item?.type) === 'breadSlice' && (data.parts ?? item?.parts)?.length > 0;")) throw new Error('src/tasks.js changed its sandwich rule');

const I = ITEMS;
const contract = {
  formatVersion: 1, sources,
  types: { bag: 'breadBag', butter: 'butter', cheese: 'cheese', cucumber: 'cucumber', knife: 'knife', butterKnife: 'butterKnife', slicer: 'cheeseSlicer', board: 'board' },
  bag: { slices: I.breadBag.amount }, butter: { g: I.butter.amount, dab: LIFE.butter.g }, cheese: { g: I.cheese.amount, slice: I.cheese.slice.g },
  cucumber: { g: I.cucumber.amount, cut: I.cucumber.cut.g, end: I.cucumber.cut.end }, bites: I.breadSlice.bites, maxLayers: LIFE.sandwich.max,
  dirty: 2, // items.js clean 'dirty' (dishes-contract levels)
  texts: {
    bagEmpty: 'Brödpåsen är tom', butterEmpty: 'Smöret är slut', cheeseEmpty: 'Osten är slut',
    cucumberEnd: 'Bara gurkänden är kvar – släng den', loaded: 'Det är redan smör på smörkniven', unloaded: 'Ta smör på smörkniven först',
    buttered: 'Det är redan smör på brödskivan', under: 'Smöret ska ligga under pålägget', full: 'Mackan rymmer inte mer',
    noBread: 'Ta en brödskiva först', one: 'Det ligger redan en brödskiva på skärbrädan',
  },
  goals: { prep: { task: 'makeSandwich', goal: 'prep' }, eat: { task: 'makeSandwich', goal: 'eat' } },
};
const output = new URL('./sandwich-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Sandwich contract is out of date: run node tools/unreal-engine/sandwich-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`sandwich-contract: ${contract.bag.slices} slices, ${contract.bites} bites, butter ${contract.butter.dab} g, cheese ${contract.cheese.slice} g, cucumber ${contract.cucumber.cut} g`);
