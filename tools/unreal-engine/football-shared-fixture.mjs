// #2684: room messages of the shared campus football, played by the real room code (cloudflare/football.js RoomFootball
// on src/footballphysics.js with a fixed clock): the welcome (another player, `webb`, beside the second ball), webb taking
// that ball, webb's kick towards the far goal after dribbling up the pitch, and the room's state after the goal.
// SharedFootballTests turns them into the game's rows (unreal/Launcher/SharedFootball.cs, own id `self`) and checks them
// against `rows`; test_football_shared.py feeds those rows to the game.   node tools/unreal-engine/football-shared-fixture.mjs [--check]
import fs from 'node:fs';
import { FOOTBALL as C } from '../../src/config.js';
import { RoomFootball } from '../../cloudflare/football.js';
import { footballWorld } from '../../src/footballphysics.js';

let now = Date.UTC(2026, 11, 11, 12);
const ctx = { storage: { get: async () => null, put: async () => {} } };
const webb = { i: 'webb', s: null }, self = { i: 'self', s: null };
const at = (u, v) => { const [x, z] = footballWorld(C, u, v); return [x, 2.9, z]; };
self.s = { p: at(-1.5, -.65), r: 0 };
webb.s = { p: at(1.5, -.65), r: Math.PI };  // (facing +z: the far goal)
const room = new RoomFootball(ctx, C, () => {}, () => [{ ws: 'webb', a: webb }, { ws: 'self', a: self }], () => 'fixtureepoch01', () => now);
await room.ready;
const snap = () => JSON.parse(JSON.stringify(room.snapshot()));
const messages = [{ t: 'w', i: 'self', ps: [{ i: 'webb', p: webb.s.p, r: webb.s.r }], football: room.join('self', self, now) }];
now += 300; room.onState('webb', webb, now);
room.handle('webb', webb, { k: 'take', b: 1, n: 1 }, now);
if (room.state.balls[1].owner !== 'webb') throw new Error('webb must hold the second ball');
messages.push({ t: 's', i: 'webb', p: webb.s.p, r: webb.s.r }, snap());
for (let v = .4; v <= C.length / 2 - 3; v += 1.4) { now += 200; webb.s = { p: at(Math.max(.5, 1.5 - v), v), r: Math.PI }; room.onState('webb', webb, now); }
now += 200;
room.handle('webb', webb, { k: 'kick', b: 1, n: 2, d: [0, 1], w: 1 }, now);
if (room.state.balls[1].owner || !(room.state.balls[1].vel[1] > 5)) throw new Error('webb must kick the ball towards the far goal');
messages.push({ t: 's', i: 'webb', p: webb.s.p, r: webb.s.r }, snap());
for (let k = 0; k < 8; k++) { now += 200; room.onState('self', self, now); }
if (room.state.score.join() !== '0,1') throw new Error('the kick must score in the far goal: ' + JSON.stringify(room.state));
messages.push(snap());

const file = new URL('./wire/football-shared.json', import.meta.url);
const old = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
const text = JSON.stringify({ formatVersion: 1, what: 'The shared campus football room messages (#2684) and the rows the launcher makes of them for the player `self` (rows: written by SharedFootballTests when LUNDEN_WRITE_FIXTURE=1, the age cell as 0).',
  messages, rows: old.rows ?? [] }, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (JSON.stringify(old.messages) !== JSON.stringify(messages) || !old.rows?.length) throw new Error('wire/football-shared.json is stale');
  console.log('football-shared-fixture: current');
} else { fs.writeFileSync(file, text); console.log('football-shared-fixture: wrote wire/football-shared.json'); }
