// #2650: a web player's shared watering, with the web's own LifeParts (src/lifeshare.js) and the part main.js registers
// for `watering` (the watered plant ids, src/watering.js save/load; sig = the sorted list). Drives one /players connection.
//   node tools/unreal-engine/tests/watering-web-client.mjs ws://127.0.0.1:<port>/players [watering|beds]
// #2652: with `beds` it is the part BedCare keeps through life.keepPart('beds') (the rumpled units' ids; main.js adds it
// with the same sorted sig): `add <id>` rumples a unit, `remove <id>` makes it.
// stdin lines: `water <id>` / `add <id>` (the web player waters a plant), `remove <id>`, `quit`. stdout: one JSON line per event:
//   {ev:'welcome', i}, {ev:'load', ids} (the room's word was loaded), {ev:'sent', ids} (our part was told to the room).
// Used by unreal/Launcher.Tests SharedWateringTests against cloudflare/dev.mjs (a private local Worker, never production).
import readline from 'node:readline';
import { LifeParts } from '../../../src/lifeshare.js';

const say = (m) => process.stdout.write(JSON.stringify(m) + '\n');
const PART = process.argv[3] ?? 'watering';
let watered = new Set(), open = false;
const ws = new WebSocket(process.argv[2] + '?n=Webb');
const parts = new LifeParts({
  connected: () => open,
  send: (m) => { if (!open) return false; ws.send(JSON.stringify(m)); say({ ev: 'sent', ids: JSON.parse(m.d) }); return true; },
});
// main.js: lifeParts.add('watering', { save, load, sig }) over the Watering part (only ids it knows are kept: here, all)
parts.add(PART, {
  save: () => [...watered],
  load: (v) => { watered = new Set(Array.isArray(v) ? v.filter((id) => typeof id === 'string') : []); say({ ev: 'load', ids: [...watered] }); },
  sig: (v) => JSON.stringify([...(v ?? [])].sort()),
});
ws.addEventListener('open', () => { open = true; ws.send(JSON.stringify({ p: [-4.5, 1.2, 7.25], r: 0 })); });
ws.addEventListener('message', (e) => {
  if (typeof e.data !== 'string' || !e.data.startsWith('{')) return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') say({ ev: 'welcome', i: m.i });
  if (m.t === 'lx') parts.receive(m);
});
ws.addEventListener('close', () => { open = false; say({ ev: 'closed' }); process.exit(0); });
const tick = setInterval(() => parts.update(), 50);
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const [cmd, ...rest] = line.trim().split(' ');
  say({ ev: 'cmd', line });
  if (cmd === 'water' || cmd === 'add') watered.add(rest.join(' '));
  if (cmd === 'remove') watered.delete(rest.join(' '));
  if (cmd === 'quit') { clearInterval(tick); ws.close(); }
});
