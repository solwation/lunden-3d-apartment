// #2698: a web player of the shared caught fish for SharedFishTests, driven through the web's own src/sharedfishclient.js
// SharedFish (request, receive, update, the wrapped take / placeAt / remove) on real src/fishing.js CaughtFish objects. The
// Fishing is a stand-in with what SharedFish and CaughtFish read (fish, scene, camera, shared, onItem, onMessage, dropSpot).
//   [THREE_DIR=…] node tools/unreal-engine/tests/fish-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, y, z] }, { "catch": ["abborre", 23] } (a new catch in the hand),
//   { "put": [x, y, z, yaw] } (the held fish laid there), { "take": id }, { "remove": id } (eaten up: consumed), { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }, and after every df message and every update tick { "ready", "rows", "fish",
//   "said" }: the room's rows SharedFish holds and the fish the web player has (id, held, foreign, placed, p, species, cm).
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`fish-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
const T = await import('three');
const { CaughtFish } = await import('../../../src/fishing.js');
const { SharedFish } = await import('../../../src/sharedfishclient.js');

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let said = null, p = [0, 0, 0], last = '';
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const scene = new T.Scene(), camera = new T.PerspectiveCamera();
const fishing = { fish: [], scene, camera, shared: null, onItem() {}, onMessage(t) { said = t; }, dropSpot: () => new T.Vector3(...p),
  takenOff() {}, eaten() {}, onCooked() {}, onBurnt() {} };
const ghosts = { on: true, connected: false, me: '', sharedFish(m) { if (!this.connected) return false; ws.send(JSON.stringify(m)); return true; } };
const shared = new SharedFish({ fishing, ghosts, say: (t) => { said = t; } });
const state = () => { if (ghosts.connected) ws.send(JSON.stringify({ t: 's', p, r: 0 })); camera.position.set(p[0], p[1] + 1.6, p[2]); };
const report = (force = false) => {
  const o = { ready: shared.ready, rows: [...shared.rows.values()], said,
    fish: fishing.fish.map((f) => ({ id: f.dropId, held: !!f.held, foreign: !!f.dropState?.foreign, placed: !!f.placed, species: f.species, cm: f.cm,
      p: f.model.position.toArray().map((v) => Math.round(v * 1000) / 1000), state: f.dropState ? { ...f.dropState } : null })) };
  const text = JSON.stringify(o);
  if (force || text !== last) { last = text; out(o); }
};
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { ghosts.connected = true; ghosts.me = m.i; out({ welcome: m.i }); state(); ghosts.onSharedFish(m.sharedFish ?? null, true); report(true); return; }
  if (m.t !== 'df') return;
  ghosts.onSharedFish(m, false);
  report();
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (ghosts.connected) { state(); shared.update(); report(); } }, 250);
const byId = (id) => fishing.fish.find((f) => f.dropId === id);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  said = null;
  if (c.at) { p = c.at; state(); }
  if (c.catch) {
    const f = new CaughtFish(scene, camera, fishing, { species: c.catch[0], cm: c.catch[1] }, new T.Vector3(...p));
    fishing.fish.push(f); f.take();
    out({ caught: f.dropId });
  }
  if (c.put) fishing.fish.find((f) => f.held)?.placeAt(new T.Vector3(c.put[0], c.put[1], c.put[2]), c.put[3] ?? 0);
  if (c.take) byId(c.take)?.take();
  if (c.remove) byId(c.remove)?.remove();
  report(true);
  if (c.leave) ws.close();
}
ws.close();
