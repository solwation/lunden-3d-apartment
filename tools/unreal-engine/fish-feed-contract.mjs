// #2969: feeding the river fish from a swimmer's hand and scaring them, for the Windows game (the web's #1946:
// src/riverfishfeed.js FishFeed, src/riverfish.js feedStep, src/main.js riverFish.bait / onFeed, RIVER_FISH.feed in
// src/config.js). Writes fish-feed-contract.json; python/river_fish_feed.py (BP_LundenRiverFishing's coordinator and
// BP_LundenRiverFish's own offset) reads it.
// `node tools/unreal-engine/fish-feed-contract.mjs --check` fails when the web code the port follows changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const { RIVER_FISH, PLAYER } = await import('../../src/config.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };

// What the port transcribes (hashed: a change fails --check).
const feed = read('src/riverfishfeed.js'), fish = read('src/riverfish.js'), config = read('src/config.js');
const TRANSCRIBED = {
  feed: hash(body(feed, 'export class FishFeed {', '\n}\n')),
  feedStep: hash(body(fish, '  feedStep(dt, list) {', '\n  }\n')),
  config: hash(body(config, '  feed: { radius:', '},\n')),
};
// main.js's wiring the port follows (checked as lines: main.js changes often)
const LINES = [
  'const fishHearts = riverFish && new Hearts(scene, riverFish.feed.C.hearts, riverFish.feed.C.heartScale);',
  "if (riverFish) riverFish.bait = { player, mussels, busy: (id) => fishing.bite?.id === id || fishing.pending?.id === id,",
  "  onFeed: (f, at) => { fishHearts.burst(at); sfx.chew?.(at, 0.6); sfx.bubbles?.(3, 0.6); if (f) discoverCreature(`fish:${f.f.spec.name}`, 'feed'); bump('fishFeeds'); } };",
];
const main = read('src/main.js');
for (const line of LINES) if (!main.includes(line)) throw new Error(`src/main.js no longer has: ${line}`);

const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const cm = (m) => r4(m * 100);
const F = RIVER_FISH.feed;
const contract = {
  version: 1,
  source: 'src/riverfishfeed.js FishFeed, src/riverfish.js feedStep, src/main.js riverFish.bait / onFeed, src/config.js RIVER_FISH.feed',
  transcribed: TRANSCRIBED,
  // distances in cm, speeds in cm/s, times in s, the turn in degrees per second
  radiusCm: cm(F.radius), wait: F.wait, dashCm: cm(F.dash), speedCm: cm(F.speed), slowCm: cm(F.slow), sightCm: cm(F.sight),
  nearCm: cm(F.near), takeCm: cm(F.take), grabCm: cm(F.grab), leadCm: cm(F.lead), clearCm: cm(F.clear), eat: F.eat,
  giveUp: F.giveUp, scareCm: cm(F.scare), scareSpeedCm: cm(F.scareSpeed), fleeCm: cm(F.flee), fleeSpeedCm: cm(F.fleeSpeed),
  reaim: F.reaim, calm: F.calm, back: F.back, turnDeg: r4(F.turn * 180 / Math.PI), edgeCm: cm(F.edge),
  // src/pingping.js Hearts(scene, hearts, heartScale): the points' size × tan(fov / 2) m high at a pixel ratio of 1
  // (export-paddock-ponies.js heartCm), life 1.6 s, one after another 0.03 s apart
  hearts: { count: F.hearts, scale: F.heartScale, cm: r4(0.045 * F.heartScale * Math.tan(PLAYER.fov * Math.PI / 360) * 100),
    life: 1.6, stagger: 0.03 },
  // sfx.chew(at, 0.6) on the baked sfx.chew(null, 1.6) (shark-contract.json chewK, linear in k); sfx.bubbles(3, 0.6) on Bubbles3
  sounds: { chewVolume: r4(0.6 / 1.6), bubblesVolume: 0.6 },
  // the swimmer's state is a frame old for the fish: the coordinator counts a swim report this fresh (s)
  fresh: 0.25,
  // a fish not stepped for this long (out of sight, gone) loses its offset, as the web deletes an entry not in the list (s)
  forget: 0.5,
};

const out = new URL('./fish-feed-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('fish-feed-contract.json is stale: run node tools/unreal-engine/fish-feed-contract.mjs and look at the port again'); process.exit(1); }
  console.log('fish-feed-contract.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log('wrote fish-feed-contract.json');
}
