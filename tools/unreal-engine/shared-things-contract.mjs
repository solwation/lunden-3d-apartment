// #3343: the room ids of the weapons and tools the web shares (#1975, src/main.js thingShare.register) for the Unreal port
// (python/shared_thing_ids.py, python/build_shared_things.py). From the real web code:
//   * the weapon groups: main.js registers ['s', [saber]], ['b', toys.blasters], ['w', toys.wands], ['f', [toys.flashlight]],
//     ['a', [bow]], ['h', [harpoon]], ['k', [binoculars]] and ['c', elCabinet.cans], each list in its own order; the line is
//     checked here, so a changed group or order fails this script until shared_thing_ids.py RULES follow it;
//   * the rifle: one of world.things (furniture.js buildFurniture's `things`, main.js register(`t${i}`)), so its room id is
//     `t<its index>`; buildFurniture runs here with a DOM that draws nothing;
//   * #3352: the secretary's trinkets in its drawers and the owl and the cactus on its top, likewise `t<index>`, by the carry
//     ids of export-secretary.js secretaryThingIds. The finds of the hidden drawer (#2837) stay local: secretary_hand.py shows
//     one at a time, which a shared take or put of another find would contradict.
//   node tools/unreal-engine/shared-things-contract.mjs [--check]
import fs from 'node:fs';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const context = () => new Proxy({}, { get: (_, k) => (['createRadialGradient', 'createLinearGradient', 'createPattern'].includes(k)
  ? () => ({ addColorStop() {} }) : ['getImageData', 'createImageData'].includes(k)
    ? (w = 1, h = 1) => ({ data: new Uint8ClampedArray(4 * Math.max(1, w | 0) * Math.max(1, h | 0)) })
    : k === 'measureText' ? () => ({ width: 1 }) : () => {}), set: () => true });
const element = () => ({ width: 0, height: 0, style: {}, getContext: context, addEventListener() {}, removeEventListener() {}, setAttribute() {} });
globalThis.document ??= { createElement: element, createElementNS: element };
globalThis.Image ??= class { addEventListener() {} set src(v) {} };
const { buildFurniture } = await import('../../src/furniture.js');
const { secretaryThingIds } = await import('./export-secretary.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const GROUPS = "for (const [g, list] of [['s', [saber]], ['b', toys.blasters], ['w', toys.wands], ['f', [toys.flashlight]], ['a', [bow]], "
  + "['h', [harpoon]], ['k', [binoculars]], ['c', elCabinet.cans]])\n  list.forEach((it, i) => { if (it) thingShare.register(`${g}${i}`, it); });";
const main = read('src/main.js');
if (!main.includes(GROUPS)) throw new Error('main.js #1975 weapon groups changed: follow them in python/shared_thing_ids.py RULES');
if (!main.includes("things.forEach((it, i) => { if (it.constructor.name === 'Glass') thingShare.register(`t${i}`, it, glassShare); else thingShare.register(`t${i}`, it); });"))
  throw new Error('main.js #1976 t<i> registration changed');
if (!read('src/world.js').includes('things: furniture.things,')) throw new Error('world.things is no longer furniture.things');
const things = buildFurniture().things;
const rifle = things.findIndex((t) => t.kind === 'rifle');
if (rifle < 0 || things.filter((t) => t.kind === 'rifle').length !== 1) throw new Error('furniture.js has not exactly one rifle thing');
const secretary = {};
for (const [t, id] of secretaryThingIds({ things })) if (!t.secret) secretary[id] = `t${things.indexOf(t)}`;
if (Object.keys(secretary).length !== 13) throw new Error('Expected the secretary\'s 11 drawer trinkets, its owl and its cactus');
const contract = {
  issue: 3343,
  groups: { saber: 's', blasters: 'b', wands: 'w', flashlight: 'f', bow: 'a', harpoon: 'h', binoculars: 'k', sprayCans: 'c' },
  rifle: { id: 'furn_rifle', thing: rifle, room: `t${rifle}` },
  secretary, // #3352
  things: things.length,
};
const out = new URL('./shared-things-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(out) || fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') !== text)
    throw new Error('shared-things-contract.json is stale: run node tools/unreal-engine/shared-things-contract.mjs');
} else fs.writeFileSync(out, text);
console.log(`shared things: rifle ${contract.rifle.room} of ${things.length} things`);
