// #2707: a web player swimming and diving in Höje å for SharedSwimTests, through the web's own swimming rules: its presence
// state is main.js's (`p` the feet, `c: player.crouched || !!player.swim?.dive`), its feet in the water on the drawn bed
// (src/farwalk.js swimBedY, as player.js swimCheck puts them) and on land on the ground (surfaceY); another player is seen
// swimming exactly as main.js's `swim` option tells src/ghosts.js (feet WALK.waterDepth under src/riverbridge.js waterYAt where
// src/farwalk.js swimWater, not above the bridges' water line + 1) and diving when crouched there (ghosts.js `dive`).
//   [THREE_DIR=…] node tools/unreal-engine/tests/swim-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "go": "bank" | "swim" | "dive" | "surface" | "ashore" } (where the web player is; it sends five
//   states a second as the web does, swimming slowly upstream in the water), { "spot": phase } (the game player's feet for a
//   phase, Unreal cm), { "rate": 1 } (report), { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }, { "at": phase, "p": [...], "c": bool, "unreal": [x, y, z] cm } for each own
//   state, { "seen": id, "p", "c", "swim", "dive", "water" } for each other player's state, { "rate": { id: max per second } }.
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`swim-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));

const { swimWater, swimBedY, surfaceY } = await import('../../../src/farwalk.js');
const { waterYAt } = await import('../../../src/riverbridge.js');
const { SITE, WALK } = await import('../../../src/config.js');

/** main.js's `swim` option for src/ghosts.js (a figure with its feet at p: swimming, the surface there) */
const swimProbe = (p) => (p.y > SITE.bridges.waterY + 1 || p.y >= waterYAt(p.x, p.z) - WALK.waterDepth || !swimWater(p.x, p.z) ? null : { water: waterYAt(p.x, p.z) });

// the local swim reach east of the car bridge (export-river-swim.js START [43, 120.8] → END [33, 120.8]): its north bank, the
// middle of the river and its south bank, in the web's frame (x east, z south, metres)
const BANK = [40, 116.0], MIDDLE = [40, 120.8], SOUTH = [40, 125.2], UP = 0.5; // (m/s: a slow stroke upstream, to the east)
const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
let phase = 'bank', x = BANK[0], since = performance.now(), id = '';
const counts = new Map(); // id → (second → messages)

function state() {
  const now = performance.now(), dt = (now - since) / 1000; since = now;
  const wet = phase === 'swim' || phase === 'dive' || phase === 'surface';
  if (wet) x = Math.min(42.5, x + UP * dt);
  const [px, pz] = wet ? [x, MIDDLE[1]] : phase === 'ashore' ? [x, SOUTH[1]] : [x, BANK[1]];
  const py = wet ? swimBedY(px, pz) : surfaceY(px, pz, 0);
  const c = phase === 'dive'; // main.js: c: player.crouched || !!player.swim?.dive
  return { t: 's', p: [px, py, pz], r: -Math.PI / 2, look: [0, 0], c };
}
function sendState() {
  if (ws.readyState !== 1) return;
  const s = state();
  ws.send(JSON.stringify(s));
  out({ at: phase, p: s.p, c: s.c, unreal: [s.p[0] * 100, s.p[2] * 100, s.p[1] * 100] });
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
  if (m.t === 'w') { id = m.i; out({ welcome: id }); return; }
  const rows = m.t === 's' ? [m] : m.t === 'ps' && Array.isArray(m.s) ? m.s : [];
  for (const s of rows) {
    if (!s.i || s.i === id || !Array.isArray(s.p)) continue;
    const sec = Math.floor(performance.now() / 1000), per = counts.get(s.i) ?? new Map();
    per.set(sec, (per.get(sec) ?? 0) + 1); counts.set(s.i, per);
    const at = { x: s.p[0], y: s.p[1], z: s.p[2] }, wet = swimProbe(at);
    out({ seen: s.i, p: s.p, c: !!s.c, swim: !!wet, dive: !!wet && !!s.c, water: wet?.water ?? null });
  }
});
ws.addEventListener('close', () => process.exit(0));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const cmd = JSON.parse(line);
  if (cmd.go) { phase = cmd.go; if (phase === 'bank') x = BANK[0]; send(); }
  if (cmd.spot) { // the game player's feet for a phase, one metre east of the web player's line (Unreal cm: the launcher's frame)
    const wet = cmd.spot !== 'bank' && cmd.spot !== 'ashore', [sx, sz] = [41, wet ? MIDDLE[1] : cmd.spot === 'ashore' ? SOUTH[1] : BANK[1]];
    const sy = wet ? swimBedY(sx, sz) + 0.02 : surfaceY(sx, sz, 0); // (river_swim.py keeps the capsule 2 cm over the traced bed)
    out({ spot: cmd.spot, unreal: [sx * 100, sz * 100, sy * 100] });
  }
  if (cmd.rate) out({ rate: Object.fromEntries([...counts].map(([k, per]) => [k, Math.max(0, ...per.values())])) });
  if (cmd.leave) ws.close();
});
