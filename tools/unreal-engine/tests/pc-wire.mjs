// #2691 (#3221: and its YouTube film): the Lime computer's messages the game's player receives, played by the real room (cloudflare/cinema.js RoomCinema
// for COMPUTER_MEDIA station `pc-lime`, its relay of the web controller's Klossar picture made by src/screenshare.js from a
// real BlocksGame) at fixed times, for tools/unreal-engine/wire/computers-shared.json (SharedComputersTests turns them into
// the launcher's rows; test_computers_shared.py feeds those rows to the game).
//   node tools/unreal-engine/tests/pc-wire.mjs > tools/unreal-engine/wire/computers-shared.json
//   then LUNDEN_WRITE_FIXTURE=1 dotnet test --filter ComputerRowsMatchTheGameFixture (fills in `rows`)
import { RoomCinema } from '../../../cloudflare/cinema.js';
import { COMPUTER_MEDIA } from '../../../src/config.js';
import { BlocksGame } from '../../../src/blocks.js';
import { SCREEN_CODECS, cleanScreenFrame } from '../../../src/screenshare.js';

const lime = COMPUTER_MEDIA.stations.find((s) => s.id === 'pc-lime');
const store = new Map(), ctx = { storage: { get: async (k) => store.get(k), put: async (k, v) => store.set(k, v), delete: async (k) => store.delete(k) } };
const near = { p: [lime.x + .8, 0, lime.z + 1] };
const people = { self: { i: 'self', n: 'Klara', s: near }, webb: { i: 'webb1', n: 'Webb', s: near } };
const peers = [{ ws: 'self', a: people.self }, { ws: 'webb', a: people.webb }];
const out = [];
let clock = Date.UTC(2026, 11, 11, 18, 0, 0);
const realNow = Date.now;
Date.now = () => clock;
const pc = new RoomCinema(ctx, () => peers, (ws, text) => { if (ws === 'self') out.push(JSON.parse(text)); }, 'pc-lime');
await pc.load();
const step = (ms) => { clock += ms; };
const act = (who, m) => pc.handle(who, people[who], { q: pc.state?.q ?? 0, screen: 'pc-lime', ...m }, clock);
// a seeded Klossar round on the web (src/computerhub.js arcadeStart), its pictures relayed as the room does (#2241)
let seed = 7;
const game = new BlocksGame(() => ((seed = (seed * 16807) % 2147483647) / 2147483647));
let n = 1000;
const picture = () => { const f = SCREEN_CODECS.blocks.encode(game); pc.relay('webb', people.webb, cleanScreenFrame(JSON.stringify({ t: 'scr', screen: 'pc-lime', app: 'blocks', n: ++n, f })), clock); };
out.push({ t: 'w', i: 'self' });
pc.presence('webb', people.webb, true);
pc.presence('self', people.self, true);                         // 1: Lime as it stands: off, nobody
act('webb', { k: 'power', on: true }); step(300);              // 2: the web switches it on: the start page
act('webb', { k: 'claim' }); step(300);                        // 3: the web takes control
act('webb', { k: 'app', app: 'blocks' }); step(300);           // 4: and chooses Klossar
game.start(); game.move(-1); game.hard(); game.move(1); game.rotate(1); game.down(true); game.down(true);
picture(); step(300);                                          // 5: its picture
game.hard(); game.rotate(1); game.down(true);
picture(); step(300);                                          // 6: the next one
act('self', { k: 'claim' }); step(300);                        // 7: the game's claim: refused, owned
act('webb', { k: 'release' }); step(300);                      // 8: the web leaves: nobody, no picture
act('self', { k: 'claim' }); step(300);                        // 9: the game takes control
act('self', { k: 'app', app: 'menu' }); step(300);             // 10: the game's start page
act('self', { k: 'app', app: 'blocks' }); step(300);           // 11: and Klossar again
act('self', { k: 'release' }); step(1000);                     // 12: the game leaves
out.push({ t: 'w', i: 'self2' });                              // 13: the game reconnects (a new welcome)
peers[0].a = { i: 'self2', n: 'Klara', s: near }; delete people.self["tv_pc-lime"];
pc.presence('self', peers[0].a, true);                         // 14: Lime at once
act('webb', { k: 'power', on: false }); step(300);             // 15: the web switches it off
people.self = peers[0].a;                                      // (#3221: the game acts as its new connection)
act('webb', { k: 'power', on: true }); step(300);              // 16: #3221: on again
act('self', { k: 'claim' }); step(300);                        // 17: the game takes control
act('self', { k: 'select', v: 'aqz-KE-bpKQ' }); step(4000);    // 18: and picks a film: YouTube, playing
act('self', { k: 'pause', p: 4 }); step(300);                  // 19: paused at 0:04
act('self', { k: 'release' });                                 // 20: the game leaves; the film stays
Date.now = realNow;
process.stdout.write(JSON.stringify({ formatVersion: 1, what: '#2691: the Lime computer messages the game receives from the real RoomCinema and its #2241 relay; rows = SharedComputers.cs rows after each',
  messages: out }, null, 2) + '\n');
