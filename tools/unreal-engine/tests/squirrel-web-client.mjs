// #2946: a web player near the shared squirrels, with the web's own SquirrelSync (src/squirrelsync.js) over ten brains it
// moves itself (as a leading web client's simulation would). Drives one /players connection:
//   node tools/unreal-engine/tests/squirrel-web-client.mjs ws://127.0.0.1:<port>/players
// stdin lines: `near 1|0` (SquirrelSync.setNear), `pose <animal> <x> <y> <z> <yaw> <pitch> <rise> <run> <state>` (the brain
// of one animal, web metres and radians, state a name of STATES), `quit`. stdout: one JSON line per event:
//   {ev:'welcome', i}, {ev:'L', lead, n} (the room's word on leading), {ev:'s', a} (a leader's snapshot this client
//   adopted as a follower), {ev:'sent', n} (snapshots sent as the leader so far, every 10th).
// Used by unreal/Launcher.Tests SharedSquirrelsTests against cloudflare/dev.mjs (a private local Worker, never production).
import readline from 'node:readline';
import { SquirrelSync } from '../../../src/squirrelsync.js';
import { SQUIRRELS as C } from '../../../src/config.js';

const say = (m) => process.stdout.write(JSON.stringify(m) + '\n');
let open = false;
const ws = new WebSocket(process.argv[2] + '?n=Webb');
// The brains a leader simulates (here: placed by `pose`); ds 0: a visitor is near every animal, so each is in the snapshot.
const brains = C.animals.map((spec, i) => ({ spec, x: 10 + i, y: 0, z: 10, yaw: 0, pitch: 0, rise: 0, run: 0, state: 'perch', hasNut: false, ds: 0 }));
const field = { slots: [], rnd: Math.random, ground: () => 0, remove() {} };
const sync = new SquirrelSync({ field, brains, send: (m) => { if (!open) return false; ws.send(JSON.stringify(m)); return true; }, me: () => '' });
let sent = 0;
ws.addEventListener('open', () => { open = true; ws.send(JSON.stringify({ p: [-4.5, 1.2, 7.25], r: 0 })); });
ws.addEventListener('message', (e) => {
  if (typeof e.data !== 'string' || !e.data.startsWith('{')) return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') say({ ev: 'welcome', i: m.i });
  if (m.t !== 'sq') return;
  sync.receive(m);
  if (m.k === 'L') say({ ev: 'L', lead: sync.lead, n: sync.n, off: !!m.off });
  if (m.k === 's' && !sync.lead) say({ ev: 's', a: m.a });
});
ws.addEventListener('close', () => { open = false; say({ ev: 'closed' }); process.exit(0); });
let last = performance.now();
const tick = setInterval(() => {
  const now = performance.now();
  sync.tick((now - last) / 1000); last = now;
  if (sync.sent !== sent) { sent = sync.sent; if (sent % 10 === 1) say({ ev: 'sent', n: sent }); }
}, 50);
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const [cmd, ...rest] = line.trim().split(' ');
  say({ ev: 'cmd', line });
  if (cmd === 'near') sync.setNear(rest[0] === '1');
  if (cmd === 'pose') {
    const [i, x, y, z, yaw, pitch, rise, run] = rest.slice(0, 8).map(Number);
    Object.assign(brains[i], { x, y, z, yaw, pitch, rise, run, state: rest[8] });
  }
  if (cmd === 'quit') { clearInterval(tick); ws.close(); }
});
