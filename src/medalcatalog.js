import { OUTDOOR_CATS } from './config.js';
// The medals (achievements) with levels (#1711, part of #1709). One source for the page (src/medals.js: the menu grid, the
// spinning medal, the bonus) and the Worker (cloudflare/boards.js derives each player's levels from the counters it has
// already validated, so a client cannot invent a level). The counters are src/stats.js's own (stats[counter]); a task
// medal counts one task (stats.taskCounts[id], counter key `task_<id>`). Add a medal = add a row (and its counter to
// src/boardcatalog.js COUNTERS if it is not there: that is what the Worker accepts and rate-limits).
//
// Levels (#1748): an exponential curve with a cap. The step from level L-1 to L is base × STEP_FACTOR^(L-1), so level L is
// reached at base × (F^L − 1) / (F − 1) of the counter: with F = 1.5 the steps are 1, 1.5, 2.25 … × base and the top level
// MAX_LEVEL takes ~113 × base (the last steps are deliberately silly-hard but possible). STEP_FACTOR, MAX_LEVEL and every
// `base` are *guess*. `base` = the first level (user example: ~100 cat butts). A secret medal is shown as "???" until its
// first level is unlocked.
//
// Migration (#1748): the first release (#1711) used level L at L × base, capped at 50. Levels already unlocked are never
// taken back and their bonus is never refunded: a stored level counts up to LEGACY_MAX_LEVEL, the next level is then the
// next one on the new curve (stored level + 1; a player above MAX_LEVEL is simply done), and `legacyLevelOf` rebuilds the
// old levels of a Worker row written before `mt` existed. `oldBase` marks a medal whose base changed with #1748.
//
// #1885: a `linear` medal reaches level L at base × L (one finished round of "Hitta alla utekatter" per level, src/outdoorcathunt.js)
// and a row with `bonus` pays bonus × L for level L instead of bonusFor's curve (the largest rewards; OUTDOOR_CATS.hunt in config.js).
export const STEP_FACTOR = 1.5;
export const MAX_LEVEL = 10;
export const LEGACY_MAX_LEVEL = 50;
/** Bonus points for reaching `level` (via the ordinary score, stats.medalPoints): 10 × the level's step factor, so it follows the difficulty (*guess*): 10, 15, 23, 34 … Paid once per level and device. */
export const bonusFor = (level, medal = null) => (medal?.bonus ? medal.bonus * Math.max(1, level) : Math.round(10 * STEP_FACTOR ** (Math.max(1, level) - 1)));
export const TASK_PREFIX = 'task_';

export const MEDALS = [
  { id: 'ducks', counter: 'duckFeeds', icon: '🦆', name: 'Ankmamma', unit: 'ankor matade', base: 50 }, // #1827: first level50 is a gameplay guess
  { id: 'squirrels', counter: 'squirrelFeeds', icon: '🐿️', name: 'Ekorrvän', unit: 'ekorrar matade', base: 50 },
  { id: 'cats', counter: 'petted', icon: '🐈', name: 'Kattklappare', unit: 'katter klappade', base: 100 },
  { id: 'catfish', counter: 'catFishFeeds', icon: '🐟', name: 'Kattmatare', unit: 'fiskar till katter', base: 25 }, // #1830: first level is a gameplay guess
  { id: 'butts', counter: 'catButts', icon: '🍑', name: 'Rumpspanare', unit: 'kattrumpor sedda', base: 100, oldBase: 25 },
  { id: 'ponies', counter: 'ponyPets', icon: '🐴', name: 'Ponyvän', unit: 'hästar klappade', base: 100 },
  { id: 'flushes', counter: 'flushes', icon: '🚽', name: 'Spolmästare', unit: 'spolningar', base: 50 },
  { id: 'doors', counter: 'doors', icon: '🚪', name: 'Dörrvakt', unit: 'dörrar öppnade', base: 500 },
  { id: 'taps', counter: 'taps', icon: '💧', name: 'Kranvän', unit: 'kranar påslagna', base: 200 },
  { id: 'sat', counter: 'sat', icon: '💺', name: 'Soffpotatis', unit: 'gånger satt ner', base: 100 },
  { id: 'dance', counter: 'danceSeconds', icon: '🕺', name: 'Dansdrake', unit: 'danssekunder', base: 180 }, // #1829: three minutes (*guess*)
  { id: 'gym', counter: 'gymReps', icon: '💪', name: 'Utegymmare', unit: 'repetitioner', base: 100 }, // #1828 (*guess*)
  { id: 'washed', counter: 'washed', icon: '🧼', name: 'Diskhjälte', unit: 'saker diskade', base: 25 },
  { id: 'sandwiches', counter: 'sandwiches', icon: '🥪', name: 'Mackmästare', unit: 'mackor', base: 25 },
  { id: 'hotdogs', counter: 'hotdogs', icon: '🌭', name: 'Korvkung', unit: 'korvar med bröd', base: 25 },
  { id: 'vacuumed', counter: 'vacuumed', icon: '🧹', name: 'Dammsugarkung', unit: 'm² dammsugna', base: 500 },
  { id: 'steps', counter: 'steps', icon: '👣', name: 'Vandrare', unit: 'steg', base: 10000, oldBase: 20000 },
  // #2230: first coherent outdoor-motion batch; bases are gameplay guesses, ordinary factor/cap/bonus unchanged.
  { id: 'cycling', counter: 'cycleMetres', icon: '🚲', name: 'Cyklist', unit: 'meter cyklade', base: 1000 },
  { id: 'swimming', counter: 'swimMetres', icon: '🏊', name: 'Åsimmare', unit: 'meter simmade', base: 100 },
  { id: 'diving', counter: 'diveSeconds', icon: '🤿', name: 'Dykare', unit: 'sekunder under ytan', base: 60 },
  { id: 'stairs', counter: 'stairs', icon: '🔼', name: 'Trappspringare', unit: 'trappturer', base: 100 },
  { id: 'jetpack', counter: 'flights', icon: '🚀', name: 'Jetpackpilot', unit: 'flygningar', base: 25 },
  { id: 'astronaut', counter: 'jetpackMetres', icon: '🧑‍🚀', name: 'Astronaut', unit: 'höjdmeter uppåt med jetpack', base: 100 }, // #1857: first level100 m is a gameplay guess
  { id: 'scooter-km', counter: 'scooterMetres', icon: '🛴', name: 'Sparkcykelåkare', unit: 'meter med elsparkcykel', base: 1000 }, // #2229: first level 1 km (*guess*)
  { id: 'scooter-jumps', counter: 'scooterJumps', icon: '🦘', name: 'Kanthoppare', unit: 'hopp med elsparkcykel', base: 25 }, // #2229 (*guess*)
  { id: 'dribbles', counter: 'dribbles', icon: '🏀', name: 'Basketstudsare', unit: 'studsar', base: 500 },
  { id: 'fish', counter: 'fishCaught', icon: '🎣', name: 'Fiskelycka', unit: 'fiskar fångade i Höje å', base: 5 }, // #1754 (*guess*: a catch takes minutes)
  { id: 'outdoorcats', counter: 'outdoorCatRounds', icon: '🐾', name: 'Kattspårare', unit: 'omgångar', base: 1, linear: true, bonus: OUTDOOR_CATS.hunt.bonus, hunt: true }, // #1885: one level per round of all outdoor cats found
  { id: 'tasks', counter: 'tasks', icon: '📋', name: 'Städhjälte', unit: 'vardagsuppdrag klara', base: 20 },
  // one medal per everyday task (stats.taskCounts)
  { id: 't-makeSandwich', counter: `${TASK_PREFIX}makeSandwich`, icon: '🥪', name: 'Macksnickare', unit: 'gånger "Gör en macka"', base: 10 },
  { id: 't-resetKitchen', counter: `${TASK_PREFIX}resetKitchen`, icon: '🍽️', name: 'Köksfixare', unit: 'gånger köket återställt', base: 10 },
  { id: 't-snackClean', counter: `${TASK_PREFIX}snackClean`, icon: '🧽', name: 'Smulplockare', unit: 'gånger städat efter mellanmålet', base: 10 },
  { id: 't-tidyHall', counter: `${TASK_PREFIX}tidyHall`, icon: '🧥', name: 'Hallvärd', unit: 'gånger hallen städad', base: 10 },
  { id: 't-grillChicken', counter: `${TASK_PREFIX}grillChicken`, icon: '🍗', name: 'Grillmästare', unit: 'gånger kycklingen grillad', base: 10 },
  { id: 't-washDish', counter: `${TASK_PREFIX}washDish`, icon: '🫧', name: 'Diskmästare', unit: 'gånger diskat efter sig', base: 10 },
  { id: 't-makeBed', counter: `${TASK_PREFIX}makeBed`, icon: '🛏️', name: 'Sängbäddare', unit: 'gånger sängen bäddad', base: 10 },
  // secrets: "???" until the first level
  { id: 'falls', counter: 'falls', icon: '🩹', name: 'Klumpeduns', unit: 'fall', base: 10, secret: true },
  { id: 'burnt', counter: 'burnt', icon: '🔥', name: 'Brandchef', unit: 'brända fiskpinnar', base: 10, secret: true },
  { id: 'scooter-tunes', counter: 'scooterTunes', icon: '🔧', name: 'Trimmare', unit: 'trimmade elsparkcyklar', base: 2, secret: true }, // #2229 (*guess*; base 1 rounds to non-growing steps)
  { id: 'hugs', counter: 'pingpingHugs', icon: '🫂', name: 'Pingpings bästis', unit: 'kramar', base: 10, secret: true },
];

/** One counter's value from the stats (task counters read stats.taskCounts); a whole number, 0 when missing. */
export function counterValue(stats, counter) {
  const raw = counter.startsWith(TASK_PREFIX) ? stats?.taskCounts?.[counter.slice(TASK_PREFIX.length)] : stats?.[counter];
  const v = Math.floor(Number(raw));
  return Number.isFinite(v) && v > 0 ? v : 0;
}

/** #3477: the same with what the account's other browsers have added (stats.js setAccountBase keeps it in `stats.account`, never saved). */
export function accountValue(stats, counter) {
  const own = counterValue(stats, counter), others = Number(stats?.account?.c?.[counter]) || 0;
  return stats?.account?.best?.has(counter) ? Math.max(own, others) : own + others;
}

/** The counter value where `level` is reached on the new curve (a whole number; level 0 = 0). */
export const thresholdOf = (medal, level) => (level <= 0 ? 0 : medal.linear ? medal.base * level : Math.round(medal.base * (STEP_FACTOR ** level - 1) / (STEP_FACTOR - 1)));
/** The level a counter value gives this medal on the new curve (0 = none yet, at most MAX_LEVEL). */
export function levelOf(medal, value) {
  const v = Math.max(0, Number(value) || 0);
  let l = 0;
  while (l < MAX_LEVEL && v >= thresholdOf(medal, l + 1)) l++;
  return l;
}
/** The level the first release (#1711) gave: L × base (the old base where it changed), capped at LEGACY_MAX_LEVEL. For rows that predate `mt`. */
export const legacyLevelOf = (medal, value) => Math.min(LEGACY_MAX_LEVEL, Math.floor(Math.max(0, Number(value) || 0) / (medal.oldBase ?? medal.base)));

/** Every medal's level from a counter bag ({ counter: n }, as the Worker stores it): { medalId: level } for levels above 0. */
export function levelsFrom(counters) {
  const out = {};
  for (const m of MEDALS) { const l = levelOf(m, counters?.[m.counter]); if (l > 0) out[m.id] = l; }
  return out;
}

/** The same from the player's own stats. */
export function levelsOfStats(stats) {
  const out = {};
  for (const m of MEDALS) { const l = levelOf(m, accountValue(stats, m.counter)); if (l > 0) out[m.id] = l; }
  return out;
}

/** The old (#1711) levels from a counter bag: { medalId: level } above 0. Only for Worker rows written before `mt` existed (cloudflare/boards.js). */
export function legacyLevelsFrom(counters) {
  const out = {};
  for (const m of MEDALS) { const l = legacyLevelOf(m, counters?.[m.counter]); if (l > 0) out[m.id] = l; }
  return out;
}
