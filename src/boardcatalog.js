import { counterValue } from './medalcatalog.js';
import { OUTDOOR_CATS } from './config.js';
// The catalogue of alternative top lists (#1710, part of #1709). One source for the page (the picker in the leaderboard
// dialog, src/boards.js, which also decides which counters are synced) and the Worker (cloudflare/boards.js: which
// counters it accepts and how fast each may grow). The counters are src/stats.js's own (stats[counter]), so lists and
// the achievements (#1711, src/medalcatalog.js) cannot drift apart. Add a list = add a row; a new counter also needs `perMin`/`start`.
//
// kind 'most'  : the highest count wins; shown as "N unit".
// kind 'first' : whoever got the counter above 0 first wins; the Worker stamps the time of the first sync that has it.
// kind 'medals-total' / 'medals-top' (#1749): no counter; the Worker derives them from the medals it computed itself
//   (cloudflare/boards.js medalsOf): the sum of all levels, and the single highest level (the row carries `medal` + `level`).
//   Ties: whoever reached the value first (server times of the levels).
// counters: counter → { perMin: the most it can physically grow per minute (*guess*, a generous human maximum),
//   start: what a brand new row may bring on its first sync (an old save has history; *guess*) }.
//   everyMin (#1885): a slow counter instead grows by at most one per `everyMin` minutes since its own last raise (the row's `r`),
//   and by at most `start` on its first raise; `perMin` is then unused (per-write slack would let it climb once per write).
export const COUNTERS = {
  duckFeeds: { perMin: 100, start: 3000 }, // four ducks,2.4s cooldown: up to100 bites/minute before bread/approach time
  squirrelFeeds: { perMin: 12, start: 3000 },
  petted: { perMin: 30, start: 5000 },
  catFishFeeds: { perMin: 30, start: 3000 }, // #1830: shared indoor/outdoor raw-fish feeds, generous multi-cat maximum (*guess*)
  catButts: { perMin: 30, start: 5000 },
  ponyPets: { perMin: 20, start: 3000 },
  flushes: { perMin: 30, start: 5000 },
  doors: { perMin: 60, start: 20000 },
  lids: { perMin: 40, start: 5000 },
  taps: { perMin: 60, start: 10000 },
  sat: { perMin: 30, start: 5000 },
  washed: { perMin: 40, start: 5000 },
  sandwiches: { perMin: 6, start: 2000 },
  tasks: { perMin: 6, start: 2000 },
  vacuumed: { perMin: 60, start: 20000 }, // m², rounded
  steps: { perMin: 500, start: 2_000_000 },
  // #2230: generous physical bounds / old-save allowances (*guess*), separate from #2229 scooter counters.
  cycleMetres: { perMin: 720, start: 100_000 }, // bicycle's 11 m/s ceiling = 660 m/min
  swimMetres: { perMin: 180, start: 10_000 }, // .9 m/s + at most1.8 m/s stroke = 162 m/min, current excluded
  diveSeconds: { perMin: 60, start: 3600 }, // actual simulated seconds, never faster than time
  dribbles: { perMin: 150, start: 50000 },
  danceSeconds: { perMin: 60, start: 100000 }, // #1829: real whole seconds
  gymReps: { perMin: 30, start: 10000 }, // #1828: fastest full cycle 2.4s = 25/min, plus headroom (*guess*)
  // for the medals (#1711, src/medalcatalog.js); task_<id> is stats.taskCounts[id]
  stairs: { perMin: 60, start: 20000 },
  flights: { perMin: 10, start: 1000 },
  jetpackMetres: { perMin: 1200, start: 100000 }, // #1857: 18 m/s thin-air cap = 1080 m/min; bounded allowance
  hotdogs: { perMin: 6, start: 2000 },
  falls: { perMin: 20, start: 2000 },
  burnt: { perMin: 10, start: 1000 },
  pingpingHugs: { perMin: 30, start: 2000 },
  fishCaught: { perMin: 6, start: 500 }, // #1754: a cast, a wait of seconds at the least and a strike (FISHING.wait.min)
  task_makeSandwich: { perMin: 3, start: 500 },
  task_resetKitchen: { perMin: 3, start: 500 },
  task_snackClean: { perMin: 3, start: 500 },
  task_tidyHall: { perMin: 3, start: 500 },
  task_grillChicken: { perMin: 3, start: 500 },
  task_washDish: { perMin: 3, start: 500 },
  task_makeBed: { perMin: 3, start: 500 },
  // #1885: finished rounds of "Hitta alla utekatter" (src/outdoorcathunt.js): a round means walking the whole block (OUTDOOR_CATS.hunt)
  outdoorCatRounds: { perMin: 0, start: OUTDOOR_CATS.hunt.start, everyMin: OUTDOOR_CATS.hunt.everyMin },
  // #2229: the e-scooters (src/scooters.js; *guess* limits). Metres: a tuned scooter's 90 km/h = 1500 m/min. Jumps: a kerb hop takes
  // at least about a second. The best jump (cm) and top speed (km/h) are best values, not sums: one jump may add its whole height
  // (a flight off a ledge stays under SCOOTER.jump.maxCm = 2000), the top speed is reached within a minute (90 + a downhill margin).
  scooterMetres: { perMin: 1600, start: 200000 },
  scooterJumps: { perMin: 60, start: 5000 },
  scooterJumpCm: { perMin: 2000, start: 2000, best: true }, // best: an account's rows take the highest, not the sum (#3477)
  scooterTopKmh: { perMin: 100, start: 100, best: true },
  scooterTunes: { perMin: 6, start: 200 }, // the hatch takes SCOOTER.tune.time 10 s
};

export const BOARD_LISTS = [
  { id: 'styrkelyft', kind: 'most', counter: 'gymReps', title: 'Styrkelyft', unit: 'rep' },
  { id: 'medaljer-total', kind: 'medals-total', title: 'Flest utmärkelser 🏅', unit: 'utmärkelser' },
  { id: 'medaljer-hogsta', kind: 'medals-top', title: 'Högsta utmärkelse 🏆' },
  { id: 'flest-duckFeeds', kind: 'most', counter: 'duckFeeds', title: 'Flest ankor matade', unit: 'matningar' },
  { id: 'flest-squirrelFeeds', kind: 'most', counter: 'squirrelFeeds', title: 'Flest ekorrar matade', unit: 'ekorrar' },
  { id: 'flest-petted', kind: 'most', counter: 'petted', title: 'Flest klappade katter', unit: 'klappar' },
  { id: 'flest-catButts', kind: 'most', counter: 'catButts', title: 'Flest kattrumpor sedda', unit: 'rumpor' },
  { id: 'flest-ponyPets', kind: 'most', counter: 'ponyPets', title: 'Flest klappade hästar', unit: 'klappar' },
  { id: 'flest-flushes', kind: 'most', counter: 'flushes', title: 'Flest spolningar', unit: 'spolningar' },
  { id: 'flest-doors', kind: 'most', counter: 'doors', title: 'Flest öppnade dörrar', unit: 'dörrar' },
  { id: 'flest-lids', kind: 'most', counter: 'lids', title: 'Flest toalettlock uppfällda', unit: 'lock' },
  { id: 'flest-taps', kind: 'most', counter: 'taps', title: 'Flest påslagna kranar', unit: 'kranar' },
  { id: 'flest-sat', kind: 'most', counter: 'sat', title: 'Flest gånger satt ner', unit: 'gånger' },
  { id: 'flest-washed', kind: 'most', counter: 'washed', title: 'Mest diskat för hand', unit: 'disk' },
  { id: 'flest-sandwiches', kind: 'most', counter: 'sandwiches', title: 'Flest mackor', unit: 'mackor' },
  { id: 'flest-tasks', kind: 'most', counter: 'tasks', title: 'Flest klara vardagsuppdrag', unit: 'uppdrag' },
  { id: 'flest-vacuumed', kind: 'most', counter: 'vacuumed', title: 'Mest dammsugat', unit: 'm²' },
  { id: 'flest-steps', kind: 'most', counter: 'steps', title: 'Flest steg', unit: 'steg' },
  { id: 'flest-dribbles', kind: 'most', counter: 'dribbles', title: 'Flest basketstudsar', unit: 'studsar' },
  { id: 'hogsta-scooterhopp', kind: 'most', counter: 'scooterJumpCm', title: 'Högsta hopp med elsparkcykel', unit: 'cm' }, // #2229
  { id: 'forst-catButts', kind: 'first', counter: 'catButts', title: 'Först att se en kattrumpa' },
  { id: 'forst-duckFeeds', kind: 'first', counter: 'duckFeeds', title: 'Först att mata en anka' },
  { id: 'forst-squirrelFeeds', kind: 'first', counter: 'squirrelFeeds', title: 'Först att mata en ekorre' },
  { id: 'forst-ponyPets', kind: 'first', counter: 'ponyPets', title: 'Först att klappa en häst' },
  { id: 'forst-flushes', kind: 'first', counter: 'flushes', title: 'Först att spola på toaletten' },
  { id: 'forst-vacuumed', kind: 'first', counter: 'vacuumed', title: 'Först att dammsuga' },
  { id: 'forst-tasks', kind: 'first', counter: 'tasks', title: 'Först med ett vardagsuppdrag' },
  { id: 'forst-sandwiches', kind: 'first', counter: 'sandwiches', title: 'Först att göra en macka' },
];

/** The counter values to sync: whole numbers, only counters that exist and are above 0. */
export function boardCounters(stats) {
  const out = {};
  for (const k of Object.keys(COUNTERS)) {
    const v = counterValue(stats, k);
    if (v > 0) out[k] = v;
  }
  return out;
}
