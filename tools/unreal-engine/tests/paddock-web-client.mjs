// #2962: a web player at the shared pony paddock, speaking src/paddock.js's network part (onNet, netTick, snapshot, pet) to
// the room's RoomPaddock (cloudflare/paddock.js) without the scene. Drives one /players connection:
//   node tools/unreal-engine/tests/paddock-web-client.mjs ws://127.0.0.1:<port>/players
// stdin lines: `near 1|0` (its feet at the paddock's centre or 400 m away), `pose <i> <x> <z> <yaw> <state>` (pony i of the
// simulation it would lead, web metres and radians, state a PONY_STATES name), `pet <i>` (a pat while following), `quit`.
// stdout: one JSON line per event: {ev:'welcome', i}, {ev:'L', lead, n, need} (the room's word on leading), {ev:'s', p, h}
// (a leader's snapshot, as a follower), {ev:'pet', i, x, z} (a follower's pat, as the leader), {ev:'sent', n}.
// Used by unreal/Launcher.Tests SharedPaddockTests against cloudflare/dev.mjs (a private local Worker, never production).
import readline from 'node:readline';
import { readFileSync } from 'node:fs';
import { centre } from '../../../src/paddockgeo.js';

// src/paddock.js imports three.js; its PONY_STATES and NET are read from the source instead
const source = readFileSync(new URL('../../../src/paddock.js', import.meta.url), 'utf8');
const PONY_STATES = JSON.parse(source.match(/export const PONY_STATES = (\[[^\]]*\])/)[1].replaceAll("'", '"'));
const NET = { every: Number(source.match(/const NET = \{ every: ([\d.]+)/)[1]) };

const say = (m) => process.stdout.write(JSON.stringify(m) + '\n');
let open = false, lead = false, followers = 0, netT = 0, sent = 0, near = false;
const ws = new WebSocket(process.argv[2] + '?n=Webb');
const ponies = [0, 1].map((i) => ({ x: centre.x + i * 3, z: centre.z, yaw: 0, state: 'idle' }));
const feet = () => (near ? [centre.x, 1.2, centre.z + 20] : [centre.x + 400, 1.2, centre.z]);
const state = () => { if (open) ws.send(JSON.stringify({ p: feet(), r: 0 })); };
const r2 = (v) => Math.round(v * 100) / 100;
ws.addEventListener('open', () => { open = true; state(); });
ws.addEventListener('message', (e) => {
  if (typeof e.data !== 'string' || !e.data.startsWith('{')) return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') say({ ev: 'welcome', i: m.i });
  if (m.t !== 'pk') return;
  if (m.k === 'L') {
    if (m.off) { lead = false; followers = 0; } else { lead = true; followers = m.n | 0; if (m.need) netT = 0; }
    say({ ev: 'L', lead, n: followers, need: !!m.need });
  }
  if (m.k === 's' && !lead) say({ ev: 's', p: m.p, h: m.h ?? null });
  if (m.k === 'pet' && lead) say({ ev: 'pet', i: m.i, x: m.x, z: m.z });
});
ws.addEventListener('close', () => { open = false; say({ ev: 'closed' }); process.exit(0); });
let last = performance.now(), stateT = 0;
const tick = setInterval(() => {
  const now = performance.now(), dt = (now - last) / 1000; last = now;
  stateT -= dt; if (stateT <= 0) { stateT = 1; state(); } // (the web sends a state as it moves; the room decides presence by it)
  if (!open || !lead || followers <= 0) return;
  netT -= dt;
  if (netT > 0) return;
  netT = NET.every;
  ws.send(JSON.stringify({ t: 'pk', k: 's', p: ponies.map((p) => [r2(p.x), r2(p.z), r2(p.yaw), Math.max(0, PONY_STATES.indexOf(p.state)), 0]), h: [0.8, 0.5] }));
  if (++sent % 5 === 1) say({ ev: 'sent', n: sent });
}, 50);
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const [cmd, ...rest] = line.trim().split(' ');
  say({ ev: 'cmd', line });
  if (cmd === 'near') { near = rest[0] === '1'; state(); }
  if (cmd === 'pose') { const [i, x, z, yaw] = rest.slice(0, 4).map(Number); Object.assign(ponies[i], { x, z, yaw, state: rest[4] }); }
  if (cmd === 'pet' && open) ws.send(JSON.stringify({ t: 'pk', k: 'pet', i: Number(rest[0]) }));
  if (cmd === 'quit') { clearInterval(tick); ws.close(); }
});
