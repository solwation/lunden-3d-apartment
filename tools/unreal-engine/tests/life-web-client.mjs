// #2341: a web player of the shared kitchen for SharedLifeTests, driven through the web's own code: src/items.js Items with
// the stock of the board, the bread bag, the hot-dog buns and the sausage pack in their stock places (src/config.js
// LIFE_FOOD / LIFE_TOOLS), shared by src/lifeshare.js LifeShare as main.js wires it (ghosts.onKitchen -> receive, update
// every frame). No three.js: the 3D side only shows what Items holds.
//   node tools/unreal-engine/tests/life-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "move": [id, place] } (Items.move, the web's put / take: a place as items.js has it),
//   { "create": [type, place, props?] } (a new instance, such as a bread slice on the board), { "set": [id, fields] }
//   (Items.set: a topping in `parts`, a bite's amount), { "remove": id } (eaten up), { "leave": 1 }
// #2341: the three plates (LIFE_TOOLS.stock ['plate', 'plates', 0 … 2]) and the toaster's two slots (src/toaster.js) too.
// #2341: the kettles' grates (src/sausages.js), the frying pan (src/eggs.js), the oven tray and the air fryer's basket
// (src/cookstores.js) for the sausages.
// #2341: the top freezer drawer (freezerDrawer4) with the Billys and Gorby's boxes (LIFE_FOOD.stock) for the frozen meals,
// and the drawer under it (freezerDrawer3) with the ice cream box for the cones.
// stdout, one JSON per line: { "welcome": id }, then after every `li` message from the room and every move of ours
//   { "items": { id: record }, "synced": bool } (items.js record: what this web player sees; synced: the room has all our
//   changes), { "live": true } once the kitchen is shared.
import readline from 'node:readline';
import { ITEMS } from '../../../src/config.js';
import { Items } from '../../../src/items.js';
import { LifeShare } from '../../../src/lifeshare.js';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const items = new Items(ITEMS);
for (const [id, slots] of [['boardRack', 1], ['pantry', 4], ['fridge', 12], ['plates', 3], ['toaster', 2],
  ['grillGrate', 4], ['kettleGrate', 4], ['fryingPan', 1], ['ovenRack', 2], ['fryerBasket', 2], ['freezerDrawer4', 2],
  ['freezerDrawer3', 1]])
  items.addStore({ id, name: id, slots: Array.from({ length: slots }, () => ({ size: 'xl' })) });
for (const [type, store, slot] of [['board', 'boardRack', 0], ['breadBag', 'pantry', 0], ['bunBag', 'pantry', 1], ['sausagePack', 'fridge', 11],
  ['plate', 'plates', 0], ['plate', 'plates', 1], ['plate', 'plates', 2], ['billysBox', 'freezerDrawer4', 0], ['gorbysBox', 'freezerDrawer4', 1],
  ['iceCreamBox', 'freezerDrawer3', 0]])
  if (!items.create(type, { at: 'slot', store, slot })) { console.error(`life-web-client: ${type}: ${items.lastReason}`); process.exit(2); }

let id = '', connected = false, wasLive = false;
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`);
const share = new LifeShare({ items, connected: () => connected, send: (m) => { if (!connected) return false; ws.send(JSON.stringify(m)); return true; }, me: () => id });
// `synced`: nothing of ours is waiting to be sent or for the room's answer (#3329: a test waits for this, not for a time,
// before another player may touch what we just made)
const report = () => out({ items: Object.fromEntries(items.all().map((i) => [i.id, items.record(i)])), synced: !share.dirty.size && !share.pending.size });
ws.addEventListener('open', () => { connected = true; share.receive({ t: 'li', k: 'reset' }); });
ws.addEventListener('close', () => { connected = false; process.exit(0); });
ws.addEventListener('message', (e) => {
  let m; try { m = JSON.parse(e.data); } catch { return; }
  if (m.t === 'w') { id = m.i; out({ welcome: id }); ws.send(JSON.stringify({ p: [4, 0, 4], r: 0 })); return; }
  if (m.t !== 'li') return;
  share.receive(m);
  if (share.live && !wasLive) { wasLive = true; out({ live: true }); }
  report();
});
setInterval(() => share.update(), 50);
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  let c; try { c = JSON.parse(line); } catch { return; }
  if (c.leave) { ws.close(); setTimeout(() => process.exit(0), 200); return; }
  if (c.create) { if (!items.create(c.create[0], c.create[1], c.create[2] ?? {})) out({ refused: items.lastReason }); report(); }
  if (c.set) { items.set(c.set[0], c.set[1]); if (c.set[1].amount !== undefined) items.setAmount(c.set[0], c.set[1].amount); report(); }
  if (c.remove) { items.remove(c.remove, { cascade: true }); report(); }
  if (c.move) { const why = items.move(c.move[0], c.move[1], { force: true }); if (why) out({ refused: why }); report(); }
});
