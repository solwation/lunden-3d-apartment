// #2700: a web player of the roof picnic for SharedPicnicTests, driven through the web's own src/picnicclient.js
// PicnicClient (request, receive, apply, the wrapped take / placeAt / onUse / pourFrom and the bites) on src/holdable.js's
// hand. The 3D picnic (src/roofpicnic.js) is a stand-in: three items with the methods PicnicClient wraps (take, placeAt,
// poseAt, goHome, putBack, onUse, pourFrom, contents, takeTarget, model), the seat's two spots and the food counts.
//   [THREE_DIR=…] node tools/unreal-engine/tests/picnic-web-client.mjs ws://127.0.0.1:PORT/players Name [key]
// stdin, one JSON per line: { "at": [x, y, z] }, { "take": i }, { "put": [i, [x, y, z], yaw] }, { "sip": i },
//   { "pour": i } (from the held bottle into glass i), { "bite": k }, { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }, and after every picnic message { "state", "ready", "pending", "said",
//   "held" } as the web player holds them (state = the room's public snapshot PicnicClient applied).
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`picnic-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
const T = await import('three');
const { PicnicClient } = await import('../../../src/picnicclient.js');
const { heldItem, setHeld } = await import('../../../src/holdable.js');

const [url, name = 'Webb', key] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, said = null;
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
// src/roofpicnic.js stand-ins: what PicnicClient reads and wraps
const item = (i) => {
  const g = { index: i, held: false, model: { visible: true, position: { set() {} }, quaternion: { set() {} }, updateMatrixWorld() {} },
    scene: { add() {} }, camera: { position: new T.Vector3() }, takeTarget: {}, contents: { to: { wine: 0 }, set(k, v) { this.to = { [k]: v }; } },
    show() {}, take() { g.held = true; setHeld(g); return true; }, placeAt() { g.held = false; if (heldItem() === g) setHeld(null); return true; },
    poseAt(pose, p, yaw) { pose.position.set(...p); pose.quaternion.setFromAxisAngle(new T.Vector3(0, 1, 0), yaw); },
    goHome() { return true; }, putBack() { return true; } };
  if (i < 2) { g.onUse = () => true; g.pourFrom = () => true; }
  return g;
};
const items = [item(0), item(1), item(2)];
const picnic = { glasses: items.slice(0, 2), bottle: items[2], seat: { spots: [{}, {}] }, remaining: [6, 6], refresh() {},
  object: { position: new T.Vector3() } };
const ghosts = { connected: false, me: '', outbox: [], picnic(m) { if (!this.connected) return false; ws.send(JSON.stringify(m)); return true; } };
const identity = key ? { key, n: Date.now() } : { key: [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join(''), n: 0 };
const client = new PicnicClient({ picnic, ghosts, rest: { target: null }, enterSeat() {}, stand() {}, say: (t) => { said = t; }, identity });
let p = [0, 0, 0];
const state = () => { if (connected) ws.send(JSON.stringify({ t: 's', p, r: 0 })); };
const report = () => out({ state: client.state, ready: client.ready, pending: !!client.pending, said, held: items.map((g) => g.held), key: identity.key });
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; ghosts.connected = true; ghosts.me = m.i; out({ welcome: m.i }); state(); ghosts.onPicnic(m.picnic ?? null, true); report(); return; }
  if (m.t !== 'pc') return;
  ghosts.onPicnic(m, false);
  report();
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) { state(); client.update(); } }, 300);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  said = null;
  if (c.at) { p = c.at; state(); }
  if (c.take !== undefined) items[c.take].take();
  if (c.put) items[c.put[0]].placeAt(new T.Vector3(...c.put[1]), c.put[2]);
  if (c.sip !== undefined) items[c.sip].onUse();
  if (c.pour !== undefined) items[c.pour].pourFrom(picnic.bottle);
  if (c.bite !== undefined) client.request('bite', c.bite, {}, () => {});
  if (said) out({ said });
  if (c.leave) ws.close();
}
ws.close();
