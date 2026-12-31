// The web's own statistics and medal tiers for the Windows game (#2644, part of #2343).
// Writes stats-contract.json from src/medalcatalog.js (every medal, its counter and the counter value of each of its
// MAX_LEVEL levels from thresholdOf, and its bonus points per level from bonusFor), the stat rows of src/stats.js statRows that the Windows game can count today and
// the movement rules of the counted footsteps, stairs and time at home (#2876).
// build_stats.py reads the JSON; `node tools/unreal-engine/stats-contract.mjs --check` fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { MEDALS, MAX_LEVEL, thresholdOf, levelOf, bonusFor } from '../../src/medalcatalog.js';
import { BICYCLE, CAT_TAIL_UP, CORE, CORE_A, CORE_B, CORE_C, FISHING, GARAGE, PLAYER, SCORE, SECRET, SWIM, WEATHER } from '../../src/config.js';
import { COUNTERS } from '../../src/boardcatalog.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/medalcatalog.js', 'src/stats.js', 'src/boardcatalog.js', 'src/footballcredit.js', 'tools/unreal-engine/stats-contract.mjs', 'tools/unreal-engine/room-sound.json']; // (src/main.js and src/player.js: by their rules below)
const sources = Object.fromEntries(files.map(path => [path, hash(read(path))]));

const medals = MEDALS.map(m => {
  const thresholds = Array.from({ length: MAX_LEVEL }, (_, i) => thresholdOf(m, i + 1));
  thresholds.forEach((t, i) => { if (levelOf(m, t) !== i + 1) throw new Error(`${m.id}: level ${i + 1} is not reached at ${t}`); });
  // #3160: bonusFor(level, medal), the points src/medals.js pays through stats.medalPoints for each level reached live
  const bonuses = Array.from({ length: MAX_LEVEL }, (_, i) => bonusFor(i + 1, m));
  return { id: m.id, counter: m.counter, name: m.name, unit: m.unit, secret: !!m.secret, thresholds, bonuses };
});

// The rows of src/stats.js statRows whose counters the Windows game counts (the label without its emoji), in the web's
// order. A counter is raised by the same use as on the web (src/main.js): `doors` when a door opens (useDoor, not a
// visited flat's door), `taps` when a tap is turned on, `lights` when a room switch turns on, `fridge` when the fridge or
// freezer opens. `cabinets` (cupboards, drawers and window sashes opening, the web's Openable kind 'cabinet') is counted
// too but, as on the web, has no row and no medal. #2876: `sat` / `lay` when a rest begins on a seat or a lie spot (not a
// playground swing), `steps` and `metres` from footsteps(), `stairs` when the flat's level changes and `seconds` while
// in the flat; `tasks` (#2645) and `handwash` (#2653) were counted already. #2876's second group, from the features'
// own life.bump: `sandwiches` when a sandwich with more than butter on it is eaten up and `cucumberSlices` per cucumber
// slice cut (src/cooking.js), `washed` per dish washed by hand (src/dishes.js), `dishwasher` per finished programme
// (src/dishwasher.js) and `rubbishOut` per bag left at a container (src/waste.js). #2876's third group: `appliances`
// when the oven's or the microwave's door opens (their ApplianceDoor, kind 'appliance') or the hob is switched on,
// `turbo` when the coffee turbo starts (turbo.onStart), `brews` when the coffee maker finishes a jug (mocca.onBrewed),
// and the row of `duckFeeds`, which the ducks already counted (#2939), and of `squirrelFeeds`, which the squirrels' feed counts (#2947), and of `fishFeeds`, which a river fish eating a cracked mussel from a swimmer's hand counts (#2969, river_fish_feed.py FeedTook). `grill` counts lighting either kettle. #3077: `pvpHits` per hit on another player and the award over its base in
// `pvpRangePoints` (BPC_LundenCombat from the Nerf's confirmed hits). #2876: `car` per press of the car key (build_car.py), `splashes` per dart splash off the target's face (build_nerf.py Impact), `cuts` per lightsaber burn mark (saber_burn.py), `shattered` and
// `shatterRange` per cup broken by a dart or the blade (nerf_break.py BreakCup), `danceSeconds` from the disco floor (dj_dance.py), #3221: `clips` per clip that comes up on Laptopen's Klipp feed (lime_clips.py), #3346: `lids` when a toilet's lid opens, `flushes` per flush (the button, or the paper thrown in) and `toiletPaper` when the thrown paper has swirled away (build_toilet.py), #3347: `read` per opening of the book's reading panel (build_book.py), #3348: `pingpingHugs` per hug of Pingping (build_pingping.py). A row is `optional` when the web shows
// it only above zero, `format` 'time' is fmtTime, and `sub` is a second counter shown after the value (the steps'
// metres; `optional` when the web shows it only above zero). `addCounter` contributes to the same value (blinds + curtains and tv + pc). The TV counter follows a direct switch-on. The PC side of the row is reserved for the web’s local PC toggle.
// #3217: `points` is a counter shown after the value as " (N p)" above zero, `more` the optional parts after it, each
// "N unit" above zero, joined with " · " (the baskets' free throws, two- and three-pointers).
// #2876's last counted group: `unit` is a word after the value and `sub.factor` multiplies the sub counter (the points a
// kiss gives, SCORE.each.love). Love and greetings are counted by the shared hug and wave, the jetpack's metres are whole.
// `parts` are "word N" for each part above zero, joined with ", ", a part summing its own counters (the showers, the
// caught species, the deductions by kind); `sumParts` makes the row's value their sum and `prefix` stands before it.
// `area` is the vacuumed area in m² to one decimal. `distance` is rounded to whole metres only for display. The drawing counters follow
// local saves of changed paper, accepted placements, and the reading panel's throw.
// #2876: a deduction's counters are `penalties.<key>` (score_total.py Penalize), an id per weapon for catShot
const PENALTIES = Object.entries(SCORE.penalties).filter(([k]) => k !== 'fridgeMax').flatMap(([k, v]) =>
  (k.startsWith('fridge') ? [k, k.replace('fridge', 'freezer')] : [k]).flatMap(key => typeof v === 'number' ? [key] : Object.keys(v).map(sub => `${key}:${sub}`)));
const penaltyRows = /const PENALTY_ROWS = (\[\[[\s\S]*?\]\]\]);/.exec(read('src/stats.js'));
if (!penaltyRows) throw new Error('src/stats.js has no PENALTY_ROWS');
const PENALTY_ROWS = Function(`return ${penaltyRows[1]}`)();
// Cats found (src/stats.js catFound, BPC_LundenStats.CatFound): `kinds` lists the saved counters that start with
// `prefix` as "name N" (`sorted`: the largest first, as the web's byVariant); `count` makes the row's value their number.
const BREEDS = Object.keys(SCORE.breeds).length;
// #2876: the places that count as rooms (src/main.js visitRoom keys): the flat's rooms per level from the web's own room raster
// (room-sound.json, src/rooms.js RoomMap.at), the garage's and förråd's (GARAGE.rects, src/garage.js roomAt), and the
// stairwell and the lift (src/core.js roomAt: 'Trapphus', 'Hiss'); `roomTotal` is main.js setRoomTotal's sum of them.
const roomSound = JSON.parse(read('tools/unreal-engine/room-sound.json'));
const flatRooms = roomSound.grids.map(grid => [...new Set([...grid].map(c => c.charCodeAt(0) - 48).filter(c => c > 0))].map(c => roomSound.rooms[c - 1]));
const garageRooms = [...new Set(GARAGE.rects.map(r => r.room))];
const ROOM_TOTAL = flatRooms.reduce((n, names) => n + names.length, 0) + garageRooms.length + 2;
const cm = v => Math.round(v * 1000) / 10;
const box = (x0, x1, z0, z1) => ({ min: [cm(x0), cm(z0)], max: [cm(x1), cm(z1)] }); // Unreal X, Y in cm
const visits = { roomTotal: ROOM_TOTAL, flatRooms, core: ['Trapphus', 'Hiss'],
  // under the courtyard below GARAGE.floor + exposure.feetAboveFloor (player.below), the first rect that holds the feet
  garageTop: cm(GARAGE.floor + GARAGE.exposure.feetAboveFloor), garage: GARAGE.rects.map(r => ({ room: r.room, ...box(r.x0, r.x1, r.z0, r.z1) })),
  // the lift's car: Hus L's shaft (CORE.lift), Hus A/B/C's car 2 cm round (src/corehouse.js this.car)
  lifts: [box(CORE.lift.x0, CORE.lift.x1, CORE.lift.z0, CORE.lift.z1), ...[CORE_A, CORE_B, CORE_C].map(({ car: c }) => box(c.x0 - 0.02, c.x1 + 0.02, c.z0 - 0.02, c.z1 + 0.02))] };
const ROWS = [['🐈', 'Katter hittade', 'cats', { kinds: { prefix: 'byVariant.', sorted: true },
    literal: "['🐈 Katter hittade', `${stats.cats}`, kinds]" }],
  ['✨', 'Ovanliga katter', 'rare'],
  ['🧬', 'Kattraser', 'byBreed', { unit: `av ${BREEDS}`, kinds: { prefix: 'byBreed.', count: true },
    literal: "['🧬 Kattraser', `${Object.keys(stats.byBreed).length} av ${Object.keys(SCORE.breeds).length}`,",
    rest: ["Object.entries(stats.byBreed).map(([b, k]) => `${b} ${k}`).join(', ')]"] }],
  ['✋', 'Klappade katter', 'petted'], ['🐴', 'Klappade hästar', 'ponyPets'], ['🦆', 'Matade ankor', 'duckFeeds'],
  ['🐿️', 'Matade ekorrar', 'squirrelFeeds'], ['🐟', 'Matade fiskar', 'fishFeeds'],
  ['🍑', 'Kattrumpor sedda', 'catButts'],
  ['🐾', 'Kattungar hittade', 'kittens', { sub: { counter: 'kittenPets', unit: 'klappade', optional: true },
    literal: "['🐾 Kattungar hittade', `${stats.kittens}`, stats.kittenPets ? `${stats.kittenPets} klappade` : '']" }],
  ['💖', 'Miele hittad', 'miele', { sub: { counter: 'mieleHugs', unit: 'kramar', optional: true },
    literal: "['💖 Miele hittad', `${stats.miele}`, stats.mieleHugs ? `${stats.mieleHugs} kramar` : '']" }],
  // #2837: src/stats.js secretFound (BPC_LundenStats.SecretFound): every find, and the kinds found (`things.secretKinds`)
  ['🤫', 'Hemligheter hittade', 'secrets', { sub: { counter: 'things.secretKinds', unit: `av ${SECRET.items.length} olika`, optional: false },
    literal: "['🤫 Hemligheter hittade', `${stats.secrets}`, `${Object.keys(stats.secretKinds).length} av ${SECRET.items.length} olika`]" }],
  ['🚪', 'Dörrar öppnade', 'doors'],
  ['🚽', 'Toalettlock', 'lids'], // #3346: build_toilet.py
  ['🖼', 'Gardiner dragna', 'blinds', { addCounter: 'curtains', literal: "['🖼 Gardiner dragna', `${(stats.blinds ?? 0) + (stats.curtains ?? 0)}`]" }],
  ['🌊', 'Spolningar', 'flushes'], ['🧻', 'Toapapper slängt', 'toiletPaper'], // #3346
  ['🧼', 'Tvättat händerna', 'handwash'],
  ['💕', 'Kärlek', 'love', { unit: 'pussar', sub: { counter: 'love', unit: 'poäng', optional: false, factor: SCORE.each.love },
    literal: "['💕 Kärlek', `${stats.love} pussar`, `${stats.love * SCORE.each.love} poäng`]" }],
  ['👋', 'Hälsat', 'greets'],
  ['🌦', 'Ute i vädret', 'walkRain', { sumParts: true, literal: "['🌦 Ute i vädret', `${['walkRain', 'walkSnow', 'walkHail', 'walkStorm'].reduce(",
    rest: ["[['regn', 'walkRain'], ['snö', 'walkSnow'], ['hagel', 'walkHail'], ['åska', 'walkStorm']]"],
    parts: [['regn', ['walkRain']], ['snö', ['walkSnow']], ['hagel', ['walkHail']], ['åska', ['walkStorm']]] }],
  // #2876: the roofs stood on, each once (seen.roofs; Unreal's `things.roofs`, place_visits.py)
  ['🏠', 'Tak besökta', 'things.roofs', { literal: "['🏠 Tak besökta', `${Object.keys(stats.seen.roofs ?? {}).length}`]" }],
  ['🚲', 'Cyklat', 'cycleMetres', { format: 'distance', literal: "['🚲 Cyklat', `${Math.round(stats.cycleMetres)} m`]" }],
  ['🏊', 'Simmat', 'swimMetres', { format: 'distance', literal: "['🏊 Simmat', `${Math.round(stats.swimMetres)} m`" }],
  ['🤿', 'Tid under ytan', 'diveSeconds', { format: 'time', literal: "['🤿 Tid under ytan', fmtTime(stats.diveSeconds)]" }],
  ['🧑‍🚀', 'Jetpack uppåt', 'jetpackMetres', { unit: 'höjdmeter', literal: "['🧑‍🚀 Jetpack uppåt', `${Math.floor(stats.jetpackMetres)} höjdmeter`]" }],
  ['🚀', 'Jetpackturer', 'flights', { literal: "['🚀 Jetpackturer', `${stats.flights ?? 0}`]" }],
  ['🛴', 'Elsparkcykel', 'scooterMetres', { format: 'kilometres',
    sub: { counter: 'scooterTopKmh', unit: 'km/h', optional: true },
    condition: 'stats.scooterMetres || stats.scooterTunes',
    literal: "['🛴 Elsparkcykel', `${(stats.scooterMetres / 1000).toFixed(1)} km`",
    rest: ["[`${stats.scooterJumps} hopp`, stats.scooterJumpCm ? `högsta ${stats.scooterJumpCm} cm` : '', stats.scooterTopKmh ? `max",
      "stats.scooterTunes ? `${stats.scooterTunes} trimmade` : ''].filter(Boolean).join(' · ')"] }], // (#3040; the tunings: build_stats.py)
  ['💺', 'Satt ner', 'sat'],
  ['🛏', 'Lagt sig', 'lay'], ['🕺', 'Danstid', 'danceSeconds', { unit: 'sekunder', literal: "['🕺 Danstid', `${stats.danceSeconds} sekunder`]" }],
  ['💪', 'Repetitioner på utegymmet', 'gymReps'], ['💧', 'Kranar påslagna', 'taps'], ['🍗', 'Kylskåpet öppnat', 'fridge'],
  ['🍳', 'Ugn/mikro öppnad', 'appliances'], ['🐟', 'Fiskpinnar uppätna', 'fish'],
  ['🍎', 'Frukt uppäten', 'fruit', { literal: "['🍎 Frukt uppäten', `${stats.fruit ?? 0}`]" }], // #2876: build_fruit.py
  ['⚡', 'Kaffeturbo', 'turbo'],
  ['🍳', 'Fiskpinnar stekta', 'fried', { sub: { counter: 'burnt', unit: 'brända', optional: true },
    literal: "['🍳 Fiskpinnar stekta', `${stats.fried}`, stats.burnt ? `${stats.burnt} brända` : '']" }],
  ['🍟', 'Omgångar i airfryern', 'airfried', { literal: "['🍟 Omgångar i airfryern', `${stats.airfried ?? 0}`]" }],
  ['🍞', 'Rostningar i brödrosten', 'toaster', { literal: "['🍞 Rostningar i brödrosten', `${stats.toaster ?? 0}`]" }], // #2876: build_toaster.py
  ['🍟', 'Pommes frites uppätna', 'fries', { sub: { counter: 'friesBurnt', unit: 'brända omgångar', optional: true },
    literal: "['🍟 Pommes frites uppätna', `${stats.fries ?? 0}`, stats.friesBurnt ? `${stats.friesBurnt} brända omgångar` : '']" }],
  ['🥪', 'Mackor', 'sandwiches', { sub: { counter: 'cucumberSlices', unit: 'gurkskivor', optional: true },
    literal: "['🥪 Mackor', `${stats.sandwiches ?? 0}`, stats.cucumberSlices ? `${stats.cucumberSlices} gurkskivor` : '']" }],
  ['📋', 'Vardagsuppdrag klara', 'tasks'],
  ['🧽', 'Diskat för hand', 'washed', { sub: { counter: 'dishwasher', unit: 'omgångar i diskmaskinen', optional: true },
    literal: "['🧽 Diskat för hand', `${stats.washed ?? 0}`, stats.dishwasher ? `${stats.dishwasher} omgångar i diskmaskinen` : '']" }],
  ['🗑', 'Soppåsar utburna', 'rubbishOut'],
  ['🧹', 'Dammsugit', 'vacuumed', { format: 'area', literal: "['🧹 Dammsugit', `${stats.vacuumed.toFixed(1)} m²`]" }],
  ['🐈', 'Fiskpinnar katten ätit', 'catFish'],
  ['🍗', 'Kycklingbitar uppätna', 'chicken'], // #2876: build_chicken_pieces.py
  ['🎣', 'Fiskar fångade', 'fishCaught', { literal: "['🎣 Fiskar fångade', `${stats.fishCaught}`, Object.entries(stats.fishBySpecies ?? {})",
    parts: Object.keys(FISHING.points).map(sp => [sp, [`fishBySpecies.${sp}`]]) }],
  ['🐈', 'Råa fiskar katten ätit', 'catFishFeeds'], ['🐟', 'Fångade fiskar uppätna', 'fishEaten'],
  ['💡', 'Lampor tända', 'lights'],
  ['📌', 'Teckningar uppsatta', 'posted'], ['🗑', 'Teckningar slängda', 'thrown'],
  ['📸', 'Kattfoton', 'catPhotos'],
  ['🔥', 'Grillen tänd', 'grill'],
  ['🌀', 'Köksfläkten på', 'hood'], // #2876: oven_hood.py UseHood
  ['🎵', 'Musik spelad', 'songs'], // #3017: the speakers' plays; #3229: the car's
  ['🚗', 'Låtar i bilen', 'carMusic', { literal: "['🚗 Låtar i bilen', `${stats.carMusic ?? 0}`]" }],
  ['📖', 'Boken läst', 'read'], // #3347: build_book.py
  ['🐧', 'Kramar till Pingping', 'pingpingHugs', { literal: "['🐧 Kramar till Pingping', `${stats.pingpingHugs ?? 0}`]" }], // #3348: build_pingping.py
  ['🚗', 'Bilen kallad', 'car'],
  ['✨', 'Trollstavsträffar', 'magic'], ['🎯', 'Måltavlepoäng', 'target'],
  ['⚽', 'Fotbollsmål', 'footballGoals', { literal: "['⚽ Fotbollsmål', `${stats.footballGoals ?? 0}`]" }],
  ['🏀', 'Korgar', 'baskets', { points: { counter: 'basketPoints', unit: 'p' },
    more: [{ counter: 'freeThrows', unit: 'straffkast' }, { counter: 'twoPointers', unit: 'tvåpoängare' }, { counter: 'threes', unit: 'trepoängare' }],
    literal: "['🏀 Korgar', `${stats.baskets}${stats.basketPoints ? ` (${stats.basketPoints} p)` : ''}`,",
    rest: ["[stats.freeThrows ? `${stats.freeThrows} straffkast` : '',", "stats.twoPointers ? `${stats.twoPointers} tvåpoängare` : '',",
      "stats.threes ? `${stats.threes} trepoängare` : '']", ".filter(Boolean).join(' · ')"] }],
  ['🏀', 'Studsar', 'dribbles'],
  ['💥', 'Nerf-pilar som träffat', 'splashes'],
  ['🎯', 'Träffar på spelare', 'pvpHits', { sub: { counter: 'pvpRangePoints', unit: 'avståndspoäng', optional: true },
    literal: "['🎯 Träffar på spelare', `${stats.pvpHits ?? 0}`, stats.pvpRangePoints ? `${stats.pvpRangePoints} avståndspoäng` : '']" }],
  ['⚔️', 'Lightsaber-hugg', 'cuts'],
  ['💥', 'Saker sönderskjutna', 'shattered', { sub: { counter: 'shatterRange', unit: 'avståndspoäng', optional: true },
    literal: "['💥 Saker sönderskjutna', `${stats.shattered ?? 0}`, stats.shatterRange ? `${stats.shatterRange} avståndspoäng` : '']" }],
  // #2876: the web's row; nothing bumps `cooked` any more (main.js onCooked counts `grilledChicken`), only old saves have it
  ['🍗', 'Hela kycklingar stekta', 'cooked'],
  ['☕', 'Kannor kaffe bryggda', 'brews'],
  ['🖍', 'Teckningar ritade', 'drawn'],
  ['📺', 'Tv / dator på', 'tv', { addCounter: 'pc', literal: "['📺 Tv / dator på', `${stats.tv + stats.pc}`]" }],
  ['📱', 'Klipp sedda på laptopen', 'clips', { literal: "['📱 Klipp sedda på laptopen', `${stats.clips ?? 0}`]" }], // #3221: lime_clips.py
  ['🔊', 'Frågat de smarta högtalarna', 'nest', { literal: "['🔊 Frågat de smarta högtalarna', `${stats.nest ?? 0}`]" }], // #2354
  ['👣', 'Steg', 'steps', { sub: { counter: 'metres', unit: 'm', optional: false }, literal: "['👣 Steg', `${stats.steps}`, `${Math.round(stats.metres)} m`]" }],
  ['🔼', 'Trappturer', 'stairs'],
  ['⚔️', 'Dödade spelare', 'pvpKills'],
  ['🤕', 'Fall', 'falls', { literal: "['🤕 Fall', `${stats.falls ?? 0}`]" }],
  // #2876: the rooms visited (stats.visited; Unreal's `things.visited`, place_visits.py) of the web's roomTotal
  ['🏠', 'Rum besökta', 'things.visited', { unit: `av ${ROOM_TOTAL}`, condition: 'stats.visited',
    literal: "['🏠 Rum besökta', `${Object.keys(stats.visited).length}${roomTotal ? ` av ${roomTotal}` : ''}`]" }],
  ['⏱', 'Tid i lägenheten', 'seconds', { format: 'time', literal: "['⏱ Tid i lägenheten', fmtTime(stats.seconds)]" }],
  ['😬', 'Avdrag', 'penaltyPoints', { prefix: '−', literal: "['😬 Avdrag', `−${Math.round(stats.penaltyPoints ?? 0)}`, PENALTY_ROWS.map(",
    parts: PENALTY_ROWS.map(([word, keys]) => [word, PENALTIES.filter(k => keys.includes(k.split(':')[0])).map(k => `penalties.${k}`)]) }]];
const stats = read('src/stats.js');
const rows = ROWS.map(([icon, label, counter, extra = {}]) => {
  const literal = extra.literal ?? `['${icon} ${label}', \`\${stats.${counter}}\`]`;
  const at = stats.indexOf(literal);
  if (at < 0) throw new Error(`src/stats.js has no row ${label} for ${counter}`);
  for (const part of extra.rest ?? []) if (!stats.slice(at, at + 600).includes(part)) throw new Error(`src/stats.js row ${label} no longer has: ${part}`);
  const condition = extra.condition ?? `stats.${counter}`;
  const optional = stats.lastIndexOf('\n', at) === stats.lastIndexOf(`\n    ...(${condition} ? [`, at);
  return { at, row: { label, counter, format: extra.format ?? 'count', optional, ...(extra.unit ? { unit: extra.unit } : {}), ...(extra.addCounter ? { addCounter: extra.addCounter } : {}), ...(extra.sub ? { sub: extra.sub } : {}),
    ...(extra.prefix ? { prefix: extra.prefix } : {}), ...(extra.sumParts ? { sumParts: true } : {}),
    ...(extra.kinds ? { kinds: extra.kinds } : {}),
    ...(extra.parts ? { parts: extra.parts.map(([word, counters]) => ({ word, counters })) } : {}),
    ...(extra.points ? { points: extra.points } : {}), ...(extra.more ? { more: extra.more } : {}) } };
});
rows.forEach((r, i) => { if (i && r.at < rows[i - 1].at) throw new Error(`src/stats.js shows ${r.row.label} before ${rows[i - 1].row.label}`); });
const main = read('src/main.js');
for (const rule of ["if (opening) bump('doors', 1, idOf(door));", "if (thing.isOpen) bump('taps', 1, idOf(thing));",
  "if (thing.isOpen && !thing.unit) bump('lights', 1, idOf(thing));", "if (thing.isOpen) bump('fridge', 1, idOf(thing));",
  "if (thing.isOpen) bump('cabinets', 1, idOf(thing));",
  "if(tvMedia.show(thing))return;", "const on = shared ? !thing.isOpen : thing.toggle();", "if (on) bump('tv', 1, idOf(thing));",
  "if(computerHub.show(thing))return;const on = thing.toggle(); if (on) bump('pc', 1, idOf(thing));",
  "else if (thing.kind === 'grill' || thing.kind === 'kettle') { thing.toggle(); if (thing.on) bump('grill'); }",
  "if (d > 0.5 || player.vy !== 0 || player.flying || player.swim) return;", "bump('metres', d);",
  "if (stride < (player.sprinting ? PLAYER.strideRun : PLAYER.strideWalk)) return;",
  "if (active() && !outside && !visit) bump('seconds', dt);", "if (lvl !== lastLevel && lvl >= 0 && lastLevel >= 0) bump('stairs');",
  "if (!target.swing && target.kind !== 'outdoorGym') bump(spot.kind === 'lie' ? 'lay' : 'sat', 1,",
  "else if (thing.kind === 'appliance') { thing.toggle(); if (thing.isOpen) bump('appliances', 1, idOf(thing)); }",
  "else if (thing.kind === 'hob') { thing.toggle(); if (thing.on) bump('appliances', 1, 'hob'); }",
  "turbo.onStart = () => bump('turbo');", "mocca.onBrewed = () => { bump('brews'); bump('handBrew'); };",
  "sonos.onPlay = (ch) => bump('songs', 1, ch);", "car.radio.onPlay = (ch) => bump('carMusic', 1, ch);",
  "ducks.onFeed = () => bump('duckFeeds');", "for (const l of laptops) l.onClip = (key) => bump('clips', 1, key);",
  "else if (thing.kind === 'flush') { if (thing.toggle()) bump('flushes', 1, idOf(thing)); }", "if (thing.isOpen) bump('lids', 1, idOf(thing));",
  "Object.assign(toiletPaper, { onFlush: (f) => bump('flushes', 1, idOf(f)), onThrown: () => bump('toiletPaper') });", "if (show) bump('read'); // statistics and points (#197)", "if (pingping) pingping.onHug = () => bump('pingpingHugs');", "thing.toggle(); bump('nest', 1, idOf(thing)); } // a smart speaker answers", "onFeed: () => bump('squirrelFeeds') });", "if (f) discoverCreature(`fish:${f.f.spec.name}`, 'feed'); bump('fishFeeds'); } };", "cat.onPet = () => { bump('petted'); if (cat.kitten) bump('kittenPets');",
  "cat.onFound = (label, rare, breed, kitten) => { catFound(label, rare, breed); if (kitten) bump('kittens', 1, 'kattunge'); };",
  "bump('catPhotos');", "bump('catButts', 1, key);", "chicken.onCooked = () => bump('grilledChicken');",
  "if (buttCounted === `${key}#${cat.tailPeriod}` || !cat.buttFacing(camera.position)) return;", "if (paddock) paddock.onPet = () => bump('ponyPets');", "toys.darts.onSplash = () => bump('splashes');", "car.call(); bump('car');", "saber.onBurn = () => bump('cuts');", "bump('shattered', 1, kind);", "if (pts > 0) bump('shatterRange', pts);",
  "const danceTime = new DanceTime(seconds => bump('danceSeconds', seconds));",
  "if (cat.isMiele) bump('mieleHugs'); else cat.onPet?.();", "if (fish) fish.onEaten = () => bump('fish');",
  "onFried: () => bump('fried')", "onBurnt: () => { bump('friesBurnt'); penalize('burnt'); }, onEaten: () => bump('fries')",
  "airFryer.onDone = () => { if (vesselContents('airfryer').length) bump('airfried', 1, 'airfryer'); };",
  "fish.onCatEaten = () => bump('catFish');",
  "toaster.onToast = () => bump('toaster', 1, 'toaster');", "fruit.onEaten = (f) => bump('fruit', 1, f.kind);",
  "chicken.onEaten = () => { bump('chicken');",
  "if (roof && roof.visit !== false && roof.id !== lastRoof && active()) bump('roofs', 1, roof.id);", "if (roof || !player.fall) lastRoof = roof?.id ?? null;",
  "const roof = outside && player.aloft && !player.fall ? world.roofs.standingOn(player.pos.x, player.pos.z, player.pos.y) : null;",
  "const under = player.inCore ? `${core.houseAt(player.pos.x, player.pos.z, player.pos.y)} · ${core.roomAt(player.pos.x, player.pos.z, player.pos.y)}`",
  ": player.below ? `Under gården · ${garage.roomAt(player.pos.x, player.pos.z)}` : player.inPlayroom ? 'Lekstugan · Klubbhuset' : null;",
  "if (room && active()) visitRoom(`${lvl}:${room}`);", "if (under && !player.inPlayroom && active()) visitRoom(`g:${under.split(' · ')[1]}`);",
  "setRoomTotal(world.roomMaps.reduce((n, m) => n + new Set(m.rooms.map((r) => r.name)).size, 0) + garage.roomNames.length + 2);", "else if (thing.kind === 'hood') { thing.toggle(); if (thing.on) bump('hood'); }", "if (first) bump(b.kind === 'curtain' ? 'curtains' : 'blinds', 1, b.id);"])
  if (!main.includes(rule)) throw new Error(`src/main.js no longer counts with: ${rule}`);
if (!main.includes("if (j) { const cm = jumpCm(j.height); bump('scooterJumps'); if (recordBest('scooterJumpCm', cm) && cm >= 50) badge(`🛴 Nytt rekordhopp: ${cm} cm`, false); }"))
  throw new Error('src/main.js no longer counts the scooter jumps as scooter_ride.py does');
const scooterFrame = main.slice(main.indexOf('function scooterFrame(dt)'), main.indexOf('function scooterChase()'));
for (const rule of ['player.riding?.bike.isScooter', 'scooterLast.ok ? Math.hypot(p.x - scooterLast.x, p.z - scooterLast.z) : 0',
  'if (d < 5) scooterMetres += d;', "if (scooterMetres >= 1) { bump('scooterMetres', scooterMetres);", "recordBest('scooterTopKmh', kmh(r.speed));"])
  if (!scooterFrame.includes(rule)) throw new Error(`src/main.js no longer counts scooters with: ${rule}`);
if (!read('src/scootermotion.js').includes('export const kmh = (v) => Math.round(Math.abs(fin(v)) * 3.6);')
    || !stats.includes('`max ${stats.scooterTopKmh} km/h`'))
  throw new Error('The web scooter top speed calculation or row wording changed');
// the web's longest frame: a walk never moves `teleport` m in one (build_stats.py lets a long Unreal tick move at the
// pawn's own speed instead, #2876)
if (!main.includes('const dt = Math.min(raw, 0.05)')) throw new Error('src/main.js no longer limits a frame to 0.05 s');
// #2876: the features that count their own uses (life.bump)
const bumps = {
  'src/weather.js': ["if (!inside && moved > 0 && this.id && this.rain > W.experience.min && !this.done[this.id]) {",
    'if (this.walked[this.id] >= W.experience.metres) {', "this.onExperience?.(this.storm ? 'storm' : this.kind, this.id);"],
  'src/player.js': ['travelled += Math.hypot(p.x - this.pos.x, p.z - this.pos.z);',
    'if (!r.bike?.isScooter) this.onCycleTravel?.(travelled, dt);',
    'p.x += v.cx * h; p.z += v.cz * h; push();',
    'x0 = p.x; z0 = p.z;\n      p.x += v.sx * h; p.z += v.sz * h; push();',
    'travelled += Math.min(Math.hypot(p.x - x0, p.z - z0), Math.hypot(v.sx, v.sz) * h);',
    'const wasUnder = this.diving;', 'this.onSwimTravel?.(travelled, dt, wasUnder && this.diving);'],
  'src/movementstats.js': ['const distance = Math.min(metres, speed * dt);',
    'dt <= 0 || dt > BICYCLE.maxDt', 'SWIM.speed + SWIM.kick.speed',
    "if (distance > 0) changed = addCount(stats, kind === 'cycle' ? 'cycleMetres' : 'swimMetres', distance);",
    "if (kind === 'swim' && under === true) changed = addCount(stats, 'diveSeconds', dt) || changed;"],
  'src/main.js': ['weather.onExperience = (kind) => { const [key, text] = WEATHER_WALKS[kind]; bump(key);',
    'onCatch: (f) => { recordFishCaught(f.species);', "onEaten: (f, state) => { bump('fishEaten');",
    "player.onCycleTravel = (metres, dt) => recordMovement('cycle', metres, dt);",
    "player.onSwimTravel = (metres, dt, under) => recordMovement('swim', metres, dt, under);", "drawing.onDrawn = () => bump('drawn')", "heldDrawing.release(); drawing.save(); bump('posted')",
    "balls.throwAway(tex, paperOnly(tex));\n  bump('thrown');"],
  'src/drawing.js': ["if (this.dirty) { this.dirty = false; this.onSaved?.(); this.onDrawn?.(); }", "this.dirty = !quiet;"],
 'src/cooking.js': ["else if (parts.some((p) => p.type !== 'butter')) life.bump('sandwiches', 1, name);",
  "life.bump(cut.stat ?? 'slices', made.length);"], 'src/config.js': ["cut: { into: 'cucumberSlice', g: 10, end: 10, stat: 'cucumberSlices' }"],
  'src/combat.js': ["recordPlayerKill(m, this.ghosts.me);"],
  'src/cat.js': ["if (!this.visible || this.tailU < 0.8 || !this.parts.butt.visible || catMats()[0].opacity < 0.5) return false;",
    "if (dist > CAT_TAIL_UP.dist || dist < 1e-3) return false;",
    "return (-Math.sin(yaw) * dx - Math.cos(yaw) * dz) / h > Math.cos(THREE.MathUtils.degToRad(CAT_TAIL_UP.cone));",
    "else { this.mieleDaily?.counted(); this.onFound?.(catLabel(breed, coat), !!breed.rare, breed.name, kitten); }",
    "export const catLabel = (breed, coat) => (breed.name === 'huskatt' ? coat.name : `${breed.name} (${coat.name})`);",
    "if (!this.photoTaken && this.petPhase >= 0.7) { this.photoTaken = true; this.photoOnce(); }"],
  'src/outdoorcats.js': ["k.onFound?.(catLabel(c.breed, c.coat), !!c.breed.rare, c.breed.name, false);"],
  'src/stats.js': ["if (stats.visited[key]) return;\n  stats.visited[key] = true;", "stats.cats += 1;", "stats.pvpKills = (stats.pvpKills ?? 0) + 1;", "if (rare) stats.rare += 1;", "stats.byBreed[breed] = (stats.byBreed[breed] ?? 0) + 1;",
    "stats.byVariant[variantName] = (stats.byVariant[variantName] ?? 0) + 1;",
    "const kinds = Object.entries(stats.byVariant).sort((a, b) => b[1] - a[1])"],
  'src/dishes.js': ["life.bump('washed', 1);"], 'src/dishwasher.js': ["this.life.bump('dishwasher', 1);"],
  'src/blinds.js': ["if (b) b.moved = false;", "if (b.t !== before)", "const first = !b.moved;", "this.onMove?.(b, first);"],
  'src/waste.js': ["life.bump('rubbishOut', 1);"],
  'src/garage.js': ["const rectAt = (x, z) => RECTS.find((r) => inRect(r, x, z)) ?? null;", "roomAt(x, z) { return rectAt(x, z)?.room ?? null; }"],
  'src/core.js': ["if (x > L.x0 && x < L.x1 && between(z, L.z0, L.z1)) return 'Hiss';", "return `Trapphus · våning ${LABELS[n]}`;"],
  'src/corehouse.js': ["this.car = [car.x0 - 0.02, car.x1 + 0.02, car.z0 - 0.02, car.z1 + 0.02];", "if (inR(this.car, x, z)) return 'Hiss';"] };
for (const [path, rules] of Object.entries(bumps))
  for (const rule of rules) if (!read(path).includes(rule)) throw new Error(`${path} no longer counts with: ${rule}`);
const player = read('src/player.js');
for (const rule of ["return this.inFootprint(p.x, p.z) ? p.y > UNIT_TOP - 0.3 :", "return this.pos.y > LEVELS[0].floor + PLAYER.levelSwitchHeight ? 1 : 0;"])
  if (!player.includes(rule)) throw new Error(`src/player.js no longer places the visitor with: ${rule}`);
// footsteps(): a frame's flat move over `teleport` m is a jump, not walking; a step every stride (sprinting: strideRun);
// player.level: the upper level from `levelSwitch` m over the lower floor; aloft over the flat from UNIT_TOP - `aloftMargin`
const movement = { teleport: 0.5, strideWalk: PLAYER.strideWalk, strideRun: PLAYER.strideRun,
  levelSwitch: PLAYER.levelSwitchHeight, aloftMargin: 0.3, maxDt: BICYCLE.maxDt, maxSwimSpeed: SWIM.speed + SWIM.kick.speed };
// src/weather.js "out in it": a shower heavier than `min` counts once after `metres` walked outdoors in it
const shower = { min: WEATHER.experience.min, metres: WEATHER.experience.metres };

// toLocaleDateString('sv-SE', { day: 'numeric', month: 'short', year: 'numeric' }), as src/medals.js shows a level's day
const months = Array.from({ length: 12 }, (_, i) => new Date(Date.UTC(2026, i, 15)).toLocaleDateString('sv-SE', { month: 'short', timeZone: 'UTC' }));

// #2877: the counters src/boards.js uploads to /boards (boardCounters: COUNTERS keys with a value above zero); the Worker
// derives each player's medal levels from them and answers with the levels it keeps (src/medals.js mergeServer)
const boardCounters = Object.keys(COUNTERS);
// #3483: the counters that keep a best value: an account takes the highest instead of the sum (src/stats.js BEST)
const boardBest = boardCounters.filter(k => COUNTERS[k].best);

// #2876: src/cat.js buttFacing: the X behind a standing cat with its tail up (m at size 1, from its origin: `back`
// behind, `up` above), seen within `dist` m and `cone` degrees of straight behind; `tailSeconds`: tailU reaches 0.8
const cat = read('src/cat.js');
const BUTT = /const BUTT = \{ sit: \[[^\]]*\], stand: \[0, ([-\d.]+), ([-\d.]+)\] \};/.exec(cat);
const ROOT = [...cat.matchAll(/tailRoot: \[0, ([-\d.]+), ([-\d.]+)\]/g)].at(-1);
if (!BUTT || !ROOT) throw new Error('src/cat.js has no BUTT or standing tailRoot');
const catButt = { dist: CAT_TAIL_UP.dist, cone: CAT_TAIL_UP.cone, tailSeconds: 0.8 * CAT_TAIL_UP.blend,
  up: Math.round((+ROOT[1] + +BUTT[1]) * 1e4) / 1e4, back: -Math.round((+ROOT[2] + +BUTT[2]) * 1e4) / 1e4 };
if (main.includes("bump('cooked'")) throw new Error("src/main.js now counts `cooked`: port it to the oven and grill");

const contract = { formatVersion: 2, sources, maxLevel: MAX_LEVEL, medals, rows: rows.map(r => r.row), movement, shower, catButt, months, boardCounters, boardBest, visits };
const output = new URL('./stats-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Stats contract is out of date: run node tools/unreal-engine/stats-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`stats-contract: ${medals.length} medals, ${rows.length} rows`);
