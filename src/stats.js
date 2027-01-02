import {creditFootball} from './footballcredit.js';
import { creditPump } from './gympump.js';
import { danceScoreOf, creditDance } from './dancescore.js';
import { playerLocalStorage as localStorage } from './playerprofiles.js';
// Visitor statistics (cats found and petted, doors, steps …), kept in localStorage so they
// survive a reload. The panel is hidden (Tab held / T / the 📊 button shows it); instead a
// small badge ("✋ Klappat katt +1") pops up for each counted event.
import { KISS, SECRET, SCORE, FISHING } from './config.js';
import { targetScoreOf, creditTarget } from './targetscore.js';
import { addCount } from './statcount.js';
import { creditMovement, MOVEMENT_COUNTERS } from './movementstats.js';
import { creditDuckFeeds, duckScoreOf } from './duckscore.js';
import { gymScoreOf, creditGym } from './gymscore.js';
import { huntState, findOutdoorCat } from './outdoorcathunt.js';
import { COUNTERS } from './boardcatalog.js';
import { accountValue } from './medalcatalog.js';
const KEY = 'lunden.stats';

const fresh = () => ({ love: 0, loveReceipts: [], pvpKills: 0, killReceipts: {}, cats: 0, rare: 0, byVariant: {}, petted: 0, ponyPets: 0, squirrelFeeds: 0, hedgehogFeeds: 0, wormsDug: 0, fishFeeds: 0, duckFeeds: 0, duckScore: 0, duckFeedDay: null, doors: 0, lids: 0, flushes: 0, taps: 0, fridge: 0, appliances: 0, cabinets: 0, beer: 0, coffee: 0, fish: 0, turbo: 0, shots: 0, fried: 0, burnt: 0, catFish: 0, chicken: 0, wine: 0, champagne: 0, whisky: 0, milk: 0, kask: 0, posted: 0, thrown: 0, lights: 0, sat: 0, lay: 0, steps: 0, metres: 0, stairs: 0, danceSeconds: 0, danceScore: 0, danceRewardDay: null, gymPump: null, jetpackMetres: 0, gymReps: 0, gymScore: 0, gymRewardDay: null, seconds: 0, visited: {}, secrets: 0, secretKinds: {}, catPhotos: 0, grill: 0, hood: 0, songs: 0, carMusic: 0, read: 0, car: 0, magic: 0, target: 0, baskets: 0, threes: 0, freeThrows: 0, twoPointers: 0, basketPoints: 0, footballGoals: 0, footballRecord: null,
  cycleMetres: 0, swimMetres: 0, diveSeconds: 0,
  byBreed: {}, seen: {}, secretRare: {}, tv: 0, pc: 0, parasol: 0, clock: 0, calendar: 0, cooked: 0, brews: 0, drawn: 0, splashes: 0, cuts: 0, dribbles: 0, catButts: 0, shattered: 0, shatterRange: 0, pingpingHugs: 0, blinds: 0, curtains: 0, airfried: 0, clips: 0, penalties: {}, penaltyPoints: 0, kittens: 0, kittenPets: 0, petsByBreed: {}, hugsByBreed: {}, vacuumed: 0, tasks: 0, taskCounts: {}, taskRewardDays: {}, taskBonusDays: {}, taskBonusPoints: 0, taskDay: null, mieleDay: null, legacyTaskPoints: 0, pvpRangePoints: 0, medals: {}, medalsSeeded: false, medalPoints: 0, fishCaught: 0, fishBySpecies: {}, fishEaten: 0, outdoorCatRounds: 0, outdoorCatsFound: [], scooterMetres: 0, scooterJumps: 0, scooterJumpCm: 0, scooterTopKmh: 0, scooterTunes: 0 }); // #2229: the e-scooters


function load() {
  try {
    const old = JSON.parse(localStorage.getItem(KEY) ?? '{}'), s = { ...fresh(), ...old };
    // statistics from before the balanced score: cats without a breed count as huskatt / perser, and every kind of
    // thing done before counts as one distinct thing
    if (!old.byBreed && s.cats) s.byBreed = { huskatt: s.cats - s.rare, ...(s.rare ? { perser: s.rare } : {}) };
    if (!old.seen) for (const k of Object.keys(SCORE.first)) if (typeof s[k] === 'number' && s[k] > 0) s.seen[k] = { tidigare: 1 };
    s.loveReceipts = Array.isArray(s.loveReceipts) ? s.loveReceipts.filter(id => typeof id === 'string' && id.length <= 80).slice(-KISS.receipts) : [];
    if (!old.taskCounts) { // retain already-earned generic task points when upgrading #709
      const distinct = Object.keys(s.seen.tasks ?? {}).length;
      s.legacyTaskPoints = distinct * SCORE.first.tasks + Math.max(0, s.tasks - distinct) * SCORE.again.tasks;
    }
    if (!s.taskRewardDays || typeof s.taskRewardDays !== 'object' || Array.isArray(s.taskRewardDays)) s.taskRewardDays = {};
    if (!s.taskBonusDays || typeof s.taskBonusDays !== 'object' || Array.isArray(s.taskBonusDays)) s.taskBonusDays = {};
    if (!Number.isFinite(s.taskBonusPoints) || s.taskBonusPoints < 0) s.taskBonusPoints = 0;
    if (!s.killReceipts || typeof s.killReceipts !== 'object' || Array.isArray(s.killReceipts)) s.killReceipts = {};
    if (!Number.isSafeInteger(s.pvpKills) || s.pvpKills < 0) s.pvpKills = 0;
    for (const k of MOVEMENT_COUNTERS) if (!Number.isFinite(s[k]) || s[k] < 0) s[k] = 0;
    if (!Number.isFinite(s.jetpackMetres) || s.jetpackMetres < 0) s.jetpackMetres = 0;
    for (const k of ['scooterMetres', 'scooterJumps', 'scooterJumpCm', 'scooterTopKmh', 'scooterTunes']) if (!Number.isFinite(s[k]) || s[k] < 0) s[k] = 0; // #2229
    huntState(s); // #1885
    return s;
  } catch {
    return fresh();
  }
}

export const stats = load();

// #3477: what the player's other browsers have added to the account: { score, c }. Shown on top of this browser's own numbers,
// never saved with them and never sent (the Worker adds the rows up itself), so nothing can be counted twice.
const BEST = new Set(Object.keys(COUNTERS).filter((k) => COUNTERS[k].best));
Object.defineProperty(stats, 'account', { value: { score: 0, c: {}, best: BEST }, enumerable: false });
export function setAccountBase({ score = 0, c = {} } = {}) {
  Object.assign(stats.account, { score, c: c ?? {} });
  lastScore = null; // the others' points are not a "+N" of ours
  renderScore();
}
/** The statistics with the account's counters, for reading only. */
function accountStats() {
  const all = { ...stats };
  for (const k of Object.keys(stats.account.c)) if (typeof (stats[k] ?? 0) === 'number') all[k] = BEST.has(k) ? accountValue(stats, k) : (stats[k] ?? 0) + stats.account.c[k];
  return all;
}
let dirty = false;
let scoreEl = null, plusEl = null, plusTimer = 0, plusSum = 0, lastScore = null;

// Badge text per counter; counters missing here (metres, seconds) never get a badge
const BADGES = {
  footballGoals: '⚽ Mål +1',
  petted: '✋ Klappat katt', ponyPets: '🐴 Klappat en häst', squirrelFeeds: '🐿️ Matat en ekorre', hedgehogFeeds: '🦔 Matat en igelkott', wormsDug: '🪱 Grävt upp en mask', fishFeeds: '🐟 Matat en fisk', duckFeeds: '🦆 Matat en anka', doors: '🚪 Dörr öppnad', lids: '🚽 Toalettlock', flushes: '🌊 Spolat', toiletPaper: '🧻 Toapapper slängt', handwash: '🧼 Tvättat händerna', handdry: '🧺 Torkat händerna', taps: '💧 Kran påslagen',
  fridge: '🍗 Kylskåpet öppnat', appliances: '🍳 Ugn/mikro öppnad', cabinets: '🗄 Skåp öppnat', beer: '🍺 Klunk öl', coffee: '☕ Klunk kaffe', turbo: '⚡ Kaffeturbo!', fish: '🐟 Fiskpinne uppäten', fruit: '🍎 Frukt uppäten', fried: '🍳 Fiskpinne stekt', airfried: '🍟 Airfryern klar', toaster: '🍞 Brödrosten rostar', fries: '🍟 Pommes uppäten', sandwiches: '🥪 Du gjorde en macka!', hotdogs: '🌭 Korv med bröd!', friesCooked: '🍟 Pommes frites klara', friesBurnt: '🔥 Pommes brända', burnt: '🔥 Fiskpinne bränd', catFish: '🐈 Katten åt en fiskpinne', catFishFeeds: '🐈 Katten åt en rå fisk', catButts: '🍑 Kattens rumpa', chicken: '🍗 Kycklingbit uppäten', fishEaten: '🐟 Fisken är uppäten', fishCooked: '🔥 Fisken är klar', sharkFin: '🦈 En haj i Höje å! Hajfenan är din.', wine: '🍷 Klunk vin', champagne: '🥂 Klunk champagne', whisky: '🥃 Klunk whisky', milk: '🥛 Klunk mjölk', kask: '☕ Klunk kaffekask', lights: '💡 Lampa tänd', stairs: '🔼 Trapptur', gymReps: '💪 Träningsrepetition',
  love: '💕 Kärlek +100', pvpHits: '🎯 Träffade en spelare', greets: '👋 Hälsade på en spelare', olof: '👋 Vinkat till Olof', sat: '💺 Satt ner', lay: '🛏 Lagt sig', posted: '📌 Teckning uppsatt', thrown: '🗑 Teckning slängd',
  grilledChicken: '🍗 Kycklingen är grillad', catPhotos: '📸 Kattfoto', cooked: '🍗 Kycklingen är klar', brews: '☕ Kaffet är klart', tv: '📺 Tv på', pc: '🎮 Datorn på', parasol: '⛱ Parasollet', clock: '🕰 Väggklockan', calendar: '📅 Kattkalendern', grill: '🔥 Grillen tänd', hood: '🌀 Fläkten på', songs: '🎵 Musik på', carMusic: '🚗 Musik i bilen', read: '📖 Läste boken', pingpingHugs: '🐧 Kramat Pingping', mieleHugs: '💖 Kramat Miele', car: '🚗 Bilen kallad', magic: '✨ Trolleri', blinds: '🖼 Plisségardin', curtains: '🦓 Gardinerna', clips: '📱 Nytt klipp', nest: '🔊 Smart högtalare', roofs: '🏠 Uppe på taket', liftFloors: '🏢 Hissen', flights: '🚀 Jetpacken lyfter',
  scooterJumps: '🛴 Hopp med elsparkcykeln', scooterTunes: '🔧 Elsparkcykeln är trimmad', // #2229
  kittens: '🐾 Kattunge!', washed: '🧽 Diskat', dishwasher: '🍽 Disken är klar', rubbishOut: '🗑 Soporna utburna', tasks: '📋 Uppdrag utfört!',
};
const STEP_BADGE = 100; // a badge every 100 steps

let badgeEl = null;
/** Where the badges go (an empty container in the HUD). */
export const setBadgeElement = (el) => { badgeEl = el; };

/** Pop up a badge; the same text again while it is still shown adds to its count. */
export function badge(text, count = true) {
  if (!badgeEl) return;
  let b = [...badgeEl.children].find((c) => c.dataset.text === text);
  if (b) {
    b.dataset.n = Number(b.dataset.n) + 1;
    clearTimeout(b.timer);
    b.classList.remove('bump');
    void b.offsetWidth; // restart the pop animation
  } else {
    b = document.createElement('div');
    b.dataset.text = text;
    b.dataset.n = 1;
    badgeEl.append(b);
    while (badgeEl.children.length > 4) badgeEl.firstChild.remove();
  }
  b.textContent = count ? `${text} +${b.dataset.n}` : text;
  b.classList.add('bump');
  b.timer = setTimeout(() => b.remove(), 2600);
}

// --- the score in the HUD (#197): totalScore() top left (#score), a "+N" popping up when it grows ---
/** Where the score goes: a container in the HUD. */
export function setScoreElement(el) {
  scoreEl = el;
  el.innerHTML = '<span class="score-main"><span class="label">Poäng</span> <b class="score-val"></b><span class="plus"></span></span><span id="presence" aria-label="Besökare online"></span>';
  plusEl = el.querySelector('.plus');
  renderScore();
}
/** Show the current total; if it grew since last time, pop up the difference (summed while it shows). */
export function renderScore() {
  if (!scoreEl) return;
  const t = totalScore();
  const valEl = scoreEl.querySelector('.score-val') || scoreEl.querySelector('b');
  if (valEl) valEl.textContent = t.toLocaleString('sv-SE');
  if (lastScore !== null && t > lastScore) {
    plusSum = (plusTimer ? plusSum : 0) + (t - lastScore);
    plusEl.textContent = `+${plusSum}`;
    plusEl.classList.remove('pop'); void plusEl.offsetWidth; plusEl.classList.add('pop');
    clearTimeout(plusTimer);
    plusEl.classList.remove('minus');
    plusTimer = setTimeout(() => { plusTimer = 0; plusEl.textContent = ''; plusEl.classList.remove('pop'); }, 1800);
  }
  lastScore = t;
}

/** A deduction pops up red next to the score: "−N" and why (#288). */
function showMinus(pts, reason) {
  if (!plusEl) return;
  clearTimeout(plusTimer);
  plusTimer = 0; plusSum = 0;
  plusEl.textContent = `−${pts} ${reason}`;
  plusEl.classList.add('minus');
  plusEl.classList.remove('pop'); void plusEl.offsetWidth; plusEl.classList.add('pop');
  plusTimer = setTimeout(() => { plusTimer = 0; plusEl.textContent = ''; plusEl.classList.remove('pop', 'minus'); }, 2600);
}

/** The visitor's score (#198): SCORE in config — points per event, per distinct thing the first time and less every
 * time after, cats by breed, the secret drawer by kind. */
export function totalScore() { return Math.floor(Math.max(0, stats.account.score + rawScore() - (stats.penaltyPoints ?? 0)) + 1e-9); }
/** This browser's own part of it: what is sent to the top list (#3477). */
export function ownScore() { return Math.floor(Math.max(0, rawScore() - (stats.penaltyPoints ?? 0)) + 1e-9); }
/** The score before rounding down (the small points for repeats are fractions). */
export function rawScore() {
  const S = SCORE, n = (o) => Object.keys(o ?? {}).length;
  let t = 0;
  for (const [k, pts] of Object.entries(S.each)) if (k !== 'duckFeeds' && k !== 'gymReps' && k !== 'danceSeconds') t += (stats[k] ?? 0) * pts;
  t += duckScoreOf(stats); // #1827: bounded daily duck reward, not counter × uncapped points
  t += danceScoreOf(stats);
  t += gymScoreOf(stats); // #1828: all repetitions count, only awarded daily-capped points score
  t += targetScoreOf(stats); // #1708: low conversion, daily cap
  t += stats.pvpRangePoints ?? 0; // #873: extra distance reward; legacy pvpHits still supply the unchanged base
  t += stats.legacyTaskPoints ?? 0;
  t += stats.taskBonusPoints ?? 0; // awarded amounts survive later tuning of SCORE.taskDayBonus
  for (const [id, count] of Object.entries(stats.taskCounts ?? {})) {
    const reward = S.tasks[id];
    if (reward && count > 0) t += stats.seen.tasks?.[id] ? count * reward.again : reward.first + (count - 1) * reward.again;
  }
  for (const [k, pts] of Object.entries(S.first)) {
    if (k === 'tasks') continue; // variable rewards are counted per task above (#709)
    const things = n(k === 'visited' ? stats.visited : k === 'coats' ? stats.byVariant : stats.seen[k]);
    const times = typeof stats[k] === 'number' ? stats[k] : things; // (rooms and coats are only counted as things)
    t += things * pts + Math.max(0, times - things) * (S.again[k] ?? 0);
  }
  for (const [b, pts] of Object.entries(S.breeds)) t += (stats.byBreed[b] ?? 0) * pts;
  for (const [sp, pts] of Object.entries(FISHING.points)) t += (stats.fishBySpecies?.[sp] ?? 0) * pts; // #1754: rarer fish, more points
  t += n(stats.secretKinds) * S.secrets.kinds + n(stats.secretRare) * S.secrets.rare;
  return t;
}

/** The target's own points (#1708): the statistic counts them all, the game score only a small, daily-capped part. */
export function awardTarget(pts) {
  creditTarget(stats, pts); // first: an older save converts its points so far before this shot is added
  stats.target = (stats.target ?? 0) + pts;
  dirty = true;
  renderScore();
}

/** Count `n` of `key`; `id` names the thing (a door, a lamp …) for the bigger points the first time (SCORE.first).
 * The badge for those only shows the first time. */
export function bump(key, n = 1, id = key) {
  if ((key === 'jetpackMetres' || key === 'scooterMetres') && (!Number.isFinite(n) || n <= 0)) return; // (#2229: metres ridden, fractional)
  if (key === 'danceSeconds' && (!Number.isSafeInteger(n) || n <= 0)) return;
  if (key === 'gymReps' && (!Number.isSafeInteger(n) || n <= 0)) return;
  if (!addCount(stats, key, n)) return; // #1761: never turn a stored object into "[object Object]1"
  if (key === 'danceSeconds') creditDance(stats, n);
  if (key === 'gymReps') creditGym(stats, n);
  if (key === 'duckFeeds') creditDuckFeeds(stats, n); // counter keeps advancing after the daily score cap
  let fresh = true;
  if (SCORE.first[key] !== undefined) {
    const seen = (stats.seen[key] ??= {});
    fresh = !seen[id];
    seen[id] = 1;
  }
  dirty = true;
  renderScore();
  if (BADGES[key] && fresh) badge(BADGES[key], key !== 'love');
  if (key === 'steps' && stats.steps % STEP_BADGE === 0) badge(`👣 ${stats.steps} steg`, false);
}

// #2230: movement has no per-frame score/badge; ordinary saving and medal checks observe it.
export function recordMovement(kind, metres, dt, under = false) {
  if (creditMovement(stats, kind, metres, dt, under)) dirty = true;
}

/** #2229: a best value (the highest scooter jump in cm, the top speed in km/h): kept when `v` beats it; true when it did. */
export function recordBest(key, v) {
  v = Math.floor(Number(v));
  if (!Number.isFinite(v) || v <= 0 || !Number.isFinite(stats[key] ?? 0) || v <= (stats[key] ?? 0)) return false;
  stats[key] = v; dirty = true; renderScore();
  return true;
}

/** #1754: a fish caught in Höje å: counted (the medal's `fishCaught`) and per species (FISHING.points, rarer = more). */
export function recordFishCaught(species) {
  if (!Object.hasOwn(FISHING.points, species)) return 0;
  stats.fishCaught = (stats.fishCaught ?? 0) + 1;
  const by = stats.fishBySpecies && typeof stats.fishBySpecies === 'object' && !Array.isArray(stats.fishBySpecies) ? stats.fishBySpecies : (stats.fishBySpecies = {});
  by[species] = (by[species] ?? 0) + 1;
  dirty = true;
  renderScore();
  return FISHING.points[species];
}

/** #1885: the visitor found the outdoor cat `name` (src/outdoorcathunt.js). A new cat in the round is saved at once and returned
 * ({ count, total, done, rounds? }) for the badge; an already found one (or an unknown name) returns null and costs nothing. */
export function foundOutdoorCat(name) {
  const r = findOutdoorCat(stats, name);
  if (r) { dirty = true; save(); }
  return r;
}

/** Persist the statistics record now (state kept in it, like #1754's quest progress, that must not wait for the 2 s save). */
export function keepStatsNow() { dirty = true; save(); }

/** #1398: initiator-only love; one reward per accepted, completed event, including saved receipt deduplication. */
export function awardLove(id) {
  if (typeof id !== 'string' || id.length > 80 || !id.includes(':')) return false;
  const receipts = stats.loveReceipts ??= [];
  if (receipts.includes(id)) return false;
  receipts.push(id);
  if (receipts.length > KISS.receipts) receipts.shift();
  bump('love');
  return true;
}

/** The server-confirmed extra distance points, in the existing saved statistics record. */
export function awardPvpRange(points) {
  const bonus = points - SCORE.each.pvpHits;
  if (!Number.isSafeInteger(bonus) || bonus <= 0) return false;
  stats.pvpRangePoints = (stats.pvpRangePoints ?? 0) + bonus;
  dirty = true;
  renderScore();
  return true;
}

/** Next task reward, including the usual smaller repeat bonus (#709). */
export function taskReward(id) {
  const reward = SCORE.tasks[id];
  return reward ? ((stats.taskCounts[id] || stats.seen.tasks?.[id]) ? reward.again : reward.first) : 0;
}

/** Daily task state shares the score record: persist immediately, without touching the home. */
export function keepTaskDay(record) {
  stats.taskDay = record;
  dirty = true; save();
}
/** The cat binder's per-breed pat / hug counters (#1249, catcards.js) share the score record. */
export function keepCatCounts() { dirty = true; save(); }
/** Miele's daily guarantee record (#1134, cat.js MieleDaily) shares the score record; persisted right away. */
export function keepMieleDay(record) {
  stats.mieleDay = record;
  dirty = true; save();
}
export function taskPaid(id, day) { return Array.isArray(stats.taskRewardDays[day]) && stats.taskRewardDays[day].includes(id); }

/** The actual amount awarded that day, not today's configurable amount. */
export function taskBonusFor(day) {
  const points = stats.taskBonusDays[day];
  return Object.hasOwn(stats.taskBonusDays, day) && Number.isFinite(points) && points >= 0 ? points : null;
}

// Mutate the score/day together; the caller chooses the single atomic save boundary.
function addTaskDayBonus(day, record) {
  const selected = record?.selected;
  if (record?.v !== 3 || record.day !== day || !Array.isArray(selected) || selected.length !== 3 ||
      new Set(selected).size !== 3 || !selected.every(task => SCORE.tasks[task] && record.tasks?.[task]?.done && taskPaid(task, day)) ||
      taskBonusFor(day) !== null) return null;
  const points = SCORE.taskDayBonus;
  stats.taskBonusDays[day] = points;
  stats.taskBonusPoints += points;
  record.bonusPoints = points;
  return points;
}

/** Reconcile an actual paid v3 set completed before #994; never replay individual rewards. */
export function reconcileTaskDay(record) {
  const points = addTaskDayBonus(record?.day, record);
  if (points === null) return false;
  stats.taskDay = record; dirty = true; save();
  renderScore(); badge(`Alla uppdrag avklarade · +${points}`, false);
  return true;
}

export function awardTask(id, title, day = null, record = null) {
  if (day && taskPaid(id, day)) return 0;
  const points = taskReward(id);
  stats.taskCounts[id] = (stats.taskCounts[id] ?? 0) + 1;
  stats.tasks++;
  let dailyBonus = null;
  if (day) {
    if (!Array.isArray(stats.taskRewardDays[day])) stats.taskRewardDays[day] = [];
    stats.taskRewardDays[day].push(id);
    if (record) {
      dailyBonus = addTaskDayBonus(day, record);
      stats.taskDay = record;
    }
  }
  dirty = true;
  if (day) save(); // count + receipt + completed daily task commit in one localStorage write

  renderScore();
  badge(`📋 Uppdrag klart: ${title} · +${points}`, false);
  if (dailyBonus !== null) badge(`Alla uppdrag avklarade · +${dailyBonus}`, false);
  return points;
}

// what the deductions are called (#288): the red "−N" next to the score, and the stats panel
const PENALTY_TEXT = { fridgeOpen: 'Kylen stod öppen', freezerOpen: 'Frysen stod öppen', fridgeLonger: 'Kylen står fortfarande öppen',
  freezerLonger: 'Frysen står fortfarande öppen', burnt: 'Bränt!', smokeAlarm: 'Brandlarmet!', spill: 'Spill',
  catShot: 'Stackars katten!', kittenShot: 'Stackars kattungen!', fall: 'Du slog dig', pvpHurt: 'Träffad!', spray: 'Sprayfärg' };
const PENALTY_ROWS = [['Kyl/frys öppen', ['fridgeOpen', 'freezerOpen', 'fridgeLonger', 'freezerLonger']], ['bränt', ['burnt']],
  ['brandlarm', ['smokeAlarm']], ['spill', ['spill']], ['katten', ['catShot', 'kittenShot']], ['fall', ['fall']], ['träffad i strid', ['pvpHurt']], ['sprayfärg', ['spray']]];

/** A deduction (#288, SCORE.penalties): `key` (+ `sub`, the weapon for catShot); the freezer's keys use the fridge's
 * points. Counted in stats.penalties; takes at most what the score has, so it never goes below 0 (and leaves no debt). */
export function penalize(key, sub = null) {
  const P = SCORE.penalties, base = key.replace('freezer', 'fridge');
  const pts = (sub ? P[base]?.[sub] : P[base]) ?? 0;
  const id = sub ? `${key}:${sub}` : key;
  stats.penalties[id] = (stats.penalties[id] ?? 0) + 1;
  const take = Math.min(pts, Math.max(0, rawScore() - (stats.penaltyPoints ?? 0)));
  stats.penaltyPoints = (stats.penaltyPoints ?? 0) + take;
  dirty = true;
  renderScore();
  showMinus(Math.round(take), PENALTY_TEXT[key] ?? '');
  return take;
}

/** A surprise found in the secret drawer (#183): counted, and which kinds have been seen. */
export function secretFound(key, name, rare = false) {
  stats.secrets += 1;
  const isNew = !stats.secretKinds[key];
  stats.secretKinds[key] = (stats.secretKinds[key] ?? 0) + 1;
  if (rare) stats.secretRare[key] = 1;
  dirty = true;
  renderScore();
  badge(`${rare ? '✨' : '🤫'} Hemlighet: ${name}${isNew ? ' (ny!)' : ''}`, false);
}

export function catFound(variantName, rare = false, breed = 'huskatt') {
  stats.cats += 1;
  if (rare) stats.rare += 1;
  stats.byBreed[breed] = (stats.byBreed[breed] ?? 0) + 1;
  stats.byVariant[variantName] = (stats.byVariant[variantName] ?? 0) + 1;
  dirty = true;
  renderScore();
  badge(rare ? '✨ Ovanlig katt hittad' : '🐈 Katt hittad');
}

let roomTotal = 0;
export const setRoomTotal = (n) => { roomTotal = n; };

/** The visitor is in `key` (e.g. "1:Sovrum 2"); counts each room once. */
export function visitRoom(key) {
  if (stats.visited[key]) return;
  stats.visited[key] = true;
  dirty = true;
  renderScore();
  badge(`🏠 Nytt rum: ${key.split(':').slice(1).join(':')}`, false);
}

/** A server-confirmed lethal hit, persisted together with its receipt in the existing statistics record (#871).
 * Receipt metadata is not a score/counter: visible-stat reset retains it to reject old deliveries. */
export function recordPlayerKill(message, self) {
  if (message?.t !== 'hit' || message.dead !== true || !Number.isFinite(message.l) || message.l > 0 || typeof message.to !== 'string' || !message.to || message.to === self ||
    typeof message.kill !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(message.kill)) return false;
  const receipts = stats.killReceipts;
  if (receipts[message.kill]) return false;
  receipts[message.kill] = true;
  stats.pvpKills = (stats.pvpKills ?? 0) + 1;
  dirty = true;
  save(); // one existing localStorage record holds count and dedup metadata atomically
  return true;
}

export function resetStats() {
  const receipts = stats.killReceipts;
  // Counters are also created dynamically (sandwiches, washed, cleanRoom…). Keep the exported
  // object identity, but remove every old key before restoring the current fresh schema (#712).
  for (const key of Object.keys(stats)) delete stats[key];
  Object.assign(stats, fresh(), { killReceipts: receipts });
  dirty = true;
  lastScore = null;
  renderScore();
  save();
}

function save() {
  if (!dirty) return;
  dirty = false;
  try { localStorage.setItem(KEY, JSON.stringify(stats)); } catch { /* private mode etc. */ }
}
setInterval(save, 2000);
addEventListener('pagehide', save);

const fmtTime = (s) => {
  const m = Math.floor(s / 60), h = Math.floor(m / 60);
  return h ? `${h} h ${m % 60} min` : `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
};

/** Rows of [label, value] for the panel. */
export function statRows() {
  const stats = accountStats(); // #3477
  const kinds = Object.entries(stats.byVariant).sort((a, b) => b[1] - a[1])
    .map(([name, n]) => `${name} ${n}`).join(', ');
  return [
    ['🐈 Katter hittade', `${stats.cats}`, kinds],
    ['✨ Ovanliga katter', `${stats.rare}`],
    ['🧬 Kattraser', `${Object.keys(stats.byBreed).length} av ${Object.keys(SCORE.breeds).length}`, Object.entries(stats.byBreed).map(([b, k]) => `${b} ${k}`).join(', ')],
    ['✋ Klappade katter', `${stats.petted}`],
    ...(stats.ponyPets ? [['🐴 Klappade hästar', `${stats.ponyPets}`]] : []), // (#1320)
    ...(stats.duckFeeds ? [['🦆 Matade ankor', `${stats.duckFeeds}`]] : []), // #1827
    ...(stats.squirrelFeeds ? [['🐿️ Matade ekorrar', `${stats.squirrelFeeds}`]] : []), // (#1672)
    ...(stats.hedgehogFeeds ? [['🦔 Matade igelkottar', `${stats.hedgehogFeeds}`]] : []), // (#3572)
    ...(stats.wormsDug ? [['🪱 Uppgrävda maskar', `${stats.wormsDug}`]] : []),
    ...(stats.fishFeeds ? [['🐟 Matade fiskar', `${stats.fishFeeds}`]] : []), // (#1946)
    ['🍑 Kattrumpor sedda', `${stats.catButts}`],
    ...(stats.kittens ? [['🐾 Kattungar hittade', `${stats.kittens}`, stats.kittenPets ? `${stats.kittenPets} klappade` : '']] : []), // (#363)
    ...(stats.miele ? [['💖 Miele hittad', `${stats.miele}`, stats.mieleHugs ? `${stats.mieleHugs} kramar` : '']] : []), // (no spoiler before, #328)
    ['🤫 Hemligheter hittade', `${stats.secrets}`, `${Object.keys(stats.secretKinds).length} av ${SECRET.items.length} olika`],
    ['🚪 Dörrar öppnade', `${stats.doors}`],
    ['🚽 Toalettlock', `${stats.lids}`],
    ['🖼 Gardiner dragna', `${(stats.blinds ?? 0) + (stats.curtains ?? 0)}`],
    ['🌊 Spolningar', `${stats.flushes}`],
    ...(stats.toiletPaper ? [['🧻 Toapapper slängt', `${stats.toiletPaper}`]] : []), // (#426)
    ...(stats.handwash ? [['🧼 Tvättat händerna', `${stats.handwash}`]] : []), // (#437)
    ...(stats.love ? [['💕 Kärlek', `${stats.love} pussar`, `${stats.love * SCORE.each.love} poäng`]] : []),
    ...(stats.greets ? [['👋 Hälsat', `${stats.greets}`]] : []), // old saves only: the neighbours are gone (#670), their greetings still count
    ['🌦 Ute i vädret', `${['walkRain', 'walkSnow', 'walkHail', 'walkStorm'].reduce((n, k) => n + (stats[k] ?? 0), 0)}`,
      [['regn', 'walkRain'], ['snö', 'walkSnow'], ['hagel', 'walkHail'], ['åska', 'walkStorm']].filter(([, k]) => stats[k]).map(([t, k]) => `${t} ${stats[k]}`).join(', ')],
    ['🏠 Tak besökta', `${Object.keys(stats.seen.roofs ?? {}).length}`], // (#360)
    ['🚲 Cyklat', `${Math.round(stats.cycleMetres)} m`],
    ['🏊 Simmat', `${Math.round(stats.swimMetres)} m`, 'Egen rörelse genom vattnet'],
    ['🤿 Tid under ytan', fmtTime(stats.diveSeconds)],
    ['🧑‍🚀 Jetpack uppåt', `${Math.floor(stats.jetpackMetres)} höjdmeter`],
    ['🚀 Jetpackturer', `${stats.flights ?? 0}`], // take-offs (#359)
    ...(stats.scooterMetres || stats.scooterTunes ? [['🛴 Elsparkcykel', `${(stats.scooterMetres / 1000).toFixed(1)} km`, // #2229
      [`${stats.scooterJumps} hopp`, stats.scooterJumpCm ? `högsta ${stats.scooterJumpCm} cm` : '', stats.scooterTopKmh ? `max ${stats.scooterTopKmh} km/h` : '', stats.scooterTunes ? `${stats.scooterTunes} trimmade` : ''].filter(Boolean).join(' · ')]] : []),
    ['💺 Satt ner', `${stats.sat}`],
    ['🛏 Lagt sig', `${stats.lay}`],
    ...(stats.danceSeconds ? [['🕺 Danstid', `${stats.danceSeconds} sekunder`]] : []), // #1829
    ...(stats.gymReps ? [['💪 Repetitioner på utegymmet', `${stats.gymReps}`]] : []), // #1828
    ['💧 Kranar påslagna', `${stats.taps}`],
    ['🍗 Kylskåpet öppnat', `${stats.fridge}`],
    ['🍳 Ugn/mikro öppnad', `${stats.appliances}`],
    ['🐟 Fiskpinnar uppätna', `${stats.fish}`],
    ['🍎 Frukt uppäten', `${stats.fruit ?? 0}`],
    ['⚡ Kaffeturbo', `${stats.turbo}`],
    ['🍳 Fiskpinnar stekta', `${stats.fried}`, stats.burnt ? `${stats.burnt} brända` : ''],
    ['🍟 Omgångar i airfryern', `${stats.airfried ?? 0}`],
    ['🍞 Rostningar i brödrosten', `${stats.toaster ?? 0}`],
    ['🍟 Pommes frites uppätna', `${stats.fries ?? 0}`, stats.friesBurnt ? `${stats.friesBurnt} brända omgångar` : ''],
    ['🥪 Mackor', `${stats.sandwiches ?? 0}`, stats.cucumberSlices ? `${stats.cucumberSlices} gurkskivor` : ''],
    ...(stats.tasks ? [['📋 Vardagsuppdrag klara', `${stats.tasks}`]] : []), // (#392)
    ['🧽 Diskat för hand', `${stats.washed ?? 0}`, stats.dishwasher ? `${stats.dishwasher} omgångar i diskmaskinen` : ''], // (#383, #385)
    ...(stats.rubbishOut ? [['🗑 Soppåsar utburna', `${stats.rubbishOut}`]] : []), // (#387)
    ...(stats.vacuumed ? [['🧹 Dammsugit', `${stats.vacuumed.toFixed(1)} m²`]] : []), // (#390)
    ['🐈 Fiskpinnar katten ätit', `${stats.catFish}`],
    ['🍗 Kycklingbitar uppätna', `${stats.chicken}`],
    ...(stats.fishCaught ? [['🎣 Fiskar fångade', `${stats.fishCaught}`, Object.entries(stats.fishBySpecies ?? {}).map(([sp, n]) => `${sp} ${n}`).join(', ')]] : []), // (#1754)
    ...(stats.catFishFeeds ? [['🐈 Råa fiskar katten ätit', `${stats.catFishFeeds}`]] : []), // (#1766)
    ...(stats.fishEaten ? [['🐟 Fångade fiskar uppätna', `${stats.fishEaten}`]] : []), // (#1754)
    ['💡 Lampor tända', `${stats.lights}`],
    ['📌 Teckningar uppsatta', `${stats.posted}`],
    ['🗑 Teckningar slängda', `${stats.thrown}`],
    ['📸 Kattfoton', `${stats.catPhotos}`],
    ['🔥 Grillen tänd', `${stats.grill}`],
    ['🌀 Köksfläkten på', `${stats.hood}`],
    ['🎵 Musik spelad', `${stats.songs}`],
    ['🚗 Låtar i bilen', `${stats.carMusic ?? 0}`],
    ['📖 Boken läst', `${stats.read}`],
    ['🐧 Kramar till Pingping', `${stats.pingpingHugs ?? 0}`],
    ['🚗 Bilen kallad', `${stats.car}`],
    ['✨ Trollstavsträffar', `${stats.magic}`],
    ['🎯 Måltavlepoäng', `${stats.target}`],
    ['⚽ Fotbollsmål', `${stats.footballGoals ?? 0}`],
    ['🏀 Korgar', `${stats.baskets}${stats.basketPoints ? ` (${stats.basketPoints} p)` : ''}`,
      [stats.freeThrows ? `${stats.freeThrows} straffkast` : '',
       stats.twoPointers ? `${stats.twoPointers} tvåpoängare` : '',
       stats.threes ? `${stats.threes} trepoängare` : '']
      .filter(Boolean).join(' · ') || (stats.threes ? `${stats.threes} trepoängare` : '')],
    ['🏀 Studsar', `${stats.dribbles}`],
    ['💥 Nerf-pilar som träffat', `${stats.splashes}`],
    ['🎯 Träffar på spelare', `${stats.pvpHits ?? 0}`, stats.pvpRangePoints ? `${stats.pvpRangePoints} avståndspoäng` : ''],
    ['⚔️ Lightsaber-hugg', `${stats.cuts}`],
    ['💥 Saker sönderskjutna', `${stats.shattered ?? 0}`, stats.shatterRange ? `${stats.shatterRange} avståndspoäng` : ''],
    ['🍗 Hela kycklingar stekta', `${stats.cooked}`],
    ['☕ Kannor kaffe bryggda', `${stats.brews}`],
    ['🖍 Teckningar ritade', `${stats.drawn}`],
    ['📺 Tv / dator på', `${stats.tv + stats.pc}`],
    ['📱 Klipp sedda på laptopen', `${stats.clips ?? 0}`],
    ['🔊 Frågat de smarta högtalarna', `${stats.nest ?? 0}`],
    ['👣 Steg', `${stats.steps}`, `${Math.round(stats.metres)} m`],
    ['🔼 Trappturer', `${stats.stairs}`],
    ['⚔️ Dödade spelare', `${stats.pvpKills}`],
    ['🤕 Fall', `${stats.falls ?? 0}`],
    ['🏠 Rum besökta', `${Object.keys(stats.visited).length}${roomTotal ? ` av ${roomTotal}` : ''}`],
    ['⏱ Tid i lägenheten', fmtTime(stats.seconds)],
    ['😬 Avdrag', `−${Math.round(stats.penaltyPoints ?? 0)}`, PENALTY_ROWS.map(([t, keys]) => [t, Object.entries(stats.penalties ?? {})
      .filter(([k]) => keys.includes(k.split(':')[0])).reduce((n, [, v]) => n + v, 0)]).filter(([, n]) => n).map(([t, n]) => `${t} ${n}`).join(', ')],
  ];
}

/** Render into `el` (cheap enough to call a few times a second). */
// (#1585: the leaderboard no longer sits under the rows; it is only in the start menu's "Topplista" dialog.)

export function renderStats(el) {
  const html = statRows().map(([label, value, sub]) =>
    `<div class="stat-row"><span>${label}</span><b>${value}</b>${sub ? `<small>${sub}</small>` : ''}</div>`).join('');
  if (el.innerHTML !== html) el.innerHTML = html;
}

/** #1837: persist only on completed reps; elapsed decay is evaluated from the stored wall-clock anchor. */
export function growGymPump(n, now = Date.now()) { stats.gymPump = creditPump(stats.gymPump, n, now); dirty = true; }
export { save as saveStats };

/** #1853 server cumulative credits include former own sockets for exact reconnect recovery. */
export function recordFootball(snapshot,self,welcome=false){const before=JSON.stringify(stats.footballRecord),n=creditFootball(stats,snapshot,self,welcome);if(n)bump('footballGoals',n);if(n||before!==JSON.stringify(stats.footballRecord)){dirty=true;save();}return n;}
