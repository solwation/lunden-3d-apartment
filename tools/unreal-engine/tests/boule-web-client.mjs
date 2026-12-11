// #2681: a web player of the shared courtyard boule for SharedBouleTests, driven through the web's own client
// (src/bouleclient.js BouleClient on the real src/boulerules.js / src/boulephysics.js state, src/boulesync.js replay).
// Only the renderer is left out: `boule` is the state BouleClient writes into, `ghosts` the room socket.
//   node tools/unreal-engine/tests/boule-web-client.mjs ws://127.0.0.1:PORT/players Name x,z
// stdin, one JSON per line: { "throw": [x, z] } (aim, web metres), { "cmd": "c" | "m" | "r" }, { "at": [x, z] } (stand)
// stdout, one JSON per line: { "welcome": id } and { "q", "rules", "seats", "action", "why", "notice" } for each boule message.
import readline from 'node:readline';
import { BouleClient } from '../../../src/bouleclient.js';
import { BouleRules } from '../../../src/boulerules.js';
import { BoulePhysics } from '../../../src/boulephysics.js';
import { BOULE as B, COURTYARD } from '../../../src/config.js';

globalThis.performance ??= { now: () => Date.now() };
const [url, name = 'Webb', stand = ''] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const rules = new BouleRules(B.balls, B.target), physics = new BoulePhysics({ ...B, court: COURTYARD.boule });
const circle = { x: (COURTYARD.boule.x0 + COURTYARD.boule.x1) / 2, z: COURTYARD.boule.z0 + B.circle.dz };
let notice = null;
const boule = { rules, physics, circle, ray: { x: 0, y: -1, z: 0 }, near: () => true, inCircle: () => true,
  onEvent: (text) => { notice = text; }, flight: null, settling: null, acc: 0, dirty: false, sharedFrame: null };
let p = stand ? [...stand.split(',').map(Number)] : [circle.x, circle.z];
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const ghosts = { connected: false, on: true, camera: { position: { x: p[0], y: 1.62, z: p[1] } },
  boule: (m) => { ws.send(JSON.stringify(m)); return true; } };
const client = new BouleClient(boule, ghosts);
const state = () => ws.send(JSON.stringify({ t: 's', p: [p[0], 0, p[1]], r: 0 }));
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { ghosts.connected = true; ghosts.onWelcome?.(m); out({ welcome: m.i, q: client.q }); state(); return; }
  if (m.t !== 'bl') return;
  notice = null;
  ghosts.onBoule(m);
  out({ q: client.q, rules: { phase: rules.phase, turn: rules.turn, left: [...rules.left], scores: [...rules.scores], mene: rules.mene },
    seats: m.seats, action: !!m.action, why: m.why ?? null, notice });
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  if (c.at) { p = c.at; ghosts.camera.position.x = p[0]; ghosts.camera.position.z = p[1]; state(); }
  client.update(); // (a finished replay frees the client for the next command, as the game loop does)
  if (c.throw) out({ said: client.command('t', ghosts.camera, { x: c.throw[0], z: c.throw[1] }) });
  if (c.cmd) out({ said: client.command(c.cmd) });
  if (c.update) client.update();
}
ws.close();
