// #3077: the fight's hearts in the HUD and the PvP points in the player's statistics, for the Unreal port
// (python/build_combat.py, tests/test_combat.py). From the web's own code:
//   * COMBAT.weapons (what counts as armed, ours and another player's `h`) and COMBAT.lives;
//   * the hearts' line (src/combat.js update: `❤ lives/max`, shown while a fight is on or a life is missing) and its place
//     under the compass (src/hudicons.css #lives: --lives-gap under the compass, on its centre line);
//   * the offline recovery (src/combat.js recoveryClock / recoverOffline: one life a real minute while not connected);
//   * the points: main.js `onHit: () => bump('pvpHits')` with SCORE.each.pvpHits, src/combat.js hit's awardPvpRange (the
//     room's award points over the base go to stats.pvpRangePoints) and `onHurt: () => penalize('pvpHurt')` with
//     SCORE.penalties.pvpHurt (stats.penalties.pvpHurt counts them).
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/combat-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { COMBAT, SCORE } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const combat = read('src/combat.js'), main = read('src/main.js'), stats = read('src/stats.js'), css = read('src/hudicons.css');
const line = (text, needle) => { const i = text.indexOf(needle); if (i < 0) throw new Error(`no ${needle}`); return text.slice(text.lastIndexOf('\n', i) + 1, text.indexOf('\n', i)); };
const TRANSCRIBED = {
  active: hash(line(combat, '  get active() {')),
  recoveryClock: hash(body(combat, '  recoveryClock(now = Date.now()) {', '\n  }\n')),
  recoverOffline: hash(body(combat, '  recoverOffline(now = Date.now()) {', '\n  }\n')),
  update: hash(body(combat, '  update(dt) {', '\n  }\n')),
  hit: hash(body(combat, '  hit(m, g) {', '\n  }\n')),
  hurt: hash(body(combat, '  hurt(m, by = null) {', '\n  }\n')),
  callbacks: hash(line(main, "onHit: () => bump('pvpHits')")),
  awardPvpRange: hash(body(stats, 'export function awardPvpRange(points) {', '\n}\n')),
  penalize: hash(body(stats, 'export function penalize(key, sub = null) {', '\n}\n')),
  livesCss: hash(line(css, '#lives {')),
};
const gap = /--lives-gap:\s*(\d+)px/.exec(css);
if (!gap) throw new Error('src/hudicons.css has no --lives-gap');
if (!/this\.healAt = now \+ 60_000/.test(combat)) throw new Error('src/combat.js recoveryClock no longer heals once a minute');
const contract = {
  formatVersion: 1, kind: 'lunden-combat-contract', generator: 'tools/unreal-engine/combat-contract.mjs', owner: '#3077',
  weapons: COMBAT.weapons, lives: COMBAT.lives, heart: '❤', livesGapPx: Number(gap[1]), healSeconds: 60,
  hitPoints: SCORE.each.pvpHits, hurtPenalty: SCORE.penalties.pvpHurt,
  counters: { hits: 'pvpHits', range: 'pvpRangePoints', hurt: 'penalties.pvpHurt' },
  transcribed: TRANSCRIBED,
};
const out = new URL('./combat-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (have !== text) { console.error('combat-contract.json is stale: run node tools/unreal-engine/combat-contract.mjs and look at the port again'); process.exit(1); }
  console.log('combat-contract: up to date');
} else {
  fs.writeFileSync(out, text);
  console.log(`combat-contract: ${COMBAT.weapons.length} weapons, ${COMBAT.lives} lives`);
}
