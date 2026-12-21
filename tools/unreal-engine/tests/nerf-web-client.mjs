// #2715: a web player with a Nerf blaster for the launcher's NerfSharedTests, through the web's own fight rules. Its state carries
// main.js's weapon `h` ('nerf' while a blaster is in the hand, else ''), five states a second (GHOSTS.sendEvery); a shot is
// src/combat.js fire('nerf'): ONE { t: 'a', w, o, d, s, to? } message, the launch rounded as combat.js rounds it (o to cm,
// d to thousandths, s to cm/s) and `to` only for a predicted hit. What comes back is read as src/combat.js does: another
// player's dart (remote), our hit with the room's award (checked against src/config.js pvpHitPoints), and our hurt.
//   node tools/unreal-engine/tests/nerf-web-client.mjs ws://127.0.0.1:PORT/players Name [awayToken]
// stdin, one JSON per line: { "arm": true | false | weapon }, { "fire": { "at": [x, y, z] web metres, "to": id | null, "w"?: weapon } },
// { "board": points }, { "away": 1 }, { "feet": [x, y, z] },
// { "leave": 1 }. #3079: the other weapons (cloudflare/players.js COMBAT.weapons) arm and fire the same way; the arcs' speeds
// are the web's (the bow at full draw, BOW.speed[1]; the ball's throw, a typical 8 m/s), the others send no `s`. stdout: { "welcome": id, "l": lives }, { "sent": { h } }, { "seen": id, "h": key, "l": lives },
// { "a": { i, o, d, s } }, { "hit": { to, l, dead, points, expected } }, { "hurt": { by, l, dead } }, { "fired": shot }.
import { TargetSync } from '../../../src/targetmove.js';
import readline from 'node:readline';
import { pvpHitPoints, TOYS, BOW } from '../../../src/config.js';

const [url, name = 'Webb', token = ''] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}${token ? `&a=${token}` : ''}`, { headers: { Origin: 'https://solwation.github.io' } });
let FEET = [-4.5, 0, 1.5];
let id = '', armed = '', lives = null;
const SPEED = { nerf: TOYS.nerf.dart.speed, bow: BOW.speed[1], ball: 8 };

function sendState() {
  if (ws.readyState !== 1) return;
  const s = { t: 's', p: FEET, r: 0, look: [0, 0], h: armed };
  ws.send(JSON.stringify(s));
  out({ sent: { h: s.h } });
}
// #3088: like src/ghosts.js (GHOSTS.hz), one message per 200 ms at most: a waiting event first, else our state when one is due.
// Five states a second plus events sent beside them went over the room's PLAYERS.perSecond (6), which drops the excess silently.
const outbox = [];
const target = new TargetSync(() => {}, { ready: () => true, send: m => { outbox.push(m); pump(); } });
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
  if (m.t === 'w') { id = m.i; lives = m.l; out({ welcome: id, l: m.l }); }
  if (m.t === 'w') target.receive(m.target, true);
  if (m.t === 'tg' && target.receive(m)) out({ target: target.state });
  const rows = m.t === 's' ? [m] : m.t === 'w' && Array.isArray(m.ps) ? m.ps : m.t === 'ps' && Array.isArray(m.s) ? m.s : [];
  for (const s of rows)
    if (s.i && s.i !== id && Array.isArray(s.p)) out({ seen: s.i, h: typeof s.h === 'string' ? s.h : '', l: s.l ?? null, p: s.p });
  if (m.t === 'a') out({ a: { i: m.i, w: m.w, o: m.o, d: m.d, s: m.s ?? 0 } });
  if (m.t === 'hit') out({ hit: { to: m.to, w: m.w, l: m.l, dead: m.dead, points: m.award?.points ?? 0,
    expected: m.award ? pvpHitPoints(m.award.distance) : null } });
  if (m.t === 'hurt') { lives = m.dead ? null : m.l; out({ hurt: { by: m.by, w: m.w, l: m.l, dead: m.dead } }); }
});
ws.addEventListener('close', () => process.exit(0));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const cmd = JSON.parse(line);
  if ('arm' in cmd) { armed = cmd.arm === true ? 'nerf' : cmd.arm || ''; send(); }
  if (cmd.feet) { FEET = cmd.feet; send(); }
  if (cmd.board) target.hit(cmd.board);
  if (cmd.fire) {
    // the muzzle: 1.4 m over the feet (in the hand, within the room's COMBAT.from of the feet), aimed at `at`
    const o = [FEET[0], FEET[1] + 1.4, FEET[2]], v = cmd.fire.at.map((x, i) => x - o[i]), n = Math.hypot(...v);
    const r = (x, k) => Math.round(x * k) / k;
    const w = cmd.fire.w ?? 'nerf';
    const shot = { t: 'a', w, o: o.map((x) => r(x, 100)), d: v.map((x) => r(x / n, 1000)), ...(SPEED[w] ? { s: r(SPEED[w], 100) } : {}),
      ...(cmd.fire.to ? { to: cmd.fire.to } : {}) };
    outbox.push(shot); pump();
    out({ fired: shot });
  }
  if (cmd.away) ws.close(4100, "away"); // (src/config.js AWAY.code)
  if (cmd.leave) ws.close();
});
