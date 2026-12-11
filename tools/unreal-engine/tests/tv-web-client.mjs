// #2688: a web player of the home TVs for SharedHomeTvTests, driven through the web's own code: one src/cinemaplayer.js
// CinemaPlayer per TV_MEDIA screen (claim, choose, play / pause / stop, release, shareTv and position) wired as
// src/tvmedia.js TVMedia does (the room socket with `screen`, onState applying the ordinary channel and on/off to the TV,
// and TVMedia.switchTv for the remote and E). The dialog, YouTube and the TV's 3D model are left out: a minimal stand-in
// DOM and a stand-in TV (isOpen, toggle, screen.channel / tune).
//   [THREE_DIR=…] node tools/unreal-engine/tests/tv-web-client.mjs ws://127.0.0.1:PORT/players Name
// stdin, one JSON per line: { "at": [x, y, z] } (the web player's feet), { "toggle": screen } / { "channel": screen } (the
//   remote's power / channel buttons, E: TVMedia.switchTv, else the local TV), { "open": screen } (the film chooser:
//   claims and keeps control), { "close": screen }, { "choose": [screen, id] }, { "cmd": [screen, "play" | "pause" | "stop"] },
//   { "leave": 1 }
// stdout, one JSON per line: { "welcome": id } and, for each home TV message, { "screen", "k", "why", "q", "owner", "name",
//   "video", "playing", "position", "tv", "owns", "isOpen", "channel", "notice" } as the web player holds them after receive().
import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

// cinemaplayer.js reaches three.js through tvsound.js / audio.js: THREE_DIR, else the checkout's node_modules/three
// (.github/workflows/launcher-tests.yml installs three@0.170.0 for the launcher tests)
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`tv-web-client: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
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
const { PROGRAMS } = await import('../../../src/screens.js');
const { TV_MEDIA, tvViewer } = await import('../../../src/config.js');

const [url, name = 'Webb'] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
let id = '', connected = false, notice = null;
const ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`, { headers: { Origin: 'https://solwation.github.io' } });
const net = { ready: () => connected, id: () => id, send: (m) => { ws.send(JSON.stringify(m)); return true; } };
// src/tvmedia.js TVMedia without its DOM and CinemaSurface: a CinemaPlayer per screen, a stand-in TV target and the
// same switchTv / connect / receive (copied: tvmedia.js imports the CSS3D surface)
const media = {
  sessions: new Map(),
  switchTv(target, kind) {
    const session = this.sessions.get(target.mediaId); if (!session || target.mediaLocked?.()) return false;
    const n = PROGRAMS.length, cur = target.screen.channel;
    return session.player.shareTv(kind === 'toggle' ? { on: !target.isOpen, ch: cur } : { on: true, ch: (cur + 1 + Math.floor(Math.random() * (n - 1))) % n });
  },
  connect(net) { for (const [id, { player }] of this.sessions) player.net = { ready: net.ready, id: net.id, send: (m) => net.send({ ...m, screen: id }) }; },
  receive(m) { this.sessions.get(m.screen)?.player.receive(m); },
};
for (const info of TV_MEDIA.screens) {
  const target = { kind: 'tv', mediaId: info.id, isOpen: false, screen: { channel: 0, tune(n) { this.channel = n; } },
    toggle() { this.isOpen = !this.isOpen; if (this.isOpen) this.screen.channel = (this.screen.channel + 1) % PROGRAMS.length; return this.isOpen; },
    channel() { if (!this.isOpen) return false; this.screen.channel = (this.screen.channel + 1) % PROGRAMS.length; return true; } };
  const player = new CinemaPlayer(element(), () => {}, '', { id: info.id, label: info.name, place: 'TV-skärmen' });
  player.load = async function (video) { this.video = video; }; // (no YouTube: the room's state is what is compared)
  player.onNotice = (text) => { notice = text; };
  // src/tvmedia.js: the controller's ordinary channel and on/off reach every viewer
  player.onState = (s) => { if (!s.tv) return; if (!!target.isOpen !== s.tv.on) target.toggle(); if (s.tv.on && target.screen.channel !== s.tv.ch % PROGRAMS.length) target.screen.tune(s.tv.ch % PROGRAMS.length); };
  media.sessions.set(info.id, { target, player });
}
media.connect(net);
let p = [3, 0, 10]; // in the living room
// TVMedia.update: a screen's session is live while the player stands in front of it (tvViewer), else left
const place = () => { for (const [screen, { player }] of media.sessions) { const inside = tvViewer(screen, p); if (player.inside && !inside) player.leave('exit'); player.inside = inside; } };
place();
const state = () => { if (connected) ws.send(JSON.stringify({ t: 's', p, r: 0 })); };
const report = (screen, m) => {
  const { player, target } = media.sessions.get(screen);
  out({ screen, k: m.k, why: m.why ?? null, q: player.state?.q ?? null, owner: player.state?.owner ?? null, name: player.state?.name ?? '',
    video: player.state?.video ?? '', playing: player.state?.playing ?? null, tv: player.state?.tv ?? null,
    position: player.state ? Math.round(player.position() * 10) / 10 : null, owns: player.owns, isOpen: target.isOpen,
    channel: target.screen.channel, notice });
};
ws.onmessage = (e) => {
  if (e.data === 'q') return;
  const m = JSON.parse(e.data);
  if (m.t === 'w') { id = m.i; connected = true; out({ welcome: m.i }); state(); return; }
  if (m.t !== 'cinema' || !media.sessions.has(m.screen)) return;
  notice = null;
  const { player } = media.sessions.get(m.screen);
  media.receive(m);
  report(m.screen, m);
};
ws.onclose = () => { out({ closed: true }); process.exit(0); };
setInterval(() => { if (connected) state(); }, 1000);
for await (const line of readline.createInterface({ input: process.stdin })) {
  const c = JSON.parse(line);
  const session = (screen) => media.sessions.get(screen);
  if (c.at) { p = c.at; place(); state(); }
  // src/remote.js press / main.js E: the shared switch, else the TV alone
  if (c.toggle) { const { target } = session(c.toggle); notice = null; if (!media.switchTv(target, 'toggle')) target.toggle(); if (notice) out({ screen: c.toggle, notice }); }
  if (c.channel) { const { target } = session(c.channel); notice = null; if (!media.switchTv(target, 'channel')) target.channel(); if (notice) out({ screen: c.channel, notice }); }
  if (c.open) session(c.open).player.show();
  if (c.close) session(c.close).player.close();
  if (c.choose) session(c.choose[0]).player.choose(c.choose[1]);
  if (c.cmd) { const { player } = session(c.cmd[0]); if (c.cmd[1] === 'pause') player.command('pause', { p: player.position() }); else player.command(c.cmd[1]); }
  if (c.leave) ws.close();
}
ws.close();
