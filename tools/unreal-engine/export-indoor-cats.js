// The web's indoor cat (#2655, part of #2344): the cat that turns up behind a door you open in L1007 (src/cat.js CatSpawner).
// The web draws its spot at the moment the door opens (roomSpot: a comfortable rest place, a piece of furniture or the floor
// beyond the door, seen from the doorway). That needs the web's walls, doors, furniture rays and windows, so this export runs
// the production CatSpawner methods on the real world for every door and both sides it can be opened from, and keeps a set
// of the spots each choice can give. BP_LundenIndoorCat (build_indoor_cats.py) makes the same draws in the game: appear /
// steal / vanish, rest (sun patch for the month and hour, bed in the evening, radiator otherwise), furniture or floor, and
// then a spot of that set. The models are the production puppet (createCatPuppet) per breed and coat, rigged as the
// outdoor cats (catRig) with the clips the indoor cat needs.
import * as THREE from 'three';
import { BREEDS, CAT_NAMES, CatSpawner, shapeOf } from '../../src/cat.js';
import { CAT_FISH, CAT_FURNITURE, CAT_HURT, CAT_IGNORED, CAT_LEAVE, CAT_LIFE, CAT_OUTDOOR, CAT_REST, CAT_SURFACE, CAT_TAIL_UP, CAT_WALK, KITTEN, MIELE } from '../../src/config.js';
import { BEND_POW } from '../../src/catfur.js';
import { midMonth, sunDirection } from '../../src/daycycle.js';
import { inWarmZone, sunOnFloor, windowsOf } from '../../src/catrest.js';
import { rugLift } from '../../src/rugs.js';
import { catRig } from './export-courtyard-cat.js';
import { CAT_CLIPS } from './export-outdoor-cats.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

// #3192: the moods' order in the export (Unreal's Mood index)
const LIFE_MOODS = ['calm', 'sleep', 'alert', 'stalk', 'play', 'cross', 'happy'];

// The indoor cat's clips (the same puppet and samplers as the outdoor cats): sitting it washes (groom) or looks about
// (the tail round the paws / looking, catlife sitChoice), it sleeps curled up where it rests, and walks off when left alone.
// #2938: and eating a fish finger (src/cat.js updateFish 'eat', as outdoorcats.js animate 'eat'; the outdoor cats' Eat since #2928)
// #2956: asleep its eyes are shut (src/cat.js restBehave), as in the outdoor renderer's own sleep; the shared Sleep spec stays open
export const INDOOR_CLIPS = ['Walk', 'Look', 'Wash', 'Sleep', 'Eat'].map((n) => CAT_CLIPS.find((c) => c.name === n))
  .map((c) => (c.name === 'Sleep' ? { ...c, shut: true } : c));
// #2937: a kitten's three games on the spot (src/cat.js updatePlay: 'pounce', 'spin', 'bat'), KITTEN.play s each, after the
// ordinary clips (the game picks the first of them + one of three)
const PLAY_CLIPS = ['pounce', 'spin', 'bat'].map((play) => ({ name: `Play${play[0].toUpperCase()}${play.slice(1)}`,
  walk: false, activity: 'look', st: 'look', play, up: play !== 'bat', seconds: KITTEN.play }));
// #2938: the small motions (src/cat.js restBehave / tailIdle stretchPose, sitLook's tail round the paws, groom's flank, the tail
// straight up walking off and standing, #262), after the games so the earlier clips keep their places (a grown cat's game slots
// repeat Look in the game)
const WALK = CAT_CLIPS.find((c) => c.name === 'Walk');
export const LIFE_CLIPS = [
  { name: 'Stretch', walk: false, activity: 'look', up: true, stretch: true, seconds: CAT_LIFE.stretch.secs },
  { name: 'Wrap', walk: false, activity: 'look', st: 'look', wrap: true },
  { name: 'WashFlank', walk: false, activity: 'wash', clock: true, flank: true, seconds: 6 },
  { ...WALK, name: 'WalkTail', tailUp: true },
  { name: 'StandTail', walk: false, activity: 'look', st: 'look', up: true, tailUp: true },
];
// #2956: petted (src/cat.js updatePetting: eyes shut, the head up into the hand and rubbing; two rubs a loop so the tail's
// slower sway closes too), in the arms (heldBehave: blinking every 4 s), hugged (heldBehave with the eyes shut, src/miele.js
// onUse: cat.hugging), and just put down on the floor (releasedBehave: up on its feet), after the small motions
const HELD_SECONDS = 4 * Math.PI; // (the head's 0.5 rad/s sway closes; its faster nods and the tail jump a little at the loop)
export const CARE_CLIPS = [
  { name: 'Pet', walk: false, activity: 'look', st: 'look', pet: true, shut: true, seconds: 2 * Math.PI / 1.3 },
  { name: 'Held', walk: false, activity: 'look', st: 'look', held: true, shut: 'blink', seconds: HELD_SECONDS },
  { name: 'Hug', walk: false, activity: 'look', st: 'look', held: true, shut: true, seconds: HELD_SECONDS },
  { name: 'Stand', walk: false, activity: 'look', st: 'look', up: true, stand: true },
];
export const GROWN_CLIPS = [...INDOOR_CLIPS, ...LIFE_CLIPS, ...CARE_CLIPS];
export const KITTEN_CLIPS = [...INDOOR_CLIPS, ...PLAY_CLIPS, ...LIFE_CLIPS, ...CARE_CLIPS];
const CHANCES = { appear: 0.3, steal: 0.12, vanish: 0.5 }; // src/cat.js CHANCE_APPEAR / CHANCE_STEAL / CHANCE_VANISH
const PET_SECONDS = 4.5; // #2656: src/cat.js PET_TIME (module-private there)
const SLUG = { ö: 'o', ä: 'a', å: 'a', é: 'e', ' ': '' };
const slug = (s) => s.toLowerCase().replace(/[öäåé ]/g, (c) => SLUG[c]);
export const indoorCatZone = (breed, coat, kitten = false) => `innekatt-${slug(breed)}-${slug(coat)}${kitten ? '-kattunge' : ''}`;
// Sets per door side: 0 floor, 1 furniture, 2 bed (evening), 3 radiator, then the sun patches by month (1-12) and hour (0-23).
export const SET = { floor: 0, furniture: 1, bed: 2, warm: 3, sun: 4 }, SETS = 4 + 12 * 24;
const PER_SET = 6, FLOOR_TRIES = 40, SEED = 2655;
const SLEEP = { none: 0, sun: 1, warm: 2, bed: 3 }, ON = { floor: 0, sit: 1, lie: 2, table: 3 };
// #2938: src/audio.js meow's voices (src/cat.js voice: a kitten squeaks, a rare breed has its own, else the ordinary one)
export const VOICES = ['ordinary', 'rasp', 'trill', 'kitten'];
const voiceOf = (breed, kitten) => VOICES.indexOf(kitten ? 'kitten' : (breed.rare || breed.superRare) && breed.voice ? breed.voice : 'ordinary');
const soundOf = (breed, coat, kitten) => ({ pitch: (coat.pitch ?? 1) * (breed.pitch ?? 1), voice: voiceOf(breed, kitten), size: shapeOf(breed, kitten).size });

function mulberry(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** A CatSpawner that only places (no puppet, sound or loading): the production roomSpot, wardrobeSpot, furnitureSpot and
 *  restSpot on the real world. `restSpot` is replaced to capture roomSpot's own "free and seen from the doorway" test. */
function placer(world, rand) {
  const p = Object.create(CatSpawner.prototype);
  Object.assign(p, { world, rand, object: {}, kittenNext: false, comfortSource: null, chance: { furniture: 0 } });
  return p;
}

/** Every spot the door can give, from the side `from` stands on. */
function doorSpots(world, door, from, rand, months) {
  const p = placer(world, rand), sets = Array.from({ length: SETS }, () => []);
  if (door.kind === 'wardrobe') {
    for (let i = 0; i < PER_SET; i++) sets[SET.floor].push({ ...p.wardrobeSpot(door), on: 'floor', sleep: 'none' });
    return sets;
  }
  // roomSpot with no rest and no furniture: the floor; capture its arguments for the rest places
  let ctx = null;
  p.restSpot = (level, y0, f, n, door0, d, valid) => { ctx = { level, y0, from: f, n, door0, valid }; return null; };
  for (let i = 0; i < FLOOR_TRIES && sets[SET.floor].length < PER_SET; i++) {
    const s = p.roomSpot(door, from);
    if (s) sets[SET.floor].push({ ...s, on: 'floor', sleep: 'none' });
  }
  if (!ctx) return sets;
  for (let i = 0; i < FLOOR_TRIES && sets[SET.furniture].length < PER_SET; i++) {
    const s = p.furnitureSpot(ctx.level, ctx.y0, ctx.from, ctx.n, door);
    if (s && !sets[SET.furniture].some((q) => Math.hypot(q.x - s.x, q.z - s.z) < 0.05)) sets[SET.furniture].push({ ...s, sleep: 'none' });
  }
  for (let i = 0; i < FLOOR_TRIES && sets[SET.bed].length < PER_SET; i++) {
    const s = p.furnitureSpot(ctx.level, ctx.y0, ctx.from, ctx.n, door, true);
    if (s && !sets[SET.bed].some((q) => Math.hypot(q.x - s.x, q.z - s.z) < 0.05)) sets[SET.bed].push({ ...s, sleep: 'bed' });
  }
  // restSpot's floor points (CAT_REST.samples tries, the same distribution), tested for warmth and for the sun of each month
  // and hour (the 15th, half past): a point keeps its yaw (towards the doorway) and rug lift.
  const wins = windowsOf(world.levels[ctx.level].openings), n = ctx.n, d0 = ctx.door0, pool = [];
  for (let i = 0; i < CAT_REST.samples; i++) {
    const dist = 0.4 + rand() * (CAT_REST.reach - 0.4), lat = (rand() - 0.5) * (1 + dist);
    const x = d0[0] + n[0] * dist - n[1] * lat, z = d0[1] + n[1] * dist + n[0] * lat;
    const yaw = Math.atan2(d0[0] - x, d0[1] - z) + (rand() - 0.5) * 1.6;
    if (!ctx.valid(x, z)) continue;
    const lift = rugLift(ctx.level, x, z);
    pool.push({ x, y: ctx.y0 + lift, z, yaw, on: 'floor' });
  }
  const pick = (list) => (list.length <= PER_SET ? list : Array.from({ length: PER_SET }, (_, k) => list[Math.floor((k + 0.5) * list.length / PER_SET)]));
  sets[SET.warm] = pick(pool.filter((q) => inWarmZone(wins, q.x, q.z))).map((q) => ({ ...q, sleep: 'warm' }));
  for (let m = 1; m <= 12; m++) for (let h = 0; h < 24; h++) {
    const sun = months[m - 1][h];
    if (sun.y < CAT_REST.lowSun) continue;
    sets[SET.sun + (m - 1) * 24 + h] = pick(pool.filter((q) => sunOnFloor(sun, wins, q.x, ctx.y0 + 0.02, q.z))).map((q) => ({ ...q, sleep: 'sun' }));
  }
  return sets;
}

/** The export: one model zone per breed and coat and the spot table. `doorIds`: world.doors index → export id
 *  (measurements.doors). #2937: Miele (her painted tabby maps) and a kitten of every other breed and coat come from
 *  `extraModels()`, called after every other zone is written, so the earlier zones keep their bytes; it appends their rows
 *  to `rows.cats` (the grown cats first, then Miele, then the kittens in the grown cats' order: `kittenOf`). */
export function exportIndoorCats(formatVersion, nameMaterial, world, doorIds) {
  const models = [], cats = [];
  for (const breed of BREEDS) {
    if (breed.superRare) continue; // Miele: in extraModels (#2937)
    for (const coat of breed.coats) {
      const zone = indoorCatZone(breed.name, coat.name), prefix = zone.replace(/^innekatt-/, 'ik-');
      const label = `${breed.name} ${coat.name}`, asset = 'Ik'; // (ASCII asset names: the clips are found by them; #2938: short, see extraModels)
      const rig = catRig({ name: label, breed: breed.name, coat: coat.name }, { zone, prefix, label: asset, clips: GROWN_CLIPS, formatVersion, nameMaterial });
      models.push({ zone, root: rig.root, animations: rig.animations, triangles: rig.triangles, what: `indoor cat, ${label}` });
      cats.push({ name: label, zone, breed: breed.name, coat: coat.name, rare: !!breed.rare,
        web: [BREEDS.indexOf(breed), breed.coats.indexOf(coat)], // #2656: src/ghostcat.js heldCatState's [breed, coat] indices
        weight: roundCm(breed.weight / breed.coats.length), clips: rig.animations.map((a) => ({ name: a.name, seconds: a.duration })), fur: rig.fur,
        kitten: false, miele: false, ...soundOf(breed, coat, false), life: rig.life });
    }
  }
  const grown = cats.length, miele = BREEDS.find((b) => b.superRare);
  // #2937: Miele and the kittens (src/cat.js placeBehind: kittenNext, mieleLock, MieleDaily; setCat: shapeOf(breed, true))
  const extraModels = () => {
    const extra = [];
    const add = (breed, coat, kitten, weight) => {
      const zone = indoorCatZone(breed.name, coat.name, kitten), prefix = zone.replace(/^innekatt-/, 'ik-');
      const label = `${breed.name} ${coat.name}${kitten ? ' kattunge' : ''}`;
      // (a kitten's clips are just `Kk_<clip>`, a grown cat's `Ik_<clip>` (#2938: `IkNorskSkogkattSvartvit_Stretch` was cut):
      // Unreal shortens long asset names from the middle, which would cut the clip names model_assets finds them by)
      const asset = kitten ? 'Kk' : 'Ik';
      const rig = catRig({ name: label, breed: breed.name, coat: coat.name }, { zone, prefix, label: asset, clips: kitten ? KITTEN_CLIPS : GROWN_CLIPS,
        formatVersion, nameMaterial, kitten });
      extra.push({ zone, root: rig.root, animations: rig.animations, triangles: rig.triangles, what: `indoor cat, ${label}` });
      cats.push({ name: label, zone, breed: breed.name, coat: coat.name, rare: !!breed.rare || !!breed.superRare,
        web: [BREEDS.indexOf(breed), breed.coats.indexOf(coat)], weight, clips: rig.animations.map((a) => ({ name: a.name, seconds: a.duration })),
        fur: rig.fur, kitten, miele: !!breed.superRare, ...soundOf(breed, coat, kitten), life: rig.life });
    };
    add(miele, miele.coats[0], false, roundCm(miele.weight)); // drawn by her BREEDS weight among the grown cats
    for (const row of cats.slice(0, grown)) {
      const breed = BREEDS.find((b) => b.name === row.breed);
      add(breed, breed.coats.find((c) => c.name === row.coat), true, 0); // never drawn by weight: kittenNext picks it
    }
    return extra;
  };
  // #2656: where a carried cat may be put down (src/main.js: `softOnly`, never on a table or a worktop): the beds and sofas
  // among world.cupSurfaces (the hard tops are measurements.interaction.carry.surfaces), in Unreal cm
  const soft = (world.cupSurfaces ?? []).filter((m) => m.userData.soft).map((m) => {
    const b = new THREE.Box3().setFromObject(m), y = m.userData.surface;
    return { min: webToUnrealRounded([b.min.x, y, b.min.z]), max: webToUnrealRounded([b.max.x, y, b.max.z]), name: m.userData.name ?? null };
  });
  let top = world.doors[0]?.object;
  while (top?.parent) top = top.parent;
  top?.updateMatrixWorld(true);
  const months = Array.from({ length: 12 }, (_, m) => Array.from({ length: 24 }, (_, h) => sunDirection(h + 0.5, midMonth(m + 1))));
  const rand = mulberry(SEED);
  const doors = [], spots = { cm: [], yaw: [], on: [], sleep: [] }, start = [], count = [], index = [];
  world.doors.forEach((door, i) => {
    if (door.name === 'ytterdörren' || !doorIds[i] || !door.opening) return; // (src/cat.js onOpen: never behind the front door)
    const { center, normal } = door.opening();
    const y = door.object.position.y;
    doors.push({ id: doorIds[i], webIndex: i, name: door.name ?? null, kind: door.kind, centreCm: webToUnrealRounded([center[0], y, center[1]]),
      normal: [roundCm(normal[0]), roundCm(normal[1])] });
    // side 0: the player stands on the +normal side (the cat goes to the other); side 1: the -normal side
    for (const side of [1, -1]) {
      const from = { x: center[0] + normal[0] * 0.8 * side, z: center[1] + normal[1] * 0.8 * side };
      doorSpots(world, door, from, rand, months).forEach((set) => {
        start.push(index.length); count.push(set.length);
        for (const s of set) {
          index.push(spots.cm.length);
          spots.cm.push(webToUnrealRounded([s.x, s.y, s.z]));
          spots.yaw.push(roundCm(webRotationYToUnrealYaw(s.yaw) - 90));
          spots.on.push(ON[s.on ?? 'floor'] ?? 0);
          spots.sleep.push(SLEEP[s.sleep]);
        }
      });
    }
  });
  return { models, extraModels, rows: {
    version: 7, source: 'src/cat.js CatSpawner (onOpen, hurt, tailIdle, raiseTail, findFish, updateFish, placeBehind, roomSpot, furnitureSpot, restSpot, wardrobeSpot, countIgnored, leave, pet, pickUp, putDown, releasedBehave, kittenNext, updatePlay, mieleLock); src/cat.js MieleDaily, kittenName, shapeOf; src/main.js checkMiele; src/miele.js MieleHeld; src/ghostcat.js heldCatState; src/catrest.js; src/catlife.js sitChoice; src/config.js CAT_*, KITTEN, MIELE',
    // #2656: petting, carrying and putting down (src/cat.js PET_TIME, src/miele.js MieleHeld with MIELE.held in the camera,
    // releasedBehave's MIELE.linger, CAT_OUTDOOR.stay for a cat put down outdoors), the soft places it may go down on
    carry: { petSeconds: PET_SECONDS, lingerSeconds: MIELE.linger, outdoorStay: CAT_OUTDOOR.stay,
      heldCm: [roundCm(-100 * MIELE.held.z), roundCm(100 * MIELE.held.x), roundCm(100 * MIELE.held.y)], heldTiltDeg: roundCm(MIELE.held.tilt * 180 / Math.PI),
      webBreeds: BREEDS.length, soft },
    // #2937: a kitten (src/cat.js placeBehind kittenNext, roomSpot's furniture chance, kittenName, updatePlay, the quicker
    // leave) and Miele (BREEDS superRare: her name, mieleLock, MieleDaily's extra chance, checkMiele's `see`). Cat rows:
    // the grown cats, then Miele (`mieleIndex`), then a kitten per grown cat (`kittenOf`, -1 for Miele and the kittens).
    kitten: { chance: KITTEN.chance, furniture: KITTEN.furniture, every: [...KITTEN.every], playSeconds: KITTEN.play, run: KITTEN.run,
      lilla: KITTEN.lilla, names: [...KITTEN.names], clipNames: KITTEN_CLIPS.map((c) => c.name), pounce: KITTEN.pounce }, // #3183: pounce after a pat
    miele: { name: miele.name, weight: miele.weight, daily: { grace: MIELE.daily.grace, by: MIELE.daily.by }, seeCm: MIELE.see * 100 },
    mieleIndex: grown, kittenOf: [...Array.from({ length: grown }, (_, i) => grown + 1 + i), ...Array(grown + 1).fill(-1)],
    huskattCount: cats.filter((c) => c.breed === BREEDS[0].name).length, // src/cat.js placeBehind: BREEDS[0] while Miele is out
    clipNames: GROWN_CLIPS.map((c) => c.name), chances: { ...CHANCES, furniture: CAT_FURNITURE.chance, rest: CAT_REST.chance },
    rest: { minSun: CAT_REST.minSun, lowSun: CAT_REST.lowSun, evening: [...CAT_REST.evening], wakeCm: CAT_REST.wake * 100, stayScale: CAT_REST.stayScale,
      stretchSeconds: CAT_LIFE.stretch.secs },
    sit: { blockSeconds: CAT_LIFE.sit.block, groom: CAT_LIFE.sit.weights.groom, wrap: CAT_LIFE.sit.weights.wrap, look: CAT_LIFE.sit.weights.look },
    ignoredSeconds: CAT_IGNORED.after, leave: { distCm: CAT_LEAVE.dist * 100, speedCm: CAT_LEAVE.speed * 100, fadeSeconds: CAT_LEAVE.fade, riseSeconds: CAT_WALK.rise },
    sets: SETS, setNames: { floor: SET.floor, furniture: SET.furniture, bed: SET.bed, warm: SET.warm, sunFirst: SET.sun, sunIndex: '4 + (month - 1) * 24 + hour' },
    names: [...CAT_NAMES], cats, doors, spots, setStart: start, setCount: count, setSpots: index,
    // #2938: fish fingers on the floor (src/cat.js findFish / updateFish, CAT_FISH; `scan` s between looks, `floorCm` how far
    // the fish may lie above or below the cat's floor) and meowing (behave / updateFish / placeBehind / wake / pet timings)
    fish: { reachCm: CAT_FISH.reach * 100, notice: CAT_FISH.notice, speedCm: CAT_FISH.speed * 100, stopCm: CAT_FISH.stop * 100,
      eat: CAT_FISH.eat, look: CAT_FISH.look, scan: 0.4, floorCm: 5, chewEvery: 0.6, chewGain: 0.45 },
    meow: { voices: VOICES, found: [0.4, 0.8], wake: [0.5, 1], every: [8, 14], fishEvery: [6, 6], afterFish: [8, 8], spread: 0.08,
      released: 0.5 },
    // #2938: purring (src/cat.js pet PET_TIME, updateFish's 3 s after the meal; src/miele.js carryPurr renewed while carried),
    // the tail straight up (src/cat.js raiseTail / updateTail / tailIdle, CAT_TAIL_UP; leave's chance), washing the flank
    // (catlife groomKind: CAT_LIFE.sit.flank of the cycles after the first), and the hurt cat (hurt: a hiss, off at
    // CAT_HURT.speed x the leave speed, no cat behind a door for CAT_HURT.away s; the dart is the game's one weapon)
    purr: { petSeconds: PET_SECONDS, fishSeconds: 3, carrySeconds: MIELE.carryPurr },
    tailUp: { every: [...CAT_TAIL_UP.every], seconds: [...CAT_TAIL_UP.seconds], standing: CAT_TAIL_UP.standing, turn: CAT_TAIL_UP.turn,
      leave: CAT_TAIL_UP.leave },
    flank: CAT_LIFE.sit.flank, stretchAfter: CAT_LIFE.stretch.after,
    hurt: { speed: CAT_HURT.speed, away: CAT_HURT.away, radiusCm: 18 },
    // #2956: a hug in the arms (src/miele.js MieleHeld.onUse / tick / update: pulled in `pull` m and squashed by `squash` in the
    // first 0.4 of the hug, which lasts `hugTime` x 2.5 s with the eyes shut; the click's cooldown `hugTime` x 0.7; src/pingping.js
    // Hearts(scene, 14) from the head: 0.045 m, `life` 1.6 s, 0.03 s apart), the stars round a rare breed while it is petted
    // (src/cat.js STARS, buildStars' 0.09 m, updateStars' 1.8 s cycle) and the words when it may not go down (src/main.js)
    hug: { pullCm: MIELE.pull * 100, squash: MIELE.squash, seconds: MIELE.hugTime * 2.5, squeeze: 0.4, cooldown: MIELE.hugTime * 0.7,
      hearts: 14, heartCm: 4.5, heartLife: 1.6, heartStagger: 0.03 },
    stars: { count: 28, sizeCm: 9, cycle: 1.8 },
    // #3192: the life layer over the clips (src/catlife.js TailMotion, earYaw; src/cat.js live, hear): the tail's spring and
    // mood flicks (CAT_LIFE.tail; moods in catlife moodOf's names), the ears towards what it hears (CAT_LIFE.ears; the ear's
    // rest rotation CAT_SURFACE.ear.rotation, side -1 then +1) and the tail bend's weight along it (catfur.js BEND_POW).
    // Each cat row's `life` names its bones.
    life: { tail: { stiff: CAT_LIFE.tail.stiff, damp: CAT_LIFE.tail.damp, follow: CAT_LIFE.tail.follow, max: CAT_LIFE.tail.max,
      maxLift: CAT_LIFE.tail.maxLift, lift: CAT_LIFE.tail.lift, moods: LIFE_MOODS.map((m) => ({ name: m, ...CAT_LIFE.tail.moods[m] })) },
    ears: { ...CAT_LIFE.ears, rotation: [...CAT_SURFACE.ear.rotation] }, bendPow: BEND_POW },
    refusal: { cat: 'Katten', kitten: 'Kattungen', miele: 'Miele', tail: ' får inte vara på bordet' },
  } };
}
