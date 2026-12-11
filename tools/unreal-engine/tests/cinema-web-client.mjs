// #2678: a web player of the BIO's shared film for SharedCinemaTests, driven through the web's own src/cinemaplayer.js
// CinemaPlayer (its claim, choose, poster, play / pause / seek / stop and position logic). The dialog, the YouTube iframe
// and the sound are left out: a minimal stand-in DOM, `net` is the room socket, `surface` is absent.
//   [THREE_DIR=…] node tools/unreal-engine/tests/cinema-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "open": 1 } (E on the screen), { "close": 1 }, { "choose": id } (in the dialog),
//   { "poster": id } (E on a poster), { "cmd": "play" | "pause" | "stop" }, { "seek": seconds }, { "at": [x, z] }, { "leave": 1 }
// stdout, one JSON per line: { "welcome": id } and, for each BIO message, { "k", "q", "owner", "name", "video", "playing",
//   "position", "owns", "status", "notice", "why" } as CinemaPlayer holds them after receive().
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { PLAYROOM } from '../../../src/config.js';

// cinemaplayer.js reaches three.js through tvsound.js / audio.js: THREE_DIR, else the checkout's node_modules/three
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`cinema-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));

const element = () => {
  const e = { style: {}, dataset: {}, hidden: false, disabled: false, textContent: '', value: '', open: false, childElementCount: 0,
    querySelector: () => element(), querySelectorAll: () => [], addEventListener() {}, append() {}, replaceChildren() {}, focus() {},
    showModal() { this.open = true; }, close() { this.open = false; }, remove() {} };
  return e;
};
globalThis.document = { createElement: element, body: element(), head: element(), addEventListener() {}, hidden: false };
globalThis.window = { addEventListener() {} };
globalThis.location = { origin: 'https://solwation.github.io', href: 'https://solwation.github.io/lunden-3d-apartment/' };
const { CinemaPlayer } = await import('../../../src/cinemaplayer.js');

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, notice = null;
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const player = new CinemaPlayer(element(), () => {}, '', {});
player.net = { ready: () => connected, id: () => id, send: (m) => { ws.send(JSON.stringify(m)); return true; } };
player.onNotice = (text) => { notice = text; };
player.load = async function (video) { this.video = video; }; // (no YouTube: the room's state is what is compared)
let p = [PLAYROOM.x + 0, PLAYROOM.z + 2.3]; // in the hall
const state = () => ws.send(JSON.stringify({ t: 's', p: [p[0], 0, p[1]], r: 0 }));
const report = (m) => out({ k: m.k, why: m.why ?? null, q: player.state?.q ?? null, owner: player.state?.owner ?? null,
  name: player.state?.name ?? '', video: player.state?.video ?? '', playing: player.state?.playing ?? null,
  position: player.state ? Math.round(player.position() * 10) / 10 : null, owns: player.owns, status: player.status.textContent, notice });
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; out({ welcome: m.i }); state(); player.inside = true; return; }
  if (m.t !== 'cinema' || m.screen) return;
  notice = null;
  player.receive(m);
  report(m);
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) state(); }, 1000);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  if (c.at) { p = c.at; state(); if (!player.inside) { player.inside = true; player.command('get'); } }
  if (c.open) player.show();
  if (c.close) player.close();
  if (c.choose) player.choose(c.choose);
  if (c.poster) out({ said: player.playPoster(c.poster) });
  if (c.cmd === 'play') player.command('play');
  if (c.cmd === 'pause') player.command('pause', { p: player.position() });
  if (c.cmd === 'stop') player.command('stop');
  if (c.seek !== undefined) player.seek(c.seek);
  if (c.leave) ws.close();
}
ws.close();
