// #3002: a web player aiming a billiard cue for the launcher's CuePresenceTests, through the web's own presence rules: its
// state carries main.js's `cq: playroom.inside ? playroom.billiards.cueState : null` (src/billiards.js cueState: the table-local
// direction and the charge, while its table cue shows) and `hi: 'cue'` (src/heldcategory.js BilliardCue), five states a second
// (GHOSTS.sendEvery); another player's cue is read exactly as src/ghosts.js Ghost.push does (`cue` an array of three finite
// numbers, else null).
//   node tools/unreal-engine/tests/cue-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "cue": [dx, dz, w] | null }, { "leave": 1 }
// stdout: { "welcome": id }, { "sent": { cq } } per own state, { "seen": id, "cue": [dx, dz, w] | null } for each other player's state.
import readline from 'node:readline';
import { heldCategory } from '../../../src/heldcategory.js';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
class BilliardCue { isBilliardCue = true; } // (src/playroomcues.js: heldCategory gives 'cue')
let id = '', cue = null;

function sendState() {
  if (ws.readyState !== 1) return;
  const s = { t: 's', p: [-4.5, 0, 1.5], r: 0, look: [0, -0.2], hi: heldCategory(new BilliardCue()), cq: cue };
  ws.send(JSON.stringify(s));
  out({ sent: { cq: s.cq } });
}
// #3088: like src/ghosts.js (GHOSTS.hz), one message per 200 ms at most
let lastSent = -Infinity, due = true;
function pump() {
  if (ws.readyState !== 1 || performance.now() - lastSent < 200 || !due) return;
  due = false; sendState(); lastSent = performance.now();
}
setInterval(() => { due = true; }, 200); // (GHOSTS.sendEvery)
setInterval(pump, 20);
ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; out({ welcome: id }); }
  const rows = m.t === 's' ? [m] : m.t === 'w' && Array.isArray(m.ps) ? m.ps : m.t === 'ps' && Array.isArray(m.s) ? m.s : [];
  for (const s of rows) {
    if (!s.i || s.i === id || !Array.isArray(s.p)) continue;
    const cq = s.cq; // src/ghosts.js Ghost.push
    out({ seen: s.i, cue: Array.isArray(cq) && cq.length === 3 && cq.every(Number.isFinite) ? cq : null });
  }
});
ws.addEventListener('close', () => process.exit(0));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const cmd = JSON.parse(line);
  if ('cue' in cmd) { cue = cmd.cue; due = true; }
  if (cmd.leave) ws.close();
});
