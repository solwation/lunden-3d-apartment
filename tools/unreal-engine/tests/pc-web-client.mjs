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
//   #2695: { "meteors": screen } (a Meteoriter round with src/meteors.js, steered by a fixed pattern, shared with
//   SCREEN_CODECS.meteors while we control), { "top": game } (GameBoards.refresh, forced) and { "submit": [game, result] }
//   (GameBoards.submit with the web's own player id; the client's third argument is the Worker's http origin)
// stdout, one JSON per line: { "welcome": id }; for each computer message { "screen", "k", "why", "q", "owner", "name",
//   "power", "app", "owns", "notice" }; for each accepted picture { "scr", "n", "from", "frame": decodeBlocks(f) }; for each
//   sent picture { "sent", "n", "f", "app" }; #2695: for each list { "top": game, "rows": GameBoards.top(game), "global" }.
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
const store = new Map(); // (the profile's localStorage for GameBoards' local rounds)
globalThis.localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) };
const { CinemaPlayer } = await import('../../../src/cinemaplayer.js');
const { COMPUTER_MEDIA, SCREEN_SHARE, computerViewer } = await import('../../../src/config.js');
const { SCREEN_CODECS, ScreenFeed, cleanScreenRelay, frameDue, decodeBlocks } = await import('../../../src/screenshare.js');
const { BlocksGame } = await import('../../../src/blocks.js');
const { MeteorsGame } = await import('../../../src/meteors.js');
const { GameBoards } = await import('../../../src/gameboards.js');

const [url, name = 'Webb', http = ''] = process.argv.slice(2);
const playerId = `web-${process.pid}-player`; // (lunden.playerId)
const boards = new GameBoards({ url: http, id: () => playerId, name: () => name, look: () => '' });
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, notice = null, frameSeq = Math.floor(Date.now() / 250);
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
// #3088: like src/ghosts.js (GHOSTS.hz), one message per 200 ms at most: a waiting command first, then the newest due
// screen frame, then our state. A state a second plus four frames a second plus a command went over the room's
// PLAYERS.perSecond (6), which drops the excess silently (a lost close: OnlookersRecordsAndReconnects…).
const outbox = [], frames = new Map(); // screen → { m, s, f, at } (only the newest frame of a screen waits)
let lastSent = -Infinity, stateDue = false;
function pump() {
  const now = performance.now();
  if (!connected || now - lastSent < 200) return;
  if (outbox.length) ws.send(JSON.stringify(outbox.shift()));
  else if (frames.size) {
    const [screen, w] = frames.entries().next().value; frames.delete(screen);
    ws.send(JSON.stringify(w.m)); w.s.shared = { f: w.f, at: now }; out({ sent: screen, app: w.m.app, n: w.m.n, f: w.f });
  } else if (stateDue) { stateDue = false; ws.send(JSON.stringify({ t: 's', p, r: 0 })); }
  else return;
  lastSent = now;
}
setInterval(pump, 20);
const net = { ready: () => connected, id: () => id, send: (m) => { outbox.push(m); pump(); return true; } };
const sessions = new Map();
for (const info of COMPUTER_MEDIA.stations) {
  const player = new CinemaPlayer(element(), () => {}, '', { id: info.id, label: info.name, place: 'datorskärmen' });
  player.load = async function (video) { this.video = video; };
  player.onNotice = (text) => { notice = text; };
  player.net = { ready: net.ready, id: net.id, send: (m) => net.send({ ...m, screen: info.id }) }; // ComputerHub.connect
  sessions.set(info.id, { info, player, feed: new ScreenFeed(), game: null, shared: null, app: 'blocks' });
}
let p = [0, 0, 0];
// ComputerHub.update: a computer's session is live while the player stands in its room (computerViewer)
const place = () => { for (const [screen, { player }] of sessions) { const inside = computerViewer(screen, p); if (player.inside && !inside) player.leave('exit'); player.inside = inside; } };
const state = () => { stateDue = true; pump(); };
const report = (screen, m) => {
  const { player } = sessions.get(screen);
  out({ screen, k: m.k, why: m.why ?? null, q: player.state?.q ?? null, owner: player.state?.owner ?? null, name: player.state?.name ?? '',
    power: player.state?.power ?? null, app: player.state?.app ?? null, owns: player.owns, notice,
    video: player.state?.video ?? null, playing: player.state?.playing ?? null }); // (#3221: the YouTube app's film)
};
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; out({ welcome: m.i }); state(); return; }
  if (m.t === 'scr') { // ComputerHub.receiveScreen
    const c = cleanScreenRelay(m), s = c && sessions.get(c.screen), pl = s?.player;
    if (!s || !pl.inside || pl.owns || pl.state?.owner !== c.i || pl.state?.app !== c.app || !s.feed.accept(c, performance.now())) return;
    out({ scr: c.screen, app: c.app, n: c.n, from: c.i, f: c.f, frame: SCREEN_CODECS[c.app].decode(c.f) });
    return;
  }
  if (m.t !== 'cinema' || !sessions.has(m.screen)) return;
  notice = null;
  const s = sessions.get(m.screen);
  s.player.receive(m);
  if (m.k === 'no' && m.why) notice = s.player.status.textContent;
  if (!s.player.owns || s.player.state?.app !== s.app) { s.game = null; s.shared = null; }
  report(m.screen, m);
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) state(); }, 1000);
// ComputerHub.update / shareFrame: the running game steps and the controller sends its picture when due
setInterval(() => {
  const now = performance.now();
  for (const [screen, s] of sessions) {
    if (!s.game || !s.player.owns || s.player.state?.app !== s.app || !s.player.state?.power) continue;
    if (s.app === 'meteors') { s.t = (s.t ?? 0) + 3; const t = s.t; s.game.input = { left: t % 240 < 60, right: t % 240 >= 150 && t % 240 < 180, thrust: t % 120 < 30, fire: t % 20 < 2 }; }
    s.game.step(50);
    const f = SCREEN_CODECS[s.app].encode(s.game);
    if (!frameDue(s.shared, f, now, SCREEN_SHARE.hz)) continue;
    frames.set(screen, { m: { t: 'scr', screen, app: s.app, n: ++frameSeq, f }, s, f }); // (sent, and `shared`, by pump)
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
  if (c.select) { const { player } = session(c.select[0]); if (player.owns) player.command('select', { v: c.select[1] }); } // #3221: CinemaPlayer.choose
  if (c.start) { const s = session(c.start); s.app = 'blocks'; s.game = new BlocksGame(); s.game.start(); s.shared = null; }
  if (c.meteors) { const s = session(c.meteors); s.app = 'meteors'; s.t = 0; s.game = new MeteorsGame(); s.game.start(); s.shared = null; }
  if (c.top) { await boards.refresh(c.top, true); out({ top: c.top, rows: boards.top(c.top), global: boards.global(c.top) }); }
  if (c.submit) { await boards.submit(c.submit[0], c.submit[1]); out({ top: c.submit[0], rows: boards.top(c.submit[0]), global: boards.global(c.submit[0]) }); }
  if (c.play) { const g = session(c.play[0]).game; if (g) ({ left: () => g.move(-1), right: () => g.move(1), rotate: () => g.rotate(1), soft: () => g.down(true), hard: () => g.hard() })[c.play[1]]?.(); }
  if (c.leave) ws.close();
}
ws.close();
