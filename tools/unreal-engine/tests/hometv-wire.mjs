// #2688: the living-room TV's messages the game's player receives, played by the real room (cloudflare/cinema.js
// RoomCinema for TV_MEDIA screen `lounge`) at fixed times, for tools/unreal-engine/wire/hometv-shared.json
// (SharedHomeTvTests turns them into the launcher's rows; test_home_tv_shared.py feeds those rows to the game).
//   node tools/unreal-engine/tests/hometv-wire.mjs > tools/unreal-engine/wire/hometv-shared.json
//   then LUNDEN_WRITE_FIXTURE=1 dotnet test --filter HomeTvRowsMatchTheGameFixture (fills in `rows`)
import { RoomCinema } from '../../../cloudflare/cinema.js';

const store = new Map(), ctx = { storage: { get: async (k) => store.get(k), put: async (k, v) => store.set(k, v), delete: async (k) => store.delete(k) } };
const people = { self: { i: 'self', n: 'Klara' }, webb: { i: 'webb1', n: 'Webb' } };
const peers = [{ ws: 'self', a: people.self }, { ws: 'webb', a: people.webb }];
const out = [];
let clock = Date.UTC(2026, 11, 11, 18, 0, 0);
const realNow = Date.now;
Date.now = () => clock;
const tv = new RoomCinema(ctx, () => peers, (ws, text) => { if (ws === 'self') out.push(JSON.parse(text)); }, 'lounge');
await tv.load();
const step = (ms) => { clock += ms; };
const act = (who, m) => tv.handle(who, people[who], { q: tv.state?.q ?? 0, screen: 'lounge', ...m }, clock);
out.push({ t: 'w', i: 'self' });
tv.presence('webb', people.webb, true);
tv.presence('self', people.self, true);                       // 1: the TV's state on entering: nobody, no picture yet
act('webb', { k: 'claim' }); step(200);                        // 2: the web's remote: a short claim,
act('webb', { k: 'tv', on: true, ch: 4 }); step(100);          // 3: the TV on, programme 4,
act('webb', { k: 'release' }); step(2000);                     // 4: and control let go
act('self', { k: 'claim' }); step(150);                        // 5: the game's E: its claim,
act('self', { k: 'tv', on: true, ch: 5 }); step(100);          // 6: programme 5,
act('self', { k: 'release' }); step(2000);                     // 7: let go
act('webb', { k: 'claim' }); step(300);                        // 8: the web opens the film chooser and keeps control
act('self', { k: 'claim' }); step(300);                        // 9: refused: owned (the game's E while the web controls)
act('webb', { k: 'select', v: 'IAVdGTQxxR4' }); step(42500);   // 10: an approved film, playing from 0
act('webb', { k: 'pause', p: 42.5 }); step(300);               // 11: paused at 42.5 s
act('webb', { k: 'select', v: 'AAAAAAAAAAA' }); step(300);     // 12: a film that cannot be shown
act('webb', { k: 'stop' }); step(300);                         // 13: the film stopped: the ordinary picture again
act('webb', { k: 'release' }); step(1000);                     // 14: nobody controls
out.push({ t: 'w', i: 'self2' });                              // 15: the game reconnects (a new welcome)
peers[0].a = { i: 'self2', n: 'Klara' }; delete people.self.tv_lounge;
tv.presence('self', peers[0].a, true);                         // 16: the TV's state at once
act('webb', { k: 'claim' }); step(100);                        // 17: the web switches the TV off
act('webb', { k: 'tv', on: false, ch: 5 }); step(100);
act('webb', { k: 'release' });
Date.now = realNow;
process.stdout.write(JSON.stringify({ formatVersion: 1, what: '#2688: the living-room TV messages the game receives from the real RoomCinema; rows = SharedHomeTv.cs rows after each',
  messages: out }, null, 2) + '\n');
