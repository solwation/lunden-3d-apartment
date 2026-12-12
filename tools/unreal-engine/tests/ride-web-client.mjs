// #2704: a web player on a bicycle or an e-scooter for the launcher's RideTests, through the web's own presence rules: its
// state carries main.js's `bk` (a bicycle under the rider) or `sc` (an e-scooter), the riding yaw turned into the camera-yaw
// convention exactly as main.js does (`Math.atan2(-Math.cos(player.riding.yaw), Math.sin(player.riding.yaw))`), five states a
// second (GHOSTS.sendEvery); another player is seen on a vehicle exactly as src/ghosts.js Ghost.push reads it
// (`scooterWire = Number.isFinite(sc) && !Number.isFinite(bk)`, `bikeWire = Number.isFinite(bk) ? bk : scooterWire ? sc : null`).
// The vehicles stay local to each client, as on the web: a ride claims no seat and moves no parked bike.
//   node tools/unreal-engine/tests/ride-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "ride": "bike" | "scooter" | null, "yaw": riding yaw (rad, the vehicle's three.js rotation.y) },
//   { "at": [x, y, z], "r": look yaw } (the feet, metres), { "rate": 1 } (report), { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }, { "sent": { bk, sc } } per own state, { "seen": id, "kind": "bike" | "scooter" |
//   null, "heading": rad | null, "p": [...] } for each other player's state, { "rate": { id: max per second } }, { "dupes": { id: n } } (identical states
//   from one player within 2 s; the test client itself resends its state five times a second like a moving web player).
import readline from 'node:readline';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
let id = '', riding = null;
const dupes = new Map(); // id → identical states within 2 s
const counts = new Map(); // id → (second → messages)
const last = new Map(); // id → [the last state text, when] (an identical state within 2 s is a duplicate; the launcher repeats a
// changed state once after 3 s, PlayerRoom.cs, and the web resends while moving)
let P = [-4.5, 0, 1.5], R = 0; // the web player's feet (m) and look yaw; { "at": [x, y, z], "r": yaw } moves them

// main.js state(): bk while on a bicycle, sc while on an e-scooter (the room drops sc next to bk)
const heading = (yaw) => Math.atan2(-Math.cos(yaw), Math.sin(yaw));
function state() {
  return { t: 's', p: P, r: R, look: [0, 0],
    bk: riding && riding.kind === 'bike' ? heading(riding.yaw) : null, sc: riding && riding.kind === 'scooter' ? heading(riding.yaw) : null };
}
function sendState() {
  if (ws.readyState !== 1) return;
  const s = state();
  ws.send(JSON.stringify(s));
  out({ sent: { bk: s.bk, sc: s.sc } });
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
  for (const s of rows) {
    if (!s.i || s.i === id || !Array.isArray(s.p)) continue;
    if (m.t === 's') {
      const sec = Math.floor(performance.now() / 1000), per = counts.get(s.i) ?? new Map();
      per.set(sec, (per.get(sec) ?? 0) + 1); counts.set(s.i, per);
      const text = JSON.stringify(s), now = performance.now(), was = last.get(s.i);
      if (was && was[0] === text && now - was[1] < 2000) dupes.set(s.i, (dupes.get(s.i) ?? 0) + 1); last.set(s.i, [text, now]);
    }
    // src/ghosts.js Ghost.push
    const { bk, sc } = s;
    const scooterWire = Number.isFinite(sc) && !Number.isFinite(bk);
    const bikeWire = Number.isFinite(bk) ? bk : scooterWire ? sc : null;
    out({ seen: s.i, kind: bikeWire === null ? null : scooterWire ? 'scooter' : 'bike', heading: bikeWire, p: s.p });
  }
});
ws.addEventListener('close', () => process.exit(0));
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const cmd = JSON.parse(line);
  if (cmd.at) { P = cmd.at; R = cmd.r ?? R; send(); }
  if ('ride' in cmd) { riding = cmd.ride ? { kind: cmd.ride, yaw: cmd.yaw ?? 0 } : null; send(); }
  if (cmd.rate) { out({ rate: Object.fromEntries([...counts].map(([k, per]) => [k, Math.max(0, ...per.values())])) }); out({ dupes: Object.fromEntries(dupes) }); }
  if (cmd.leave) ws.close();
});
