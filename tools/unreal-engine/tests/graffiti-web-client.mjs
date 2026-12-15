// #2992: a web player of the shared spray paint for unreal/Launcher.Tests SharedGraffitiTests, driven through the web's own
// src/graffitisync.js GraffitiSync over src/graffitiwire.js (the store's merge and wire records). The Graffiti stand-in has what
// GraffitiSync reads (spots, merge, onSpot) without three.js; `paint` is Graffiti.add's record (a spot of SPRAY.size at a point).
//   node tools/unreal-engine/tests/graffiti-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, y, z] }, { "paint": [x, y, z, nx, ny, nz, colour] }, { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }, and after every gf message, paint and tick { "spots": [wire …], "sent", "got",
//   "relayed", "dupes" }: our store as wire records, what GraffitiSync sent and merged, how many spots the room relayed to us
//   outside its snapshots, and how many of those we had been relayed before (a duplicate event).
import readline from 'node:readline';
import { GraffitiSync } from '../../../src/graffitisync.js';
import { mergeSpots, spotWire, wireKey } from '../../../src/graffitiwire.js';
import { SPRAY } from '../../../src/config.js';

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let p = [0, 0, 0], last = '', me = '', connected = false, relayed = 0, dupes = 0;
const relayedKeys = new Set();
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const graffiti = {
  spots: [], onSpot: null,
  merge(list) { const { spots, added } = mergeSpots(this.spots, list, Date.now()); this.spots = spots; return added; },
  add(p, n, c) { this.spots.push({ p, n, c, s: SPRAY.size, t: Date.now() }); this.onSpot?.(); },
};
const sync = new GraffitiSync(graffiti, { ready: () => connected, me: () => me, send: (m) => { ws.send(JSON.stringify(m)); return true; } });
const report = (force = false) => {
  const o = { spots: graffiti.spots.map(spotWire), sent: sync.sent, got: sync.got, relayed, dupes };
  const text = JSON.stringify(o);
  if (force || text !== last) { last = text; out(o); }
};
const state = () => ws.send(JSON.stringify({ t: 's', p, r: 0 }));
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { connected = true; me = m.i; out({ welcome: m.i }); state(); }
  if (m.t !== 'gf') return;
  if (!m.w && Array.isArray(m.s)) for (const a of m.s) { relayed++; const k = wireKey(a); if (relayedKeys.has(k)) dupes++; relayedKeys.add(k); }
  sync.receive(m);
  report();
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { sync.tick(0.25); report(); }, 250);
setInterval(() => { if (connected) state(); }, 1000);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  if (c.at) { p = c.at; if (connected) state(); }
  if (c.paint) graffiti.add(c.paint.slice(0, 3), c.paint.slice(3, 6), c.paint[6]);
  report(true);
  if (c.leave) ws.close();
}
ws.close();
