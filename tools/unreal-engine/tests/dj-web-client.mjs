// #2690: a web player at the clubhouse DJ booth for SharedDjTests, driven through the web's own code: src/playroommusic.js
// PlayroomMusic (djAction: a command to the room when connected, sync: the room's state, changeDJTrack with its shuffle)
// and src/playroomdj.js PlayroomDJ's fader and crossfader steps (step), wired as main.js does (the room socket, `mus`
// messages to sync, active while inside the playroom). There is no audio here: the deck state is what is compared.
//   [THREE_DIR=…] node tools/unreal-engine/tests/dj-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, y, z] } (the web player's feet; the room's presence decides who is inside),
//   { "dj": { c, s?, v? } } (a booth action, djAction), { "track": [s, dir] } (changeDJTrack), { "step": [c, s, dir] }
//   (a fader's ←/→, PlayroomDJ.step), { "leave": 1 }
// stdout, one JSON per line: { "welcome": id } and, for each room music state, { "dj", "st", "ix", "pos" } as the web
//   player holds it after sync(): dj = its booth state with each deck's position now (ms).
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

// playroommusic.js / playroomdj.js reach three.js: THREE_DIR, else the checkout's node_modules/three (the launcher workflow
// installs three@0.170.0)
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`dj-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));

globalThis.document = { createElement: () => ({ style: {}, getContext: () => null }), addEventListener() {}, hidden: false };
globalThis.window = { addEventListener() {} };
const { PlayroomMusic } = await import('../../../src/playroommusic.js');
const { PlayroomDJ } = await import('../../../src/playroomdj.js');
const { inPlayroom } = await import('../../../cloudflare/players.js');

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, arrived = performance.now();
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const music = new PlayroomMusic();
music.net = { ready: () => connected, send: (m) => { ws.send(JSON.stringify(m)); return true; } };
const booth = { music }; // (PlayroomDJ.step reads only this.music)
let p = [-1498, 0, -1505]; // on the booth's podium
const place = () => { music.active = inPlayroom(p); };
place();
const state = () => { if (connected) ws.send(JSON.stringify({ t: 's', p, r: 0 })); };
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; out({ welcome: m.i }); state(); return; }
  if (m.t !== 'mus') return;
  arrived = performance.now();
  music.sync(m, arrived);
  const d = music.dj ? structuredClone(music.dj) : null;
  if (d) d.pos = d.pos.map((v, s) => Math.round(v + (d.on[s] ? performance.now() - arrived : 0)));
  out({ dj: d, st: m.st, ix: m.ix, pos: m.pos, room: m.dj ?? null });
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) state(); }, 1000);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  if (c.at) { p = c.at; place(); state(); }
  if (c.dj) out({ sent: music.djAction(c.dj) });
  if (c.track) out({ sent: music.changeDJTrack(c.track[0], c.track[1]) });
  if (c.step) { PlayroomDJ.prototype.step.call(booth, c.step[0], c.step[1], c.step[2]); out({ sent: true }); }
  if (c.leave) ws.close();
}
ws.close();
