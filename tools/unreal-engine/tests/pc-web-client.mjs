// #2691: a web player of the computers for SharedComputersTests, driven through the web's own code: one src/cinemaplayer.js
// CinemaPlayer per COMPUTER_MEDIA station wired as src/computerhub.js ComputerHub does (the room socket with `screen`,
// requestPower's `power`, the app buttons' `app`, "Ta kontroll"'s claim, closing the panel's release) and the #2241 screen
// share both ways with src/screenshare.js (the controller's shareFrame: a real BlocksGame, SCREEN_CODECS.blocks.encode and
// frameDue; the onlooker's receiveScreen: cleanScreenRelay and a ScreenFeed). The panel DOM, the monitor canvas and the
// arena are left out; `watchers` is always true here (the game is the onlooker).
//   [THREE_DIR=…] node tools/unreal-engine/tests/pc-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, y, z] }, { "power": [screen, true|false] }, { "claim": screen }, { "close": screen },
//   { "app": [screen, app] }, { "start": screen } (a Klossar round, shared while we control), { "play": [screen, action] }
//   (left / right / rotate / soft / hard), { "leave": 1 }
// stdout, one JSON per line: { "welcome": id }; for each computer message { "screen", "k", "why", "q", "owner", "name",
//   "power", "app", "owns", "notice" }; for each accepted picture { "scr", "n", "from", "frame": decodeBlocks(f) }; for each
//   sent picture { "sent", "n", "f" }.
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`pc-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));

const element = () => {
  const e = { style: {}, dataset: {}, hidden: false, disabled: false, textContent: '', value: '', open: false, childElementCount: 0,
    querySelector: () => element(), querySelectorAll: () => [], addEventListener() {}, append() {}, replaceChildren() {}, focus() {},
    showModal() { this.open = true; }, close() { this.open = false; }, remove() {}, getContext: () => null };
  return e;
};
globalThis.document = { createElement: element, body: element(), head: element(), addEventListener() {}, hidden: false };
globalThis.window = { addEventListener() {} };
globalThis.location = { origin: 'https://solwation.github.io', href: 'https://solwation.github.io/lunden-3d-apartment/' };
const { CinemaPlayer } = await import('../../../src/cinemaplayer.js');
const { COMPUTER_MEDIA, SCREEN_SHARE, computerViewer } = await import('../../../src/config.js');
const { SCREEN_CODECS, ScreenFeed, cleanScreenRelay, frameDue, decodeBlocks } = await import('../../../src/screenshare.js');
const { BlocksGame } = await import('../../../src/blocks.js');

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, notice = null, frameSeq = Math.floor(Date.now() / 250);
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const net = { ready: () => connected, id: () => id, send: (m) => { ws.send(JSON.stringify(m)); return true; } };
const sessions = new Map();
for (const info of COMPUTER_MEDIA.stations) {
  const player = new CinemaPlayer(element(), () => {}, '', { id: info.id, label: info.name, place: 'datorskärmen' });
  player.load = async function (video) { this.video = video; };
  player.onNotice = (text) => { notice = text; };
  player.net = { ready: net.ready, id: net.id, send: (m) => net.send({ ...m, screen: info.id }) }; // ComputerHub.connect
  sessions.set(info.id, { info, player, feed: new ScreenFeed(), game: null, shared: null });
}
let p = [0, 0, 0];
// ComputerHub.update: a computer's session is live while the player stands in its room (computerViewer)
const place = () => { for (const [screen, { player }] of sessions) { const inside = computerViewer(screen, p); if (player.inside && !inside) player.leave('exit'); player.inside = inside; } };
const state = () => { if (connected) ws.send(JSON.stringify({ t: 's', p, r: 0 })); };
const report = (screen, m) => {
  const { player } = sessions.get(screen);
  out({ screen, k: m.k, why: m.why ?? null, q: player.state?.q ?? null, owner: player.state?.owner ?? null, name: player.state?.name ?? '',
    power: player.state?.power ?? null, app: player.state?.app ?? null, owns: player.owns, notice });
};
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; out({ welcome: m.i }); state(); return; }
  if (m.t === 'scr') { // ComputerHub.receiveScreen
    const c = cleanScreenRelay(m), s = c && sessions.get(c.screen), pl = s?.player;
    if (!s || !pl.inside || pl.owns || pl.state?.owner !== c.i || pl.state?.app !== c.app || !s.feed.accept(c, performance.now())) return;
    out({ scr: c.screen, n: c.n, from: c.i, f: c.f, frame: decodeBlocks(c.f) });
    return;
  }
  if (m.t !== 'cinema' || !sessions.has(m.screen)) return;
  notice = null;
  const s = sessions.get(m.screen);
  s.player.receive(m);
  if (m.k === 'no' && m.why) notice = s.player.status.textContent;
  if (!s.player.owns || s.player.state?.app !== 'blocks') { s.game = null; s.shared = null; }
  report(m.screen, m);
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) state(); }, 1000);
// ComputerHub.update / shareFrame: the running game steps and the controller sends its picture when due
setInterval(() => {
  const now = performance.now();
  for (const [screen, s] of sessions) {
    if (!s.game || !s.player.owns || s.player.state?.app !== 'blocks' || !s.player.state?.power) continue;
    s.game.step(50);
    const f = SCREEN_CODECS.blocks.encode(s.game);
    if (!frameDue(s.shared, f, now, SCREEN_SHARE.hz)) continue;
    const m = { t: 'scr', screen, app: 'blocks', n: ++frameSeq, f };
    if (net.send(m)) { s.shared = { f, at: now }; out({ sent: screen, n: m.n, f }); }
  }
}, 50);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  const session = (screen) => sessions.get(screen);
  if (c.at) { p = c.at; place(); state(); }
  if (c.power) { const { player } = session(c.power[0]); if (!c.power[1]) player.close(); player.command('power', { on: c.power[1] }); } // requestPower
  if (c.claim) { const { player } = session(c.claim); player.wantsControl = true; player.awaitingPresence = !player.state; player.command('claim'); }
  if (c.close) session(c.close).player.close();
  if (c.app) { const { player } = session(c.app[0]); if (player.owns) player.command('app', { app: c.app[1] }); }
  if (c.start) { const s = session(c.start); s.game = new BlocksGame(); s.game.start(); s.shared = null; }
  if (c.play) { const g = session(c.play[0]).game; if (g) ({ left: () => g.move(-1), right: () => g.move(1), rotate: () => g.rotate(1), soft: () => g.down(true), hard: () => g.hard() })[c.play[1]]?.(); }
  if (c.leave) ws.close();
}
ws.close();
