// #3252: the player's score total (src/stats.js totalScore / rawScore / penalize, SCORE in src/config.js) for the Unreal
// port (python/score_total.py on BPC_LundenStats, tests/test_score.py). Writes score-contract.json:
//   * `each`: points per count (SCORE.each); duckFeeds, gymReps and danceSeconds score only their `credited.<key>` counts;
//   * `daily`: how many of those counts a local day credits (#3011: scorePerDay over the points per count);
//   * `first` / `again`: points for each distinct thing the first time and for every time after (SCORE.first / again;
//     less `tasks`, paid per task below; #2876: `visited` is Unreal's `things.visited`, the rooms place_visits.py counts);
//   * `tasks`: SCORE.tasks' first / again per daily task (#2343): rawScore pays a task's paid completions (taskCounts, Unreal's
//     SG_LundenTasks Counts) as first + (count - 1) x again, plus taskBonusPoints (Unreal's BonusPoints);
//   * `penalties`: the deductions and their words (src/stats.js PENALTY_TEXT), by the id penalize counts them under
//     (#3129): SCORE.penalties' numbers, the freezer's keys at the fridge's points, and a weapon's `key:sub` (catShot:dart);
//     `fridgeMax`, the cap on the fridge's "still open" deductions per opening (src/fridge.js), stands apart;
//   * `range`: stats.pvpRangePoints, added as it is (#873); `target`: SG_LundenNerfTarget's TargetScore (targetScoreOf);
//   * `fixture`: one set of counters, distinct things and a target score, and the web's own rawScore / totalScore for it.
// The web bodies it follows are hashed: a change fails --check until the port is looked at again.
//   THREE_DIR not needed.   node tools/unreal-engine/score-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const mem = {};
globalThis.window ??= globalThis; globalThis.addEventListener ??= () => {}; globalThis.setInterval = () => 0;
globalThis.localStorage ??= { getItem: k => mem[k] ?? null, setItem(k, v) { mem[k] = v; }, removeItem(k) { delete mem[k]; } };
const { DANCE, DUCKS, FISHING, OUTDOOR_GYM, SCORE } = await import('../../src/config.js');
const S = await import('../../src/stats.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const statsJs = read('src/stats.js');
const TRANSCRIBED = {
  totalScore: hash(body(statsJs, 'export function totalScore()', '\n')),
  rawScore: hash(body(statsJs, 'export function rawScore() {', '\n}\n')),
  penalize: hash(body(statsJs, 'export function penalize(key, sub = null) {', '\n}\n')),
  renderScore: hash(body(statsJs, 'export function renderScore() {', '\n}\n')),
  creditGym: hash(body(read('src/gymscore.js'), 'export function creditGym(', '\n}\n')),
  creditDuckFeeds: hash(body(read('src/duckscore.js'), 'export function creditDuckFeeds(', '\n}\n')),
  creditDance: hash(body(read('src/dancescore.js'), 'export function creditDance(', '\n}\n')),
  targetScoreOf: hash(body(read('src/targetscore.js'), 'export function targetScoreOf(s) {', '\n}\n')),
  taskReward: hash(body(statsJs, 'export function taskReward(id) {', '\n}\n')),
};
const OTHER = new Set(['duckFeeds', 'gymReps', 'danceSeconds']), SPECIAL = new Set(['tasks']);
const each = Object.fromEntries(Object.entries(SCORE.each).filter(([k]) => !OTHER.has(k)));
const daily = { duckFeeds: DUCKS.scorePerDay, gymReps: OUTDOOR_GYM.scorePerDay, danceSeconds: DANCE.scorePerDay };
for (const k of Object.keys(daily)) {
  each[`credited.${k}`] = SCORE.each[k];
  if (!Number.isInteger(daily[k] /= SCORE.each[k])) throw new Error(`${k}: the day's ceiling is no whole number of counts`);
}
for (const [sp, pts] of Object.entries(FISHING.points)) each[`fishBySpecies.${sp}`] = pts; // #2876: rawScore's caught species
for (const [b, pts] of Object.entries(SCORE.breeds)) each[`byBreed.${b}`] = pts; // #2876: rawScore's found breeds
const first = Object.fromEntries(Object.entries(SCORE.first).filter(([k]) => !SPECIAL.has(k)));
// #2837: rawScore's SCORE.secrets: each kind found once (stats.secretKinds) and each rare kind once more (secretRare), which
// Unreal keeps as the distinct things of BumpThing('secretKinds' / 'secretRare', key): paid once, never again
const KIND_MAPS = { secretKinds: SCORE.secrets.kinds, secretRare: SCORE.secrets.rare };
Object.assign(first, KIND_MAPS);
const again = Object.fromEntries(Object.keys(first).map(k => [k, SCORE.again[k] ?? 0]));
const words = /const PENALTY_TEXT = (\{[^}]*\})/.exec(statsJs);
if (!words) throw new Error('src/stats.js has no PENALTY_TEXT');
const PENALTY_TEXT = Function(`return ${words[1]}`)();
const CAPS = new Set(['fridgeMax']);
const penalties = {}, penaltyText = {};
for (const [k, v] of Object.entries(SCORE.penalties)) {
  if (CAPS.has(k)) continue;
  const keys = k.startsWith('fridge') ? [k, k.replace('fridge', 'freezer')] : [k]; // penalize: key.replace('freezer', 'fridge')
  for (const key of keys) {
    if (typeof v === 'number') { penalties[key] = v; penaltyText[key] = PENALTY_TEXT[key] ?? ''; }
    else for (const [sub, n] of Object.entries(v)) { penalties[`${key}:${sub}`] = n; penaltyText[`${key}:${sub}`] = PENALTY_TEXT[key] ?? ''; }
  }
}

// the fixture: counters as Unreal keeps them (things.<key> = distinct things), and the same state in the web's stats
const counters = { doors: 3, 'things.doors': 2, taps: 1, 'things.taps': 1, steps: 1234, stairs: 5, pvpHits: 2, pvpRangePoints: 3,
  washed: 4, brews: 2, sat: 3, lay: 1, turbo: 1, magic: 4, cucumberSlices: 7, sandwiches: 2, handwash: 3, cleanRoom: 1, greets: 2,
  secrets: 5, secretKinds: 5, 'things.secretKinds': 3, secretRare: 1, 'things.secretRare': 1,
  duckFeeds: 30, 'credited.duckFeeds': 20, gymReps: 8, 'credited.gymReps': 8, fishCaught: 3, 'fishBySpecies.gädda': 1, 'fishBySpecies.mört': 2 };
const targetScore = 12.5;
// #2343: a first day of makeBed, washDish and snackClean (the whole set: the day bonus) and makeBed again on the next day, as
// SG_LundenTasks Counts / BonusPoints keep them; `points` is their share of the web's rawScore
const taskFixture = { counts: { makeBed: 2, washDish: 1, snackClean: 1 }, bonusPoints: SCORE.taskDayBonus };
const st = S.stats;
for (const [k, v] of Object.entries(counters)) {
  if (k.startsWith('fishBySpecies.')) (st.fishBySpecies ??= {})[k.split('.')[1]] = v;
  else if (k in KIND_MAPS || k.slice(7) in KIND_MAPS) { if (k.startsWith('things.')) st[k.slice(7)] = Object.fromEntries(Array.from({ length: v }, (_, i) => [`k${i}`, 1])); }
  else if (!k.startsWith('things.') && !k.startsWith('credited.')) st[k] = v;
}
for (const k of Object.keys(first)) {
  const times = counters[k] ?? 0;
  if (!times) continue;
  const things = counters[`things.${k}`] ?? 1; // (Unreal: a feature that names no thing counts its key as the one thing)
  st.seen[k] = Object.fromEntries(Array.from({ length: things }, (_, i) => [`${k}${i}`, 1]));
}
st.duckScore = counters['credited.duckFeeds'] * SCORE.each.duckFeeds; st.gymScore = counters['credited.gymReps'] * SCORE.each.gymReps;
st.targetScore = targetScore;
const withoutTasks = S.rawScore();
st.taskCounts = { ...taskFixture.counts }; st.taskBonusPoints = taskFixture.bonusPoints;
taskFixture.points = Math.round((S.rawScore() - withoutTasks) * 1e6) / 1e6;
const fixture = { counters, targetScore, tasks: taskFixture, raw: Math.round(S.rawScore() * 1e6) / 1e6, total: S.totalScore() };

const contract = { formatVersion: 1, kind: 'lunden-score-contract', generator: 'tools/unreal-engine/score-contract.mjs', owner: '#3252',
  each, daily, first, again, tasks: SCORE.tasks, penalties, penaltyText, fridgeMax: SCORE.penalties.fridgeMax,
  range: 'pvpRangePoints', target: { slot: 'LundenNerfTarget', field: 'TargetScore' }, label: 'Poäng', fixture, transcribed: TRANSCRIBED };
const out = new URL('./score-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (have !== text) { console.error('score-contract.json is stale: run node tools/unreal-engine/score-contract.mjs and look at the port again'); process.exit(1); }
  console.log('score-contract: up to date');
} else {
  fs.writeFileSync(out, text);
  console.log(`score-contract: ${Object.keys(each).length} each, ${Object.keys(first).length} first, fixture ${fixture.raw} -> ${fixture.total}`);
}
