// #2713: a web player with the flashlight for the launcher's FlashlightPresenceTests, through the web's own presence rules: its
// state carries main.js's `hi: player.riding ? '' : heldCategory(heldItem())` (src/heldcategory.js; the web's held item is a
// src/toys.js Flashlight, so the class name gives 'flashlight'), five states a second (GHOSTS.sendEvery); another player's
// held thing is read exactly as src/ghosts.js Ghost.push does (`hi = cleanHeldCategory(hi)`, '' when the state has none).
// #3052: a lamp held but switched off is the category 'flashlightoff' (toys.js Flashlight `on`).
// #2355: a caught fish (src/fishing.js CaughtFish `isCaughtFish`) and a shark fin (src/sharkfin.js `isSharkFin`) in the hand.
//   node tools/unreal-engine/tests/flashlight-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "hold": "flashlight" | "flashlightoff" | "fish" | "sharkfin" | "pocket" | null } (pocket: put away, the hand is empty), { "leave": 1 }
// stdout: { "welcome": id }, { "sent": { hi } } per own state, { "seen": id, "hi": key } for each other player's state.
import readline from 'node:readline';
import { heldCategory, cleanHeldCategory } from '../../../src/heldcategory.js';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
class Flashlight { on = true; } // (src/toys.js Flashlight: heldCategory reads the class name and `on`)
const lamp = new Flashlight();
class CaughtFish { isCaughtFish = true; } // (#2355: heldCategory reads these flags)
class SharkFin { isSharkFin = true; }
const catches = { fish: new CaughtFish(), sharkfin: new SharkFin() };
let id = '', hand = null; // what heldItem() returns: the lamp in the hand, or nothing (pocketed or put back)

function sendState() {
  if (ws.readyState !== 1) return;
  const s = { t: 's', p: [-4.5, 0, 1.5], r: 0, look: [0, -0.2], hi: heldCategory(hand) };
  ws.send(JSON.stringify(s));
  out({ sent: { hi: s.hi } });
}
// #3088: like src/ghosts.js (GHOSTS.hz), one message per 200 ms at most: a waiting event first, else our state when one is due.
// Five states a second plus events sent beside them went over the room's PLAYERS.perSecond (6), which drops the excess silently.
const outbox = [];
let lastSent = -Infinity, due = true;
function pump() {
  if (ws.readyState !== 1 || performance.now() - lastSent < 200) return;
  if (outbox.length) ws.send(JSON.stringify(outbox.shift()));
  else if (due) { due = false; sendState(); }
  else return;
  lastSent = performance.now();
}
function send() { due = true; pump(); } // a changed state: in the next free slot
setInterval(() => { due = true; }, 200); // (GHOSTS.sendEvery)
setInterval(pump, 20);
ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; out({ welcome: id }); }
  const rows = m.t === 's' ? [m] : m.t === 'w' && Array.isArray(m.ps) ? m.ps : m.t === 'ps' && Array.isArray(m.s) ? m.s : [];
  for (const s of rows)
    if (s.i && s.i !== id && Array.isArray(s.p)) out({ seen: s.i, hi: cleanHeldCategory(s.hi) });
});
ws.addEventListener('close', () => process.exit(0));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const cmd = JSON.parse(line);
  if ('hold' in cmd) { lamp.on = cmd.hold === 'flashlight'; hand = cmd.hold?.startsWith('flashlight') ? lamp : catches[cmd.hold] ?? null; send(); }
  if (cmd.leave) ws.close();
});
