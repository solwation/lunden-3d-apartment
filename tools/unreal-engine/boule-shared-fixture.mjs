// #2681: room messages of the shared courtyard boule, played by the real room code (src/boulesync.js playBoule with
// fixed seeds): the welcome's snapshot after a valid jack, then another player's first boule with its running action.
// SharedBouleTests turns them into the game's rows (unreal/Launcher/SharedBoule.cs) and checks them against `rows`;
// test_boule_shared.py feeds those rows to the game.   node tools/unreal-engine/boule-shared-fixture.mjs [--check]
import fs from 'node:fs';
import { BOULE_SYNC, circle, freshBoule, playBoule } from '../../src/boulesync.js';

const from = [circle.x, 1.17, circle.z];
const jack = playBoule(freshBoule(), { k: 't', q: 0, aim: [circle.x, circle.z + 6] }, 11, from);
if (jack.error || jack.end.rules.phase !== 'ball') throw new Error('the fixture jack must be valid');
const ball = playBoule(jack.end, { k: 't', q: 1, aim: [circle.x + .1, circle.z + 5.6] }, 2025, from);
if (ball.error) throw new Error(ball.error);
const seats = ['webb', null];
const messages = [
  { t: 'w', i: 'self', boule: { v: BOULE_SYNC.version, e: jack.end, seats } },
  { t: 'bl', v: BOULE_SYNC.version, e: ball.end, seats, action: { start: jack.end, cmd: { k: 't', q: 1, aim: [circle.x + .1, circle.z + 5.6] }, seed: 2025, from, at: 0, ms: ball.ms, elapsed: 0 } },
];
const file = new URL('./wire/boule-shared.json', import.meta.url);
const old = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
const text = JSON.stringify({ formatVersion: 1, what: 'The shared boule room messages (#2681) and the rows the launcher makes of them (rows: written by SharedBouleTests when LUNDEN_WRITE_FIXTURE=1).', messages, rows: old.rows ?? [] }, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (JSON.stringify(old.messages) !== JSON.stringify(messages) || !old.rows?.length) throw new Error('wire/boule-shared.json is stale');
  console.log('boule-shared-fixture: current');
} else { fs.writeFileSync(file, text); console.log('boule-shared-fixture: wrote wire/boule-shared.json'); }
