// #2684: a web player of the shared campus football for SharedFootballTests, on the web's own wire and physics
// (src/footballwire.js cleanFootballSnapshot, src/footballphysics.js) with src/football.js Football's receive and request
// rules (epoch/version guard, rising `n`, one pending command per ball). Only the renderer and DOM are left out.
//   node tools/unreal-engine/tests/football-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, z], "r": yaw } (the player's feet, web metres/radians, sent as presence),
//   { "take": b } / { "drop": b } / { "kick": b, "d": [x, z], "w": 0|1, "l": loft }
// stdout: { "welcome": id, ... } then one line per accepted football snapshot: { v, epoch, score, owners, credits, ack, why }.
import readline from 'node:readline';
import { FOOTBALL as C } from '../../../src/config.js';
import { cleanFootballSnapshot } from '../../../src/footballwire.js';
import { cloneFootball } from '../../../src/footballphysics.js';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
let me = null, auth = null, sequence = 0;
const pending = new Map();
const show = (s, m) => out({ v: s.v, epoch: s.epoch, score: s.score, owners: s.balls.map((b) => b.owner), credits: s.credits,
  reset: s.balls.map((b) => !!b.reset), ack: m.ack ?? null, why: m.why ?? null });
function receive(m, welcome) { // src/football.js Football.receive
  if (welcome && !m) { auth = null; return; }
  if (m?.p !== 1) return;
  const s = cleanFootballSnapshot(C, m.s);
  if (!s) return;
  if (!welcome && auth && (s.epoch !== auth.epoch || s.v < auth.v)) return;
  if (welcome) pending.clear();
  auth = cloneFootball(s);
  if (Number.isSafeInteger(m.ack)) for (const [id, p] of pending) if (p <= m.ack) pending.delete(id);
  show(s, m);
}
function request(kind, b, extra = {}) { // src/football.js Football.request (online)
  if (!auth || pending.has(b)) return false;
  const m = { t: 'ft', k: kind, b, n: ++sequence, ...extra };
  ws.send(JSON.stringify(m)); pending.set(b, m.n); return true;
}
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { me = m.i; out({ welcome: m.i }); receive(m.football ?? null, true); return; }
  if (m.t === 'ft') receive(m, false);
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  if (c.at) ws.send(JSON.stringify({ p: [c.at[0], 2.9, c.at[1]], r: c.r ?? 0 }));
  if (c.take !== undefined) out({ asked: request('take', c.take) });
  if (c.drop !== undefined) out({ asked: request('drop', c.drop) });
  if (c.kick !== undefined) out({ asked: request('kick', c.kick, { d: c.d, w: c.w ?? 1, ...(c.l ? { l: c.l } : {}) }) });
  if (c.ask !== undefined) out({ asked: request('q', c.ask) });
}
ws.close();
