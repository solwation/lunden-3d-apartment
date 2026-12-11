// #2678: the BIO messages the game's player receives, played by the real room (cloudflare/cinema.js RoomCinema) at fixed
// times, for tools/unreal-engine/wire/cinema-shared.json (SharedCinemaTests turns them into the launcher's rows; the PIE
// test test_cinema_shared.py feeds those rows to the game). Run: node tools/unreal-engine/tests/cinema-wire.mjs > …
import { RoomCinema } from '../../../cloudflare/cinema.js';

const store = new Map(), ctx = { storage: { get: async (k) => store.get(k), put: async (k, v) => store.set(k, v), delete: async (k) => store.delete(k) } };
const people = { self: { i: 'self', n: 'Klara' }, webb: { i: 'webb1', n: 'Webb' } };
const peers = [{ ws: 'self', a: people.self }, { ws: 'webb', a: people.webb }];
const out = [];
let clock = Date.UTC(2026, 11, 11, 15, 0, 0);
const realNow = Date.now;
Date.now = () => clock;
const cinema = new RoomCinema(ctx, () => peers, (ws, text) => { if (ws === 'self') out.push(JSON.parse(text)); });
await cinema.load();
const step = (ms) => { clock += ms; };
const act = (who, m) => cinema.handle(who, people[who], { q: cinema.state?.q ?? 0, ...m }, clock);
out.push({ t: 'w', i: 'self' });
cinema.presence('webb', people.webb, true);
cinema.presence('self', people.self, true);                // 1: the BIO's state on entering
act('webb', { k: 'claim' }); step(500);                     // 2: the web takes control
act('webb', { k: 'select', v: 'IAVdGTQxxR4' }); step(42500); // 3: and chooses a film (playing from 0)
act('webb', { k: 'pause', p: 42.5 }); step(300);             // 4: paused at 42.5 s
act('webb', { k: 'release' }); step(1000);                   // 5: nobody in control
act('self', { k: 'claim' }); step(400);                      // 6: the game takes control
act('self', { k: 'play' }); step(2000);                      // 7: and plays on
act('self', { k: 'pause', p: 44.5 }); step(300);             // 8: and pauses at 44.5 s
act('self', { k: 'release' }); step(800);                    // 9: and lets go
act('webb', { k: 'claim' }); step(300);                      // 10: the web takes control again
act('webb', { k: 'select', v: 'AAAAAAAAAAA' }); step(300);   // 11: an unavailable film
act('self', { k: 'pause', p: 1 });                           // 12: refused: the web controls
out.push({ t: 'w', i: 'self2' });                            // 13: the game reconnects
peers[0].a = { i: 'self2', n: 'Klara' }; delete people.self.ci;
cinema.presence('self', peers[0].a, true);
Date.now = realNow;
process.stdout.write(JSON.stringify({ formatVersion: 1, what: '#2678: the BIO messages the game receives from the real RoomCinema; rows = SharedCinema.cs rows after each',
  messages: out }, null, 2) + '\n');
