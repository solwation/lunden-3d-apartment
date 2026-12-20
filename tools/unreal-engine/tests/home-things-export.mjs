// #2857, #2861, #2862, #2907: the things main.js builds next to the world are in an export of L1007, at their web home places.
// node tools/unreal-engine/tests/home-things-export.mjs EXPORT_DIR
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { TOYS, LEVELS, AIRFRYER, FRIES, OVEN_TRAY } = await import('../../../src/config.js');
const { cookRate } = await import('../../../src/cookrules.js');
const dir = process.argv[2];
assert.ok(dir, 'give the export directory');
const measurements = JSON.parse(fs.readFileSync(path.join(dir, 'measurements.json'), 'utf8'));
const items = new Map(measurements.furnishing.items.map((i) => [i.id, i]));
const glb = fs.readFileSync(path.join(dir, 'l1007.glb')), doc = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString('utf8'));
const nodes = doc.nodes.map((n) => n.name);
const W = TOYS.wands, cold = ['furn_fridge_chicken', 'furn_freezer_fishfingers', 'furn_freezer_fries', ...[0, 1, 2, 3].map((i) => `furn_fridge_beer_${i}`)];
const ids = ['furn_wand_0', 'furn_wand_1', 'furn_wand_2', 'furn_unicorn_headband', 'furn_airfryer', 'furn_airfryer_basket', 'furn_dishcloth', ...cold];
for (const id of ids) {
  assert.ok(items.has(id), `${id} is missing from measurements.json`);
  assert.ok(nodes.some((n) => n === id || n?.startsWith(`${id}__`)), `${id} is missing from l1007.glb`);
}
const at = (id) => items.get(id).web.position, near = (a, b, what) => assert.ok(Math.abs(a - b) < 0.002, `${what}: ${a} != ${b}`);
W.z.forEach((z, i) => { near(at(`furn_wand_${i}`)[2], z, `wand ${i} z`); near(at(`furn_wand_${i}`)[1], LEVELS[W.level].floor + W.y - 0.17, `wand ${i} y`); });
near(at('furn_airfryer')[0], AIRFRYER.x, 'air fryer x'); near(at('furn_airfryer')[2], AIRFRYER.z, 'air fryer z');
const fryer = measurements.interaction.airFryer;
assert.equal(fryer.basket, 'furn_airfryer_basket');
assert.equal(fryer.cycleSeconds, AIRFRYER.seconds);
assert.equal(fryer.slideSeconds, AIRFRYER.basket.in);
assert.equal(fryer.fish.rate, AIRFRYER.rate);
near(Math.hypot(...fryer.out.map((cm, i) => (cm - fryer.home[i]) / 100)), AIRFRYER.basket.out, 'basket travel');
assert.ok(fryer.handle.centre[2] < fryer.panel.centre[2] && fryer.fish.location[2] > 0);
for (const id of [...cold, 'furn_dishcloth']) assert.ok(at(id)[0] > 3.3 && at(id)[1] > 0.1 && at(id)[1] < 2.1, `${id} stands in the kitchen: ${at(id)}`);
// the air fryer is off: no part of it may glow (its display's emissive mask does not travel)
for (const n of doc.nodes) if (n.name?.startsWith('furn_airfryer') && n.mesh != null) for (const p of doc.meshes[n.mesh].primitives) {
  assert.ok(!(doc.materials[p.material]?.emissiveFactor ?? []).some((v) => v > 0), `${n.name} glows while the air fryer is off`);
}
// #2847: the chicken and the beers are taken like the remote (carry items with a held pose and a grab box)
const carried = new Map(measurements.interaction.carry.items.map((i) => [i.id, i]));
for (const id of ['furn_fridge_chicken', 'furn_dishcloth', ...[0, 1, 2, 3].map((i) => `furn_fridge_beer_${i}`)]) { // (#2901: the dishcloth)
  const c = carried.get(id);
  assert.ok(c?.held && c.grab?.half?.every((v) => v > 1), `${id} is not a carry item`);
}
const fries = fryer.fries, bag = carried.get(fries.bag);
assert.equal(fries.bag, 'furn_freezer_fries');
assert.ok(bag?.pocketable && bag.held?.location.length === 3 && bag.hand);
assert.deepEqual([fries.portions, fries.pour, fries.capacity, fries.serving, fries.golden, fries.burnAt, fries.burnt, fries.rate],
  [FRIES.portions, FRIES.portion, FRIES.portion * FRIES.max, FRIES.bunch, FRIES.golden, FRIES.burnAt, FRIES.burnt, cookRate('fries', 'airfryer')]);
assert.equal(fries.heap.length, fries.capacity);
assert.equal(fries.bunch.sticks.length, FRIES.bunch);
assert.ok(fries.bunch.held.hand && fries.bunch.half.every((v) => v > 0));
for (const stick of [...fries.heap, ...fries.bunch.sticks]) {
  assert.ok(stick.centre.every(Number.isFinite) && Object.values(stick.axes).flat().every(Number.isFinite));
  near(stick.size[1] / 100, FRIES.t, 'fry thickness');
  near(stick.size[2] / 100, FRIES.t, 'fry thickness');
}
const fish = measurements.interaction.hob?.fish; // #2847: one fish finger waits in the pack, with its held pose and pack box
assert.ok(fish?.parts?.length && fish.held?.hand && fish.count === 15 && fish.pack === 'furn_freezer_fishfingers' && fish.packPick.halfCm.every((v) => v > 1),
  `the fish finger row is incomplete: ${JSON.stringify(fish)?.slice(0, 300)}`);
// #2872: the oven tray is a carry item at home on the oven's rack, and the oven's rows name it, the door and the chicken
const tray = carried.get('furn_oven_tray'), oven = measurements.interaction.oven;
assert.ok(tray?.held && tray.grab?.half?.[0] > 10 && !tray.pocketable, `the oven tray is not a carry item: ${JSON.stringify(tray)?.slice(0, 200)}`);
assert.ok(oven?.tray === 'furn_oven_tray' && oven.chicken?.skins?.length === 2 && oven.fish?.rate > 0
  && measurements.interaction.storage.some((r) => r.id === oven.door), `the oven rows are incomplete: ${JSON.stringify(oven)?.slice(0, 300)}`);
assert.equal(oven.fries.rate, cookRate('fries', 'oven'));
assert.ok(oven.fries.rate < fries.rate && oven.fries.offset.length === 3 && oven.fries.offset.every(Number.isFinite));
for (const stick of fries.heap) {
  const centre = stick.centre.map((v, i) => v + oven.fries.offset[i]);
  assert.ok(Math.abs(centre[0] / 100) < OVEN_TRAY.w / 2 && Math.abs(centre[1] / 100) < OVEN_TRAY.d / 2 && centre[2] > 0,
    `fries must sit inside the oven tray: ${centre}`);
}
console.log(`HOME_THINGS_EXPORT_OK ${ids.length} things`);
