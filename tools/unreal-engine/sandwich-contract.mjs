// The web's sandwich for the Windows game (#2916, part of #2641). Writes sandwich-contract.json from src/cooking.js
// (dispense, dab, spread, slice, cut, addTopping, eat), src/config.js ITEMS / LIFE / LIFE_FOOD and src/tasks.js
// (makeSandwich prep / eat). build_sandwich.py reads it together with measurements.json (the carry items by store type).
// `node tools/unreal-engine/sandwich-contract.mjs --check` fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { EGG, ITEMS, LIFE } from '../../src/config.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const cooking = read('src/cooking.js');
const sources = { 'src/cooking.js': hash(cooking), 'src/lifemodels.js': hash(read('src/lifemodels.js')), 'tools/unreal-engine/sandwich-contract.mjs': hash(read('tools/unreal-engine/sandwich-contract.mjs')) };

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
  // #3156: the fried egg in the hand onto the bread (addTopping), cooked first; it moves into the bread's parts
  eggCooked: "if (I.def(c.held).needsCooking && !c.held.machine.cooked) return I.def(c.held).cookText ?? 'Stek ägget först';",
  eggPart: "if (top.type === 'friedEgg' || top.type === 'sausage') part.machine = { cook: top.machine.cook, cooked: true };",
  eggStat: "else if (parts.some((p) => p.type !== 'butter')) life.bump('sandwiches', 1, name);",
};
for (const [what, line] of Object.entries(LINES)) if (!cooking.includes(line)) throw new Error(`src/cooking.js changed its ${what}: ${line}`);
const tasksJs = read('src/tasks.js');
if (!tasksJs.includes("const sandwich = (data.type ?? item?.type) === 'breadSlice' && (data.parts ?? item?.parts)?.length > 0;")) throw new Error('src/tasks.js changed its sandwich rule');

// #3156: the egg on the bread is src/eggmodels.js friedEgg at its cooked look (white #fff6d7, yolk #e9a827, the yolk
// flattened to .44), laid on top of the layers before it (src/lifemodels.js sandwichLayers)
const eggs = read('src/eggmodels.js'), layers = read('src/lifemodels.js');
for (const line of ["lerp(new THREE.Color(0xfff6d7), t)", "lerp(new THREE.Color(0xe9a827), t)", 'yolk.scale.y = .44;'])
  if (!eggs.includes(line)) throw new Error(`src/eggmodels.js changed the fried egg: ${line}`);
if (!layers.includes("} else if (p.type === 'friedEgg') {")) throw new Error('src/lifemodels.js no longer lays a fried egg on the bread');
// #2341: several slices on the board's and the plates' spots (src/lifemodels.js board / plate anchors, ITEMS carrier order),
// the board's slices pushed onto a plate (cooking.js pushSlices: spot 0 is the workpiece and stays) and food on a carrier
// leaving it used (life.js)
for (const line of ['const anchors = [anchor(g, -0.03, t, -0.068)];', 'anchors.push(anchor(g, -0.135 + (k % 4) * 0.075 + Math.floor(k / 4) * 0.035, t + 0.0005, 0.005 + Math.floor(k / 4) * 0.06));',
  'const anchors = [anchor(g, 0, 0.007, 0)];', 'for (let k = 0; k < 5; k++) { const a = (k / 5) * Math.PI * 2; anchors.push(anchor(g, Math.cos(a) * 0.065, 0.008, Math.sin(a) * 0.065, -a)); }'])
  if (!layers.includes(line)) throw new Error(`src/lifemodels.js changed a carrier's spots: ${line}`);
for (const line of ['const slices = I.children(c.held).filter((k) => k.place.slot > 0);', "if (!slices.length) return 'Det finns inga skivor på brädan';"])
  if (!cooking.includes(line)) throw new Error(`src/cooking.js changed pushSlices: ${line}`);
const lifeJs = read('src/life.js');
if (!lifeJs.includes("if (par?.clean === 'clean') this.items.set(par, { clean: 'used' }); } // food on a plate / the board: used (#383)"))
  throw new Error('src/life.js changed the used carrier rule');
const r2 = (v) => Math.round(v * 100) / 100;
const ue = (x, y, z) => [r2(100 * x), r2(100 * z), r2(100 * y)]; // web (m) -> Unreal (cm): x, z, y (coordinates.mjs)
const boardSpots = [ue(-0.03, 0.022, -0.068), ...Array.from({ length: 8 }, (_, k) => ue(-0.135 + (k % 4) * 0.075 + Math.floor(k / 4) * 0.035, 0.0225, 0.005 + Math.floor(k / 4) * 0.06))];
const plateSpots = [ue(0, 0.007, 0), ...Array.from({ length: 5 }, (_, k) => { const a = (k / 5) * Math.PI * 2; return ue(Math.cos(a) * 0.065, 0.008, Math.sin(a) * 0.065); })];
const I = ITEMS;
const contract = {
  formatVersion: 1, sources,
  types: { bag: 'breadBag', butter: 'butter', cheese: 'cheese', cucumber: 'cucumber', knife: 'knife', butterKnife: 'butterKnife', slicer: 'cheeseSlicer', board: 'board' },
  bag: { slices: I.breadBag.amount }, butter: { g: I.butter.amount, dab: LIFE.butter.g }, cheese: { g: I.cheese.amount, slice: I.cheese.slice.g },
  cucumber: { g: I.cucumber.amount, cut: I.cucumber.cut.g, end: I.cucumber.cut.end }, bites: I.breadSlice.bites, maxLayers: LIFE.sandwich.max,
  dirty: 2, // items.js clean 'dirty' (dishes-contract levels)
  board: { slots: I.board.carrier.slots, spots: boardSpots, pushFrom: 1 }, plate: { slots: I.plate.carrier.slots, spots: plateSpots },
  egg: { whiteCm: 100 * EGG.whiteRadius, yolkCm: 100 * EGG.yolkRadius, white: 'fff6d7', yolk: 'e9a827', yolkFlat: 0.44 }, // #3156
  texts: {
    bagEmpty: 'Brödpåsen är tom', butterEmpty: 'Smöret är slut', cheeseEmpty: 'Osten är slut',
    cucumberEnd: 'Bara gurkänden är kvar – släng den', loaded: 'Det är redan smör på smörkniven', unloaded: 'Ta smör på smörkniven först',
    buttered: 'Det är redan smör på brödskivan', under: 'Smöret ska ligga under pålägget', full: 'Mackan rymmer inte mer',
    noBread: 'Ta en brödskiva först',
    boardFull: I.board.carrier.fullText, plateFull: I.plate.carrier.fullText, noSlices: 'Det finns inga skivor på brädan', // #2341
    eggRaw: 'Stek ägget först', // #3156: friedEgg has no cookText
  },
  goals: { prep: { task: 'makeSandwich', goal: 'prep' }, eat: { task: 'makeSandwich', goal: 'eat' } },
};
const output = new URL('./sandwich-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Sandwich contract is out of date: run node tools/unreal-engine/sandwich-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`sandwich-contract: ${contract.bag.slices} slices, ${contract.bites} bites, butter ${contract.butter.dab} g, cheese ${contract.cheese.slice} g, cucumber ${contract.cucumber.cut} g`);
