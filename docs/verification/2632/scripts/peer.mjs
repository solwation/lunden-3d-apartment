// #2632: synthetic second client ("Prov B") in the web's /players wire format. It waits until the
// packaged Windows client is in the room, then walks a short line through the source point at a
// steady walking speed (5 Hz states, like the web's clientHz), opening/closing door w2 via 'dr'.
// Usage: node peer.mjs <port> <case: door|near|far> <out.json>
import { writeFileSync } from 'node:fs';
const [port, kase, out] = process.argv.slice(2);
const SRC = kase === 'door' ? [1.30665, 0, 1.9997] : [2.875, 0, -13.85];
const HALF = 0.31, SPEED = 1.0, HZ = 5;
const plan = kase === 'door'
  ? [['idle', 8], ['walk', 20, 'closed'], ['open', 3], ['walk', 20, 'open'], ['close', 3], ['walk', 20, 'closed'], ['open', 3], ['walk', 20, 'open'], ['idle', 5]]
  : [['idle', 8], ['walk', 20], ['idle', 5], ['walk', 20], ['idle', 5]];
const log = { case: kase, source: SRC, half: HALF, speed: SPEED, hz: HZ, phases: [], sent: [], received: [], native: null };
const ws = new WebSocket(`ws://127.0.0.1:${port}/players?n=${encodeURIComponent('Prov B')}`);
let me = null, nativeSeen = null;
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  let m; try { m = JSON.parse(e.data); } catch { return; }
  const t = Date.now();
  if (m.t === 'w') { me = m.i; log.welcome = { t, i: m.i, ps: m.ps?.map(p => ({ i: p.i, n: p.n, p: p.p })), doors: m.doors }; }
  if (m.t === 's' && m.i !== me) { if (!nativeSeen) nativeSeen = t; log.native = { i: m.i, n: m.n, p: m.p, r: m.r, last: t }; }
  if (m.t === 'j') log.received.push({ t, t_: 'j', i: m.i, n: m.n });
  if (m.t === 'dr') log.received.push({ t, t_: 'dr', i: m.i, o: m.o, by: m.by });
  if (m.t === 'x') log.received.push({ t, t_: 'x', i: m.i });
};
const send = (o) => { ws.send(JSON.stringify(o)); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
const beat = setInterval(() => ws.send('p'), 10000);
let x = 0, dir = 1;
const state = (walking) => {
  const p = kase === 'door' ? [+(SRC[0] + x).toFixed(3), 0, SRC[2]] : [+(SRC[0] + x).toFixed(3), 0, SRC[2]];
  send({ p, r: dir > 0 ? -Math.PI / 2 : Math.PI / 2, score: 0 });
  log.sent.push([Date.now(), p[0], p[2], walking ? 1 : 0]);
};
// Stand at the source until the native client's own state arrives (both directions of the flow).
const until = Date.now() + 240000;
while (!nativeSeen && Date.now() < until) { state(false); await sleep(1000); }
if (!nativeSeen) { console.error('native client never seen'); process.exit(2); }
log.nativeSeenAt = nativeSeen;
await sleep(6000); // let the game finish streaming around the listener
for (const [what, secs, door] of plan) {
  const start = Date.now();
  if (what === 'open' || what === 'close') send({ t: 'dr', i: 'w2', o: what === 'open' ? 1 : 0 });
  while (Date.now() - start < secs * 1000) {
    if (what === 'walk') { x += dir * SPEED / HZ; if (Math.abs(x) >= HALF) { x = Math.sign(x) * HALF; dir = -dir; } }
    else x = 0;
    state(what === 'walk');
    await sleep(1000 / HZ);
  }
  log.phases.push({ what, door: door ?? null, start, end: Date.now() });
  console.log(what, door ?? '', start, Date.now());
}
clearInterval(beat);
ws.close();
writeFileSync(out, JSON.stringify(log, null, 1));
console.log('native', JSON.stringify(log.native));
