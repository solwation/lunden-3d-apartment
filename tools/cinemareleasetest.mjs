// #3022: a release the room silently dropped (PLAYERS.perSecond) is sent again until the control is really gone.
// The real CinemaPlayer against the real RoomCinema, with a wire that loses chosen messages.
//   node --test tools/cinemareleasetest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { RoomCinema, cleanCinema } from '../cloudflare/cinema.js';

const element = () => ({ querySelector: () => element(), querySelectorAll: () => [], addEventListener() {}, append() {}, replaceChildren() {}, focus() {},
  showModal() { this.open = true; }, close() { this.open = false; }, childElementCount: 0, open: false, style: {}, dataset: {} });
globalThis.window = globalThis;
globalThis.addEventListener ??= () => {};
globalThis.document = { createElement: element, body: element(), addEventListener() {}, hidden: false };
let clock = 1000;
globalThis.performance = { now: () => clock };
const { CinemaPlayer } = await import('../src/cinemaplayer.js');

/** One player in front of the living-room TV; `drop(m)` says which of its messages the room throws away. */
function setup(drop = () => false) {
  const sent = [], ws = {}, a = { i: 'me', n: 'Jag' }, player = new CinemaPlayer(element(), () => {}, '', { id: 'lounge' });
  const room = new RoomCinema({ storage: { put() {}, delete() {} } }, () => [{ ws, a }], (_, text) => player.receive(JSON.parse(text)), 'lounge');
  player.net = { ready: () => true, id: () => 'me', send(m) {
    const full = { ...m, screen: 'lounge' };
    sent.push(m.k);
    if (!drop(m, sent)) room.handle(ws, a, cleanCinema(JSON.stringify(full)), 5000);
    return true;
  } };
  player.inside = true; player.wasConnected = true;
  room.presence(ws, a, true);
  const frames = (ms, inside = true) => { for (let t = 0; t < ms; t += 50) { clock += 50; player.update(inside); } };
  return { player, room, sent, ws, a, frames, owner: () => room.state?.owner ?? null };
}
const releases = (sent) => sent.filter((k) => k === 'release').length;

test('a dropped release is sent again until the room has let go', () => {
  let lose = 2;
  const t = setup((m) => m.k === 'release' && lose-- > 0);
  t.player.shareTv({ on: true, ch: 3 }); // the remote: claim, tv, release
  assert.equal(t.owner(), 'me', 'the release was lost');
  t.frames(900);
  assert.equal(releases(t.sent), 1, 'not before the room\'s one-second window has passed');
  t.frames(1300);
  assert.equal(t.owner(), null);
  assert.equal(releases(t.sent), 3);
  t.frames(5000);
  assert.equal(releases(t.sent), 3, 'nothing more once the room has answered');
});

test('an ordinary release is sent once', () => {
  const t = setup();
  t.player.shareTv({ on: true, ch: 3 });
  t.frames(5000);
  assert.equal(t.owner(), null);
  assert.equal(releases(t.sent), 1);
});

test('taking control again cancels the pending release', () => {
  let lose = true;
  const t = setup((m) => m.k === 'release' && lose);
  t.player.shareTv({ on: true, ch: 3 });
  lose = false;
  t.player.show();
  t.frames(5000);
  assert.equal(t.owner(), 'me', 'the open dialog keeps the control');
  t.player.close();
  assert.equal(t.owner(), null);
});

test('a release lost on the way out is sent again, and stops when the room says we are away', () => {
  let lose = true;
  const t = setup((m) => m.k === 'release' && lose);
  t.player.show();
  t.frames(100, false); // the player leaves the viewing spot (or the TV is locked); the room has not noticed
  assert.equal(t.owner(), 'me');
  lose = false;
  t.frames(1200, false);
  assert.equal(t.owner(), null);
  lose = true;
  t.frames(100); t.player.show(); t.frames(100, false);
  t.room.presence(t.ws, t.a, false); // now the room has: it lets go by itself
  assert.equal(t.owner(), null);
  lose = false;
  const before = releases(t.sent);
  t.frames(5000, false);
  assert.equal(releases(t.sent), before + 1, 'one more try, refused as away, then quiet');
});
