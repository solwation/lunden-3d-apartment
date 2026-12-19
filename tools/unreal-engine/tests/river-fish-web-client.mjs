// #2965: a web player by Höje å with the web's own RiverFishSync (src/riverfishsync.js): the room's clock, the gone list and
// catches. Drives one /players connection:
//   node tools/unreal-engine/tests/river-fish-web-client.mjs ws://127.0.0.1:<port>/players
// stdin lines: `near 1|0` (RiverFishSync.setNear), `at <id>` (stand where fish id swims now, by the room's clock: the room
// believes a catch only within RIVER_FISH.sync.reach m), `where <id>` (print that place), `catch <id>`, `quit`.
// stdout: one JSON line per event: {ev:'welcome', i}, {ev:'L', g}, {ev:'g', f, b, u}, {ev:'caught', f, ok},
// {ev:'where', f, p} (web metres), {ev:'cmd', line}.
// Used by unreal/Launcher.Tests SharedRiverFishTests against cloudflare/dev.mjs (a private local Worker, never production).
import readline from 'node:readline';
import { RiverFishSync } from '../../../src/riverfishsync.js';
import { fishSpec, fishAt } from '../../../src/riverfishswim.js';

const say = (m) => process.stdout.write(JSON.stringify(m) + '\n');
let open = false, feet = [0, 1.2, 0];
const ws = new WebSocket(process.argv[2] + '?n=Webb');
const sync = new RiverFishSync({ send: (m) => { if (!open) return false; ws.send(JSON.stringify(m)); return true; },
  hooks: { caught: (f, ok) => say({ ev: 'caught', f, ok }) } });
const place = (id) => { const o = fishAt(fishSpec(id, sync.born(id), sync.seed), sync.t, {}, sync.seed); return [o.x, o.y, o.z]; };
const state = () => { if (open) ws.send(JSON.stringify({ p: feet, r: 0 })); };
ws.addEventListener('open', () => { open = true; state(); });
ws.addEventListener('message', (e) => {
  if (typeof e.data !== 'string' || !e.data.startsWith('{')) return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') say({ ev: 'welcome', i: m.i });
  if (m.t !== 'rf') return;
  sync.receive(m);
  if (m.k === 'L') say({ ev: 'L', g: m.g });
  if (m.k === 'g') say({ ev: 'g', f: m.f, b: m.b, u: m.u });
});
ws.addEventListener('close', () => { open = false; say({ ev: 'closed' }); process.exit(0); });
const tick = setInterval(state, 1000);
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const [cmd, arg] = line.trim().split(' ');
  say({ ev: 'cmd', line });
  if (cmd === 'near') sync.setNear(arg === '1');
  if (cmd === 'at') { const p = place(Number(arg)); feet = [p[0], p[1] + 0.5, p[2]]; state(); }
  if (cmd === 'where') say({ ev: 'where', f: Number(arg), p: place(Number(arg)) });
  if (cmd === 'catch') sync.catch(Number(arg));
  if (cmd === 'quit') { clearInterval(tick); ws.close(); }
});
