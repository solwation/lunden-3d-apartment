import { registerCats } from './bestiarymetadata.js';
import * as THREE from 'three';
import { LEVELS, CAT_FLOOR_HEADROOM, CAT_FISH, CAT_LEAVE, CAT_IGNORED, CAT_OUTDOOR, CAT_FURNITURE, CAT_WALK, CAT_TAIL_UP, CAT_HURT, CAT_LIFE, CAT_REST, REST, MIELE, KITTEN } from './config.js';
import { CatFigure } from './catfigure.js';
import { TailMotion, sitChoice, groomKind, flankLick, stretchPose, earYaw, earTwitch, approach, seedOf, hash01 } from './catlife.js';
import { windowsOf, restPlan, sunOnFloor, inWarmZone, pickOne } from './catrest.js';
import { stairHeight, stairUnderside } from './stairs.js';
import { rugLift } from './rugs.js';
import { sfx } from './audio.js';

// A cat (random coat) that sometimes turns up behind a door you open, sitting and
// washing itself. Close the door and open it again and it has either left or moved.

const CHANCE_APPEAR = 0.3;   // opening a door with no cat behind it
const CHANCE_STEAL = 0.12;   // the cat is elsewhere but sneaks in here instead
const CHANCE_VANISH = 0.5;   // reopening the cat's door: gone (else it moved)

// Coat variants: colour per body part. A new cat is picked each time one appears.
export const VARIANTS = [
  { name: 'svartvit', coat: 0x17181a, bib: 0xf4f2ee, paw: 0xf4f2ee, face: 0xf4f2ee, blaze: 0xf4f2ee, ear: 0x17181a, tail: 0x17181a, tip: 0xf4f2ee, eye: 0x9bbf3a, pitch: 1.0 },
  { name: 'rödrandig', coat: 0xc06a2b, bib: 0xf0d6b0, paw: 0xf0d6b0, face: 0xf0d6b0, blaze: 0xc06a2b, ear: 0xb05f24, tail: 0xb86426, tip: 0x8a4519, eye: 0xd9a21b, pitch: 0.9 },
  { name: 'grå', coat: 0x7b8188, bib: 0xe6e6e2, paw: 0xe6e6e2, face: 0xd8d8d4, blaze: 0x7b8188, ear: 0x6d737a, tail: 0x7b8188, tip: 0x5f656b, eye: 0xd8b23a, pitch: 1.1 },
  { name: 'svart', coat: 0x131314, bib: 0x161617, paw: 0x161617, face: 0x161617, blaze: 0x131314, ear: 0x131314, tail: 0x131314, tip: 0x131314, eye: 0xe3c41f, pitch: 0.95 },
  { name: 'vit', coat: 0xf2f0ea, bib: 0xf7f6f2, paw: 0xf7f6f2, face: 0xf7f6f2, blaze: 0xf2f0ea, ear: 0xf2f0ea, tail: 0xf2f0ea, tip: 0xf2f0ea, eye: 0x6aa6e0, pitch: 1.25 },
  { name: 'siames', coat: 0xe6d9c2, bib: 0xefe5d3, paw: 0x4a3428, face: 0x4a3428, blaze: 0x4a3428, ear: 0x3f2c22, tail: 0x4a3428, tip: 0x3a281e, eye: 0x5f9fe3, pitch: 1.35 },
  { name: 'röd och vit', coat: 0xc8742f, bib: 0xf4f0e8, paw: 0xf4f0e8, face: 0xf4f0e8, blaze: 0xf4f0e8, ear: 0xc8742f, tail: 0xc8742f, tip: 0xf4f0e8, eye: 0xc9b23a, pitch: 1.05 },
];

// Breeds: shape + which coats they come in, with a weight (how common). Rare breeds count as
// "ovanliga katter" in the statistics. Shape factors: size (whole cat), fluff (body width),
// ears, muzzle (length), tail (thickness), head.
const solid = (name, coat, eye, extra = {}) => ({
  name, coat, bib: coat, paw: coat, face: coat, blaze: coat, ear: coat, tail: coat, tip: coat, eye, pitch: 1, ...extra,
});
const coat = (name) => VARIANTS.find((v) => v.name === name);
// Miele (#328): the family's cat (docs/miele-foto-ram.jpg), a brown mackerel tabby and white; the tabby parts are painted
// textures (`maps`, see tabbyTextures) over a white colour, the rest plain colours like the other coats
const MC = MIELE.colors;
export const MIELE_COAT = { name: 'Miele', coat: 0xffffff, bib: MC.white, paw: MC.white, face: MC.white, blaze: MC.white, ear: MC.ear,
  tail: 0xffffff, tip: MC.tip, eye: MC.eye, pitch: 1.15, maps: { coat: 'body', tail: 'tail' }, blaze3: [0.009, 0.016, 0.008, 0.02] };
export const BREEDS = [
  { name: 'huskatt', weight: 70, coats: VARIANTS.filter((v) => v.name !== 'siames') },
  { name: 'siames', weight: 8, coats: [coat('siames')], ears: 1.35, fluff: 0.88, pitch: 1.1 },
  { name: 'brittiskt korthår', weight: 7, coats: [solid('blå', 0x7f8b97, 0xd98a2b)], fluff: 1.15, head: 1.12, ears: 0.8, muzzle: 1.1, pitch: 0.9 },
  { name: 'maine coon', weight: 6, size: 1.3, fluff: 1.15, ears: 1.25, tail: 1.9, pitch: 0.8,
    coats: [coat('rödrandig'), coat('grå'), solid('brunrandig', 0x6e5640, 0xc9a43a, { bib: 0xe8dcc8, paw: 0xe8dcc8 })] },
  { name: 'norsk skogkatt', weight: 5, size: 1.2, fluff: 1.2, tail: 1.8, pitch: 0.85,
    coats: [coat('svartvit'), coat('grå'), coat('vit')] },
  { name: 'perser', weight: 3, rare: true, voice: 'trill', fluff: 1.3, head: 1.15, muzzle: 0.55, ears: 0.6, tail: 1.6, pitch: 1.2,
    coats: [coat('vit'), solid('gräddvit', 0xe8d8b8, 0xd08a2a), coat('grå')] },
  { name: 'sphynx', weight: 1, rare: true, voice: 'rasp', fluff: 0.82, ears: 1.7, tail: 0.6, head: 0.95, pitch: 1.25,
    coats: [solid('naken', 0xd8b0a4, 0x7fb3e6, { ear: 0xcf9f95, tip: 0xc99b90 })] },
  // super-rare (#328): drawn by `weight` only while she is not out (CatSpawner `mieleLock`), never through &catb
  { name: 'Miele', weight: MIELE.weight, superRare: true, voice: 'trill', coats: [MIELE_COAT], ears: 1.15, fluff: 0.92, pitch: 1.1 },
];

// Names for the cats you meet (one is picked when a new cat turns up).
export const CAT_NAMES = [
  'Misse', 'Findus', 'Smulan', 'Doris', 'Majken', 'Sixten', 'Selma', 'Morris', 'Nala', 'Luna',
  'Molly', 'Pricken', 'Sotis', 'Kurre', 'Ronja', 'Bamse', 'Muffin', 'Kanel', 'Saffran', 'Pepparkaka',
  'Ludde', 'Tussan', 'Gizmo', 'Mysan', 'Frasse', 'Signe', 'Ebba', 'Totoro', 'Pelle Svanslös', 'Maja',
  'Elvis', 'Kattis', 'Bellman', 'Greta', 'Dunder', 'Plutten', 'Mimmi', 'Nisse', 'Tiger', 'Lakrits',
];

/** Random breed (by weight) and one of its coats. */
export function pickCat(rand = Math.random) {
  const total = BREEDS.reduce((n, b) => n + b.weight, 0);
  let r = rand() * total;
  const breed = BREEDS.find((b) => (r -= b.weight) < 0) ?? BREEDS[0];
  return { breed, coat: breed.coats[Math.floor(rand() * breed.coats.length)] };
}

/** The visitor's local calendar date, 'YYYY-MM-DD' (#1134). */
export const localDay = (d = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** Miele's extra chance for the k-th new cat (1-based) of a day she has not been seen yet (#1134, MIELE.daily). */
export const mieleExtra = (k, { grace, by } = MIELE.daily) => Math.min(1, Math.max(0, (k - grace) / (by - grace)));

/**
 * Miele's daily guarantee (#1134): a record { day, seen, cats } for the local date, read with `load` and stored with `keep`
 * (main.js: the saved statistics). A new date starts over; once she is seen that day only her BREEDS weight applies.
 */
export class MieleDaily {
  constructor({ load = () => null, keep = () => {}, now = () => new Date() } = {}) { Object.assign(this, { load, keep, now }); }
  today() {
    const day = localDay(this.now());
    let r = null;
    try { r = this.load(); } catch { /* a broken record re-arms */ }
    if (!r || r.day !== day || typeof r.seen !== 'boolean' || !Number.isSafeInteger(r.cats) || r.cats < 0) r = { day, seen: false, cats: 0 };
    return { ...r };
  }
  /** The extra chance that the next new cat is her (0 once she has been seen today). */
  extra() { const r = this.today(); return r.seen ? 0 : mieleExtra(r.cats + 1); }
  /** Another cat (not her) turned up. */
  counted() { const r = this.today(); if (r.seen) return; r.cats++; this.keep(r); }
  /** She was seen (main.js checkMiele). */
  seen() { const r = this.today(); if (r.seen) return; r.seen = true; this.keep(r); }
}

/** A kitten's name (#363): one of KITTEN.names, or "Lilla" + a grown cat's name. */
export function kittenName(rand = Math.random) {
  if (rand() < KITTEN.lilla) return `Lilla ${CAT_NAMES[Math.floor(rand() * CAT_NAMES.length)]}`;
  return KITTEN.names[Math.floor(rand() * KITTEN.names.length)];
}

/** The shape factors a cat is built with: its breed's, × KITTEN.shape for a kitten (#363). */
export function shapeOf(breed, kitten = false) {
  const k = kitten ? KITTEN.shape : {}, f = (key, d = 1) => (breed[key] ?? d) * (k[key] ?? 1);
  return { size: f('size'), fluff: f('fluff'), head: f('head'), ears: f('ears'), muzzle: f('muzzle'), tail: f('tail'),
    eyes: k.eyes ?? 1, legs: k.legs ?? 1, tailLen: k.tailLen ?? 1 };
}

/** Name for the statistics: "svartvit" for a huskatt, otherwise "maine coon (grå)". */
export const catLabel = (breed, coat) => (breed.name === 'huskatt' ? coat.name : `${breed.name} (${coat.name})`);

const skin = new THREE.MeshStandardMaterial({ color: 0xe8b996, roughness: 0.7 });

const palmAt = new THREE.Vector3();
const PET_TIME = 4.5; // seconds of purring per pat
const STARS = 28;     // star particles around a rare cat while it is petted

/** Soft five-pointed star with a glow, for the stars around a petted rare cat. */
function starTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const glow = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  glow.addColorStop(0, 'rgba(255,240,180,0.9)');
  glow.addColorStop(0.35, 'rgba(255,220,120,0.25)');
  glow.addColorStop(1, 'rgba(255,220,120,0)');
  g.fillStyle = glow;
  g.fillRect(0, 0, 64, 64);
  g.fillStyle = '#fff6d0';
  g.beginPath();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? 7 : 18, a = -Math.PI / 2 + (i * Math.PI) / 5;
    g.lineTo(32 + r * Math.cos(a), 32 + r * Math.sin(a));
  }
  g.fill();
  return new THREE.CanvasTexture(c);
}

/** Stars drifting up around the cat (one Points object, additive; colour = brightness). */
function buildStars() {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(STARS * 3), 3));
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(STARS * 3), 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({
    size: 0.09, map: starTexture(), vertexColors: true, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, toneMapped: false,
  }));
  pts.frustumCulled = false;
  pts.visible = false;
  pts.raycast = () => {}; // Points pick within 1 m by default: never steal the cat's E target
  // each star: its own start in the cycle, angle around the cat and tint (gold … pale pink/blue)
  pts.userData.seeds = [...Array(STARS)].map((_, i) => ({
    phase: i / STARS, angle: i * 2.39996, tint: [[1, 0.8, 0.3], [1, 0.85, 0.45], [1, 0.7, 0.85], [0.8, 0.85, 1]][i % 4],
  }));
  return pts;
}

// The bum hole as a cartoon X (#262), facing back, shown only while the tail is up.
const dark = new THREE.MeshStandardMaterial({ color: 0x050505, roughness: 0.6 });

/** A cat's group: where its head is and turns, how far its tail swings, the X and the visitor's hand. The body itself is Foundry's (#3552,
 * catfigure.js); it stands on y = 0 and faces +z, in metres. */
function buildCat() {
  const cat = new THREE.Group();
  cat.userData.moving = true; // it walks while the visitor stands still: the detail culler judges it every update (#267)
  const head = new THREE.Object3D(), tailGroup = new THREE.Object3D();
  cat.add(head, tailGroup);
  const butt = new THREE.Group();
  for (const s of [-1, 1]) {
    const stroke = new THREE.Mesh(new THREE.BoxGeometry(1, 0.18, 0.12), dark);
    stroke.rotation.z = s * Math.PI / 4;
    butt.add(stroke);
  }
  butt.scale.setScalar(CAT_TAIL_UP.x);
  butt.visible = false;
  cat.add(butt);

  // the visitor's hand, shown while petting (palm + four fingers + thumb, palm down)
  const hand = new THREE.Group(), palm = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), skin);
  palm.scale.set(0.045, 0.016, 0.05);
  hand.add(palm);
  for (let i = 0; i < 4; i++) {
    const f = new THREE.Mesh(new THREE.CapsuleGeometry(0.0085, 0.05 - Math.abs(i - 1.5) * 0.008, 4, 8), skin);
    f.rotation.x = Math.PI / 2 + 0.25;
    f.position.set((i - 1.5) * 0.019, -0.008, 0.075);
    hand.add(f);
  }
  const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.009, 0.035, 4, 8), skin);
  thumb.rotation.set(Math.PI / 2, 0, 0.9);
  thumb.position.set(0.05, -0.01, 0.02);
  hand.add(thumb);
  hand.visible = false;
  cat.add(hand);

  return { cat, head, tailGroup, hand, butt };
}

const mix = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, t) => {
  const x = THREE.MathUtils.clamp((t - a) / (b - a), 0, 1);
  return x * x * (3 - 2 * x);
};

function segIntersect(ax, az, bx, bz, [cx, cz, dx, dz]) {
  const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
  if (Math.abs(d) < 1e-9) return false;
  const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
  const u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
  return t > 0 && t < 1 && u > 0 && u < 1;
}

function distToSeg(x, z, [ax, az, bx, bz]) {
  const dx = bx - ax, dz = bz - az;
  const t = THREE.MathUtils.clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1e-9), 0, 1);
  return Math.hypot(x - (ax + dx * t), z - (az + dz * t));
}

/** What a cat does with its body besides walking, sitting and turning its head, each 0 … 1 (#3552, catfigure.js). */
const STILL = { groom: 0, lick: 0, eat: 0, swat: 0, pounce: 0, climb: 0, jaw: 0 };
/**
 * A silent cat puppet (#1147, #1767): the real cat without spawning, audio or gameplay. `held` = the held pose (remote avatars);
 * otherwise the caller drives `wantStand`/`stride`/`act`/`pose(dt)` itself (outdoorcats.js). Its body is made when `figure.want` asks.
 */
export function createCatPuppet(breed, coat, kitten = false, { held = false, meshes = 'merged' } = {}) {
  const parts = buildCat();
  parts.cat.remove(parts.hand); // (the visitor's hand belongs to the ordinary cat)
  const cat = Object.assign(Object.create(CatSpawner.prototype), {
    parts, object: parts.cat, head: parts.head, tailGroup: parts.tailGroup, figure: new CatFigure(parts.cat, { keepDetail: !held, meshes }),
    stand: 0, wantStand: 0, gaitAmp: 0, gaitPhase: 0, tailU: 0, t: 0, held: !!held,
  });
  cat.setCat(breed, coat, kitten);
  if (held) { cat.heldBehave(0); cat.pose(0); }
  return cat;
}

/** A cat as it lies in another player's arms (#1147), as still meshes, once its body is made. Never runs spawning/audio/gameplay. */
export async function createHeldCatVisual(breed, coat, kitten = false) {
  const cat = createCatPuppet(breed, coat, kitten, { held: true });
  await cat.figure.want('light');
  cat.pose(0);
  const still = cat.figure.still();
  cat.figure.release();
  return Object.assign(still, { catSize: cat.shape.size });
}

export class CatSpawner {
  constructor(world, rand = Math.random) {
    this.world = world;
    this.rand = rand;
    this.chance = { appear: CHANCE_APPEAR, steal: CHANCE_STEAL, vanish: CHANCE_VANISH, furniture: CAT_FURNITURE.chance };
    this.parts = buildCat();
    const { cat, head, tailGroup, hand } = this.parts;
    Object.assign(this, { object: cat, head, tailGroup, hand });
    this.figure = new CatFigure(cat, { shadow: true, raycast: true }); // #3552: its body, made once it is out
    this.closeDetail = null; // main.js: 'full' on a computer, once the lighter body is there
    this.initLife(seedOf('cat'));       // #2125: tail motion, ears, stretching (seeded per cat in setCat)
    this.comfortSource = null; // #2192: () => { sunDir, overcast, hour } (main.js): where it likes to sleep; null = chosen at random as before
    this.rest = null;          // #2192: asleep { kind: 'sun' | 'warm' | 'bed', wake: null | s since it began to get up }
    this.stand = 0;          // 0 sitting … 1 standing (#224), eased towards `wantStand` in CAT_WALK.rise s
    this.wantStand = 0;
    this.gaitPhase = 0;      // radians, one leg cycle per CAT_WALK.stride m
    this.gaitAmp = 0;        // 0 … 1: the legs swing while it walks, eased in and out
    this.walked = false;     // `stride` was called this frame
    this.tailU = 0;          // 0 … 1: the tail held straight up (#262), eased towards `tailUp`
    this.tailUp = false;     // the tail is (going) up
    this.tailWait = this.nextTailWait(); // s until the tail goes up (or, while it is up, down)
    this.tailPeriod = 0;     // counts tail-ups: seeing the X counts once per period
    this.forceTail = false;  // &cattail: always up (screenshots, tests)
    this.treadmill = false;  // &catwalk: it walks on the spot (screenshots)
    this.fish = null;          // a fish finger on the floor it is after (#163): { f, phase, t, at }
    this.fishSource = null;    // () => the fish fingers lying out (main.js)
    this.onFishEaten = null;   // (fishFinger) => {} when it has eaten one
    this.watchPoint = null;    // () => where the visitor's eyes are (it looks after a fish finger taken away)
    this.fishScan = 0;
    // Ordinary cats default to petting; main.js adds explicit pet/carry choices (#1066).
    const self = this;
    this.interact = { get name() { return self.isMiele ? 'Miele' : self.kitten ? 'kattungen' : 'katten'; }, kind: 'cat', get verb() { return self.isMiele && self.canHold() ? 'ta upp' : 'klappa'; }, pickable: cat };
    this.canHold = () => false; // main.js: the hand is free
    // Miele (#328): `mieleLock` = she is out (or was, and did not walk off): no second Miele; `forceMiele` (&miele) = the
    // next new cat is her; `seen` = found this time (main.js checkMiele); `held` = in the visitor's arms (miele.js);
    // `released` = just put down: she looks at you, then walks off
    Object.assign(this, { mieleLock: false, forceMiele: false, seen: false, held: false, released: null, hugging: false });
    this.mieleDaily = null; // MieleDaily (#1134): the main cat's daily guarantee (main.js); null = only her BREEDS weight
    cat.traverse((o) => { o.userData.door = this.interact; }); this.figure.target = this.interact;
    this.stars = buildStars(); // only for rare cats while they are petted
    cat.add(this.stars);
    this.petT = 0;            // seconds of petting left
    this.ownHand = false;     // true: the visitor holds something, so the cat shows a free hand of its own (#242)
    this.petPhase = 0;
    this.petFrom = null;      // where the visitor stands
    this.onFound = null;      // (variant) => {} when a new cat turns up
    this.onPet = null;        // () => {} when a pat starts
    cat.visible = false;
    this.setCat(BREEDS[0], VARIANTS[0]);
    this.catName = CAT_NAMES[0];
    this.nextMeow = 0;
    this.ignored = 0;          // s since the visitor last engaged with it (#1154, CAT_IGNORED)
    this.door = null;          // door the cat was found behind
    this.closedSince = false;  // that door has been closed since the cat appeared
    this.t = 0;
  }

  // --- #2125: living cats (catlife.js): tail motion, ears, stretching, grooming, the tail round the paws, a low stalk -------------
  /** The life state: `mood` (catlife moodOf), `earAt` (a world {x, z} it listens / looks to, or null), `wantWrap` / `wantCrouch` (0 … 1),
   * `bow` (a stretchPose, set by the behaviour). `pose` eases and applies them. */
  initLife(seed) {
    Object.assign(this, { lifeSeed: seed | 0, lifeT: 0, mood: 'calm', earAt: null, earCur: [0, 0], wantWrap: 0, tailWrap: 0,
      wantCrouch: 0, crouch: 0, bow: null, sitT: 0, stretchT: null, hearT: 0, lastYaw: null, tailMotion: new TailMotion(seed),
      act: { ...STILL }, shut: false, asleep: false, stepped: 0, tailBend: 0, tailLift: 0 });
  }

  /** It hears something at world (x, z): the ears turn there for CAT_LIFE.ears.hold s. */
  hear(x, z) { if (Number.isFinite(x) && Number.isFinite(z)) { this.earAt = { x, z }; this.hearT = CAT_LIFE.ears.hold; } }

  /** One grooming frame at `t` (the 6 s washing cycle): the face (paw licked, wiped over the face, as before) or, some cycles, the flank. */
  groom(t) {
    const c = t % 6;
    if (groomKind(this.lifeSeed, t) === 'flank') {
      const { turn, lick } = flankLick(c, t), side = hash01(this.lifeSeed, Math.floor(t / 6)) < 0.5 ? -1 : 1;
      this.head.rotation.set(0.5 * turn + 0.12 * lick, 1.2 * turn * side, 0.25 * turn * side);
      this.tailGroup.rotation.y = 0.06 * Math.sin(t * 2.3) * (1 - turn);
      return;
    }
    const up = smooth(0.0, 0.5, c) * (1 - smooth(3.2, 3.7, c));
    const wipe = smooth(2.0, 2.4, c) * (1 - smooth(2.9, 3.2, c));
    const lick = Math.sin(t * 13) * 0.5 + 0.5;
    // the paw comes up to the muzzle, the head bends down to it and licks, then the paw wipes over the ear
    Object.assign(this.act, { groom: up, lick: Math.max(wipe, 0.18 * lick * up), jaw: 0.25 * lick * up * (1 - wipe) });
    this.head.rotation.set(0.06 * lick * up * (1 - wipe), 0, 0.15 * wipe);
    // idle: slow look around + tail tip twitch
    const idle = 1 - up;
    this.head.rotation.y += idle * 0.35 * Math.sin(t * 0.7);
    this.tailGroup.rotation.y = 0.08 * Math.sin(t * 2.3) * idle;
  }

  /** Sitting idle, not grooming: the tail round the paws (`wrap`) or not, a slow look about. */
  sitLook(t, wrap) {
    this.head.rotation.set(0.04 * Math.sin(t * 0.23), 0.4 * Math.sin(t * 0.5) + 0.12 * Math.sin(t * 1.3), 0.05 * Math.sin(t * 0.4));
    this.tailGroup.rotation.y = 0;
    this.wantWrap = wrap ? 1 : 0;
  }

  /** The ears, the tail and the eased life amounts. */
  live(dt, k) {
    const CL = CAT_LIFE;
    this.lifeT += dt;
    // the ears: towards what it hears / sees (in the head's frame), a twitch now and then, flat when cross
    if (this.hearT > 0 && (this.hearT -= dt) <= 0 && !this.keepEar) this.earAt = null;
    const e = this.object.matrixWorld.elements, yaw = Math.atan2(e[8], e[10]);
    let rel = null;
    if (this.earAt) { rel = Math.atan2(this.earAt.x - e[12], this.earAt.z - e[14]) - yaw - this.head.rotation.y; if (!Number.isFinite(rel)) rel = null; }
    [-1, 1].forEach((side, i) => {
      const to = this.mood === 'sleep' ? 0 : earYaw(rel, side) + (this.lifeT > 0 ? earTwitch(this.lifeSeed, side, this.lifeT) : 0);
      this.earCur[i] = approach(this.earCur[i], to, CL.ears.speed * dt);
    });
    // the tail: a spring trailing the body's turns + mood flicks (catlife TailMotion)
    const turn = this.lastYaw == null || !(dt > 0) ? 0 : Math.atan2(Math.sin(yaw - this.lastYaw), Math.cos(yaw - this.lastYaw)) / dt;
    this.lastYaw = yaw;
    const m = this.tailMotion.step(dt, { turn, mood: this.mood, t: this.lifeT });
    // lying round it on the floor the tail only stirs (and less still wrapped round the paws); on its feet it swings
    this.tailBend = m.bend * mix(mix(0.35, 0.15, this.tailWrap), 1, k);
    this.tailLift = m.lift * k;
  }

  get visible() { return this.object.visible; }

  /** Meow right away (the lightsaber touched it, #96). */
  meowNow() { if (this.visible && !this.petting) this.nextMeow = 0; }

  /**
   * Shot, cut or hit (#288, `weapon`: rifle, dart, saber, wand; `from` = where it came from): the cat hisses, runs off
   * away from it and fades (nothing graphic), and no cat turns up behind a door for CAT_HURT.away s. Once per flight:
   * hits while it runs do nothing. `onHurt(weapon)` (main.js: a deduction). True if it counted.
   */
  hurt(weapon, from = null) {
    if (!this.visible || this.leaving?.hurt || this.held) return false; // Miele in your arms is never hurt (#328)
    this.released = null;
    const p = this.object.position;
    this.stopPetting();
    this.dropFish();
    sfx.hiss({ x: p.x, y: p.y + 0.3, z: p.z }, this.variant.pitch * (this.breed.pitch ?? 1));
    if (from) this.petFrom = { x: from.x, z: from.z };
    this.tailUp = false;
    this.leave();
    this.leaving.hurt = true;
    this.leaving.speed = CAT_LEAVE.speed * CAT_HURT.speed * (this.kitten ? KITTEN.run : 1); // a kitten is quicker still (#363)
    this.awayFor = CAT_HURT.away;
    this.onHurt?.(weapon);
    return true;
  }

  /** Scared by a vacuum cleaner or loud appliance (#390): runs off meowing; NOT counted as hurt. */
  scare(from = null) {
    if (!this.visible || this.leaving || this.held) return false;
    this.released = null;
    const p = this.object.position;
    this.stopPetting();
    this.dropFish();
    sfx.meow({ x: p.x, y: p.y + 0.3, z: p.z }, this.variant.pitch * (this.breed.pitch ?? 1), this.voice);
    if (from) this.petFrom = { x: from.x, z: from.z };
    this.tailUp = false;
    this.leave();
    if (this.leaving) {
      this.leaving.hurt = false;
      this.leaving.speed = CAT_LEAVE.speed * 1.5;
    }
    return true;
  }

  /** Rare breeds have their own voice (meow + purr in audio.js); null = the ordinary cat. */
  get voice() { return this.kitten ? 'kitten' : this.breed.rare || this.breed.superRare ? this.breed.voice ?? null : null; } // a kitten squeaks (#363)

  /** Is this Miele (#328)? */
  get isMiele() { return !!this.breed.superRare; }

  /** Make it this breed and coat; `kitten` (#363) = a kitten of it (never Miele). */
  setCat(breed, coat, kitten = false) {
    this.photoDone = false; // #1400: new physical encounter; keep/stowed restores its explicit guard afterwards
    if (breed.superRare) { this.mieleLock = true; this.catName = 'Miele'; } // always her own name
    this.breed = breed;
    this.variant = coat;
    this.kitten = !!kitten && !breed.superRare;
    this.shape = shapeOf(breed, this.kitten);
    this.play = null; this.toy = null;
    this.playWait = KITTEN.every[0]; // (no draw here: setCat must not use up the seeded rand)
    this.figure.become(breed, coat, this.kitten);
    this.initLife(seedOf(`${breed.name}/${coat.name}/${this.kitten}`)); // #2125 (the same cat moves the same way)
    this.pose(0);
  }

  /** Call when the player opens `door` from `from` (player position). */
  onOpen(door, from) {
    if (door.name === 'ytterdörren') return;
    if (this.visible && door.segment) { const [ax, az, bx, bz] = door.segment(); this.hear((ax + bx) / 2, (az + bz) / 2); } // #2125: ears to the door
    if (this.awayFor > 0 && !this.visible) return; // a cat that was hurt keeps away for a while (#288)
    if (this.visible && this.door === door) {
      if (!this.closedSince) return;
      if (this.rand() < this.chance.vanish) this.hide();
      else this.placeBehind(door, from);
      return;
    }
    const chance = this.visible ? this.chance.steal : this.chance.appear;
    if (this.rand() < chance) this.placeBehind(door, from);
  }

  onClose(door) {
    if (this.door === door) this.closedSince = true;
  }

  hide() {
    this.object.visible = false;
    this.outdoor = false;
    this.door = null;
    this.released = null;
    if (this.held) { this.held = false; this.hugging = false; this.root?.add(this.object); this.onDropped?.(); } // (miele.js lets go)
    this.stopPetting();
    this.dropFish();
    this.play = null; this.toy = null; // no kitten pounce/batting survives reparenting (#1061)
    this.leaving = null;
    this.setOpacity(1);
    this.tailUp = false; this.tailU = 0; this.tailWait = this.nextTailWait(); // the next cat starts with its tail down
    Object.assign(this, { bow: null, stretchT: null, sitT: 0, wantCrouch: 0, crouch: 0, wantWrap: 0, earAt: null }); // #2125
    this.wakeNow();
  }

  setOpacity(a) { this.figure.setOpacity(a); }

  /** One local photo attempt per physical cat, shared by pet and hug. Full/failing storage never retries. */
  photoOnce() {
    if (this.photoDone) return false;
    this.photoDone = true; // take the guard before callbacks, including asynchronous persistence
    const failed = (e) => console.warn('cat photo failed', e);
    try { Promise.resolve(this.onPhoto?.()).catch(failed); } catch (e) { failed(e); }
    return true;
  }

  get petting() { return this.petT > 0; }

  /** The visitor (standing at `from`) pets the cat: it purrs, shuts its eyes and rubs the hand. */
  pet(from) {
    if (!this.visible) return;
    const p = this.object.position;
    this.dropFish(); // petting beats a fish finger
    if (this.tailUp && !this.forceTail) { this.tailUp = false; this.tailWait = this.nextTailWait(); } // it sits for the pat
    if (this.leaving?.hurt) return; // running from being hurt: no pat (#288)
    this.released = null;
    if (this.leaving) { this.leaving = null; this.setOpacity(1); if (this.rugY == null) this.object.position.y = this.leaveY ?? this.object.position.y; } // petted again on its way: it stays
    if (!this.petting) {
      this.petPhase = 0;
      this.photoTaken = false;
      this.onPet?.();
      sfx.purr({ x: p.x, y: p.y + 0.3, z: p.z }, PET_TIME, this.variant.pitch * (this.breed.pitch ?? 1), this.voice);
    }
    this.petT = PET_TIME;
    this.petFrom = { x: from.x, z: from.z };
    this.nextMeow = Math.max(this.nextMeow, PET_TIME + 2);
  }

  /** While it is petted (and the visitor's hand is free): the world point the stroking palm is at, else null (#242). */
  petHand(out) {
    if (!this.petting || this.petT <= 0.15 || !this.visible) return null;
    this.hand.updateWorldMatrix(true, false);
    return this.hand.getWorldPosition(out);
  }

  stopPetting() {
    this.petT = 0;
    this.stars.visible = false;
    this.hand.visible = false;
    this.shut = false;
  }

  placeBehind(door, from) {
    // a new cat is a kitten now and then (#363; decided first: kittens go up on the furniture more often)
    this.kittenNext = this.visible ? this.kitten : this.forceKitten || this.rand() < (this.chance.kitten ?? KITTEN.chance);
    const spot = door.kind === 'wardrobe' ? this.wardrobeSpot(door) : this.roomSpot(door, from);
    if (!spot) return;
    // a cat turning up from nowhere is a new cat; one that just moved keeps its coat
    if (!this.visible) {
      let { breed, coat } = pickCat(this.rand);
      if (this.forceMiele) breed = BREEDS.find((b) => b.superRare);
      else if (breed.superRare && this.mieleLock) breed = BREEDS[0]; // she is only out once until she has walked off (#328)
      else if (!breed.superRare && !this.mieleLock && this.mieleDaily) { // not seen today: her chance ramps up (#1134)
        const extra = this.mieleDaily.extra();
        if (extra > 0 && this.rand() < extra) breed = BREEDS.find((b) => b.superRare);
      }
      if (breed.coats.indexOf(coat) < 0) coat = breed.coats[Math.floor(this.rand() * breed.coats.length)];
      this.forceMiele = false;
      const kitten = this.kittenNext && !breed.superRare; // Miele is always grown
      this.forceKitten = false;
      this.catName = kitten ? kittenName(this.rand) : CAT_NAMES[Math.floor(this.rand() * CAT_NAMES.length)];
      this.setCat(breed, coat, kitten);
      if (breed.superRare) { this.seen = false; this.photoDone = false; } // counted when first seen (main.js checkMiele)
      else { this.mieleDaily?.counted(); this.onFound?.(catLabel(breed, coat), !!breed.rare, breed.name, kitten); }
    }
    this.stopPetting();
    this.dropFish();
    this.play = null; this.toy = null; // no kitten pounce/batting survives reparenting (#1061)
    this.leaving = null;
    this.setOpacity(1);
    this.nextMeow = 0.4 + this.rand() * 0.8;
    this.object.position.set(spot.x, spot.y, spot.z);
    this.object.rotation.y = spot.yaw;
    this.wakeNow();
    this.rest = spot.sleep ? { kind: spot.sleep, wake: null } : null; // #2192: asleep in the sun / by a radiator / on the bed
    this.on = spot.on ?? null; // 'sit' / 'lie' / 'table' when it is up on the furniture (#200)
    this.rugY = this.on ? null : (spot.lift ?? 0); // how far a rug lifts it now; followed as it walks (#317)
    this.object.visible = true;
    this.door = door;
    this.closedSince = false;
    this.ignored = 0; // just found (or moved): a fresh minute (#1154)
    this.t = this.rand() * 4;
  }

  /** Inside the wardrobe, in the half the opened panel uncovered. */
  wardrobeSpot(door) {
    const w = door.wardrobe;
    const mid = door.closedPos + (this.rand() - 0.5) * (door.len - 0.35);
    const depth = w.back + w.outward * 0.3;
    const yaw = w.along ? (w.outward > 0 ? 0 : Math.PI) : (w.outward > 0 ? Math.PI / 2 : -Math.PI / 2);
    return w.along
      ? { x: mid, z: depth, y: w.y0 + 0.08, yaw }
      : { x: depth, z: mid, y: w.y0 + 0.08, yaw };
  }

  /** Random free floor spot on the far side of the door, visible from the doorway. */
  roomSpot(door, from) {
    const { center, normal } = door.opening();
    const y0 = door.object.position.y < LEVELS[0].floor + 1.6 ? LEVELS[0].floor : LEVELS[1].floor;
    const level = y0 > LEVELS[0].floor + 1.6 ? 1 : 0;
    // walls + the other doors on this level as they are now + this door in its open pose
    const onLevel = (d) => (d.object.position.y < LEVELS[0].floor + 1.6 ? 0 : 1) === level;
    const segs = [
      ...this.world.levels[level].segments,
      ...this.world.doors.filter((d) => d !== door && onLevel(d)).map((d) => d.segment()),
      door.segmentAt(1),
    ];
    const side = Math.sign((from.x - center[0]) * normal[0] + (from.z - center[1]) * normal[1]) || 1;
    const nx = -side * normal[0], nz = -side * normal[1];
    const sx = center[0] + nx * 0.35, sz = center[1] + nz * 0.35;
    const valid = (x, z) => !(stairHeight(x, z) !== null && (level !== 0 || stairUnderside(x, z) < y0 + CAT_FLOOR_HEADROOM)) && !segs.some((s) => distToSeg(x, z, s) < 0.24) && !segs.some((s) => segIntersect(sx, sz, x, z, s));
    const rest = this.restSpot(level, y0, [sx, sz], [nx, nz], [center[0], center[1]], door, valid); // #2192: a sun patch / a warm place / the bed, asleep
    if (rest) return rest;
    // sometimes up on a bed, a sofa, a chair or a table in that room instead (#200)
    const up = this.chance.furniture ? (this.kittenNext ? Math.max(this.chance.furniture, KITTEN.furniture) : this.chance.furniture) : 0;
    if (this.rand() < up) {
      const up = this.furnitureSpot(level, y0, [sx, sz], [nx, nz], door);
      if (up) return up;
    }
    for (let i = 0; i < 120; i++) {
      // 0.4–3 m in, more often close to the door (rooms with a big bed by the door have little floor, #91)
      const r = this.rand(), dist = 0.4 + r * r * 2.6, lat = (this.rand() - 0.5) * 3;
      const x = center[0] + nx * dist - nz * lat, z = center[1] + nz * dist + nx * lat;
      // The closet has a ground floor below flight B/winders. Reject low/solid stair
      // space, and upper-storey stair holes, rather than the whole stair footprint.
      if (stairHeight(x, z) !== null && (level !== 0 || stairUnderside(x, z) < y0 + CAT_FLOOR_HEADROOM)) continue;
      if (segs.some((s) => distToSeg(x, z, s) < 0.24)) continue;
      if (segs.some((s) => segIntersect(sx, sz, x, z, s))) continue;
      const yaw = Math.atan2(center[0] - x, center[1] - z) + (this.rand() - 0.5) * 1.6;
      const lift = rugLift(level, x, z);
      return { x, y: y0 + lift, z, yaw, lift }; // on top of a rug, not in it (#310)
    }
    return null;
  }

  /**
   * A seat, bed or table top in the room beyond the door (#200), seen straight from the doorway (sx, sz) (no wall or other
   * door in between), in front of it (direction n) and within CAT_FURNITURE.reach. The height comes from a ray down onto
   * the furniture there, so the cat sits on the cushion / mattress, and never in something standing on a table.
   */
  furnitureSpot(level, y0, [sx, sz], [nx, nz], door, soft = false) {
    const W = this.world;
    if (W.furnitureOn === false) return null;
    const walls = [...(W.levels[level].wallSegments ?? []), ...W.doors.filter((d) => d !== door).map((d) => d.segment())];
    const cands = [];
    for (const t of W.furnitureTargets ?? []) {
      if (t.kind !== 'rest' || (t.level ?? 0) !== level) continue;
      for (const sp of t.spots) {
        if (sp.pc) continue; // the gaming chair / the film spot: they start things
        if (soft && sp.kind !== 'lie') continue; // #2192: the bed, not the sofa's sitting places or a chair
        cands.push({ x: sp.pos.x, z: sp.pos.z, y: sp.pos.y - (sp.kind === 'lie' ? REST.lieEye : REST.sitEye), kind: sp.kind });
      }
    }
    const box = new THREE.Box3();
    for (const m of soft ? [] : W.cupSurfaces ?? []) {
      if (m.userData.soft || m.userData.gate) continue; // a bed / sofa seat (#269): those are rest spots already; not a flap / lid that moves (#447)
      box.setFromObject(m);
      const sy = m.userData.surface;
      if (Math.abs(sy - (y0 + 0.75)) > 0.6 || box.max.x - box.min.x < 0.4 || box.max.z - box.min.z < 0.4) continue;
      for (let k = 0; k < 3; k++) cands.push({ x: box.min.x + 0.15 + this.rand() * (box.max.x - box.min.x - 0.3), z: box.min.z + 0.15 + this.rand() * (box.max.z - box.min.z - 0.3), y: sy, kind: 'table' });
    }
    // shuffle, then the first that works
    for (let i = cands.length - 1; i > 0; i--) { const j = Math.floor(this.rand() * (i + 1)); [cands[i], cands[j]] = [cands[j], cands[i]]; }
    const ray = new THREE.Raycaster(), down = new THREE.Vector3(0, -1, 0), o = new THREE.Vector3();
    ray.camera = new THREE.PerspectiveCamera(); // sprites in the furniture need one to be raycast
    const furniture = W.looseItems ?? [];
    for (const c of cands) {
      const ahead = (c.x - sx) * nx + (c.z - sz) * nz, dist = Math.hypot(c.x - sx, c.z - sz);
      if (ahead < 0.2 || dist > CAT_FURNITURE.reach || Math.abs(c.y - y0) > 1.3) continue;
      if (walls.some((sg) => segIntersect(sx, sz, c.x, c.z, sg))) continue;
      if (this.seatTaken?.(c.x, c.z)) continue; // Olof sits there (#586)
      // what is really there: the first visible surface under the spot must be about where we expect it
      ray.set(o.set(c.x, c.y + 0.6, c.z), down); ray.far = 1.0;
      const hit = ray.intersectObjects(furniture, true).find((h) => h.object.isMesh && this.shownMesh(h.object));
      if (!hit || hit.object.userData.noCat || hit.point.y < c.y - 0.12 || hit.point.y > c.y + 0.3) continue; // (not in the fruit bowl, #326) cushions, pillows and duvets stand a little proud
      const yaw = Math.atan2(sx - c.x, sz - c.z) + (this.rand() - 0.5) * 0.8; // facing the doorway, more or less
      return { x: c.x, y: hit.point.y, z: c.z, yaw, on: c.kind };
    }
    return null;
  }

  /**
   * #2192: where the moment says it would sleep (catrest.js restPlan): on the floor in the sun patch a window throws, by a radiator
   * under a window, or on the bed in the evening; null = no comfortable place here (or this time, or the die said otherwise), so the
   * old random choice runs unchanged. The floor points tried are the ordinary free, doorway-visible ones (`valid`).
   */
  restSpot(level, y0, from, n, door0, door, valid) {
    const src = this.comfortSource?.();
    if (!src || !(this.rand() < CAT_REST.chance)) return null;
    const plan = restPlan(src), wins = windowsOf(this.world.levels[level].openings);
    if (plan.mode === 'bed') {
      const b = this.furnitureSpot(level, y0, from, n, door, true);
      return b ? { ...b, sleep: 'bed' } : null;
    }
    const lit = [];
    for (let i = 0; i < CAT_REST.samples && lit.length < 6; i++) {
      const dist = 0.4 + this.rand() * (CAT_REST.reach - 0.4), lat = (this.rand() - 0.5) * (1 + dist);
      const x = door0[0] + n[0] * dist - n[1] * lat, z = door0[1] + n[1] * dist + n[0] * lat;
      if (!(plan.mode === 'sun' ? sunOnFloor(src.sunDir, wins, x, y0 + 0.02, z) : inWarmZone(wins, x, z)) || !valid(x, z)) continue;
      lit.push({ x, z });
    }
    const q = pickOne(lit, this.rand());
    if (!q) return null;
    const lift = rugLift(level, q.x, q.z);
    return { x: q.x, y: y0 + lift, z: q.z, yaw: Math.atan2(door0[0] - q.x, door0[1] - q.z) + (this.rand() - 0.5) * 1.6, lift, sleep: plan.mode };
  }

  /** #2192: it is up and about (hurt, petted, picked up, hidden, a visitor too close): the eyes open, no more sleep. */
  wakeNow() {
    if (!this.rest) return;
    this.rest = null;
    this.shut = false;
  }

  /**
   * #2192: asleep curled up (head down, tail round it, eyes shut, a slow breath); a visitor within CAT_REST.wake m makes it get up and
   * stretch (stretchPose), then it sits as any found cat. True while it sleeps or stretches (the rest of `behave` waits).
   */
  restBehave(dt) {
    const R = this.rest, eye = this.watchPoint?.(), o = this.object.position;
    if (R.wake == null && eye && Math.hypot(eye.x - o.x, eye.z - o.z) < CAT_REST.wake) { R.wake = 0; this.hear(eye.x, eye.z); }
    if (R.wake != null) {
      this.wantStand = 1; // up on its feet for the stretch
      if (this.standing) R.wake += dt;
      const secs = CAT_LIFE.stretch.secs;
      if (R.wake < secs) {
        this.shut = false;
        this.head.rotation.set(0, 0, 0); this.wantWrap = 0;
        this.bow = stretchPose(R.wake / secs);
        return true;
      }
      this.wakeNow(); this.sitT = 0; this.ignored = 0; this.nextMeow = 0.5 + this.rand();
      return false;
    }
    this.nextMeow = Math.max(this.nextMeow, 5); // (asleep: no meowing)
    this.shut = this.asleep = true;
    this.head.rotation.set(0, 0, 0);
    this.tailGroup.rotation.y = 0;
    this.wantWrap = 1;
    return true;
  }

  /** #3552: its body: the lighter one at once (a part of each frame), the full one after it where there is power for it. */
  ensureBody() {
    const f = this.figure;
    if (!f.models.light) { f.want('light', { first: true }); f.show('light'); } else if (this.closeDetail) { f.want(this.closeDetail); f.show(this.closeDetail); }
  }

  /** Before the behaviour of a frame: sitting, nothing held up, the eyes open. */
  atEase() {
    Object.assign(this, { wantStand: 0, walked: false, hopY: 0, shut: false, asleep: false });
    Object.assign(this.act, STILL);
  }

  /** Is this mesh actually shown (it and its parents visible, not the cat itself)? Pick boxes are invisible. */
  shownMesh(m) {
    for (let p = m; p; p = p.parent) { if (!p.visible || p === this.object) return false; }
    return true;
  }

  update(dt) {
    if (this.awayFor > 0) this.awayFor -= dt;
    if (!this.visible) return;
    this.ensureBody();
    this.atEase();
    if (this.rest && (this.held || this.released || this.petting || this.leaving)) this.wakeNow();
    this.countIgnored(dt);
    this.senses(dt);
    if (this.held) this.heldBehave(dt); // in the visitor's arms (#328)
    else if (this.released) this.releasedBehave(dt);
    else this.behave(dt);
    this.updateTail(dt);
    this.pose(dt);
  }

  /** #2125: its mood this frame (tail and ears) and what it listens to: the visitor moving near it, a fish finger, a kitten's toy;
   * a door opening (`onOpen`) is heard too. While still at rest it counts how long it has sat (a stretch when it gets up). */
  senses(dt) {
    const E = CAT_LIFE.ears, o = this.object.position;
    this.bow = null; // (set again each frame by a stretch in progress)
    this.mood = this.rest && this.rest.wake == null ? 'sleep' : this.held || this.petting || this.tailUp ? 'happy' : this.leaving?.hurt ? 'cross' : this.fish || this.toy ? 'alert' : this.play ? 'play' : 'calm';
    this.wantCrouch = 0;
    if (this.fish?.at) { this.earAt = this.fish.at; this.hearT = E.hold; }
    else if (this.toy?.at) { this.earAt = this.toy.at; this.hearT = E.hold; }
    const eye = this.watchPoint?.();
    if (eye && dt > 0) {
      const last = this.lastEye, moved = last ? Math.hypot(eye.x - last.x, eye.z - last.z) / dt : 0;
      if (moved > E.moving && Math.hypot(eye.x - o.x, eye.z - o.z) < E.reach) this.hear(eye.x, eye.z);
      this.lastEye = { x: eye.x, z: eye.z };
    }
    this.sitT = this.stand < 0.05 && !this.held ? this.sitT + dt : this.stand > 0.95 && this.stretchT == null ? 0 : this.sitT;
  }

  /**
   * #1154: left alone for CAT_IGNORED.after s it walks off (away from the visitor, like after a pat) and is gone. Held, just
   * put down, petted, after a fish finger or a kitten's toy (or already on its way) = engaged: the count starts over.
   */
  countIgnored(dt) {
    if (this.held || this.released || this.petting || this.leaving || this.fish || this.toy || this.treadmill) { this.ignored = 0; return; }
    this.ignored += dt * (this.rest ? CAT_REST.stayScale : 1); // (a sleeper is left to sleep longer, #2192)
    if (this.ignored < (this.outdoor ? CAT_OUTDOOR.stay : CAT_IGNORED.after)) return;
    this.ignored = 0;
    const eye = this.watchPoint?.();
    if (eye) this.petFrom = { x: eye.x, z: eye.z }; // away from where the visitor is now
    this.play = null;
    this.leave();
  }

  // --- the tail held straight up now and then, the X showing (#262) ----------------------------------------------
  nextTailWait() { const [a, b] = CAT_TAIL_UP.every; return a + this.rand() * (b - a); }

  /** Raise the tail now (for `secs` s, default a random CAT_TAIL_UP.seconds). */
  raiseTail(secs) {
    const [a, b] = CAT_TAIL_UP.seconds;
    if (!this.tailUp) this.tailPeriod++;
    this.tailUp = true;
    this.tailWait = secs ?? a + this.rand() * (b - a);
  }

  updateTail(dt) {
    if (this.forceTail) { if (!this.tailUp) this.raiseTail(); this.tailWait = 1e9; }
    if (!this.petting) this.tailWait -= dt * (!this.tailUp && this.wantStand ? CAT_TAIL_UP.standing : 1);
    if (this.tailWait <= 0) {
      if (this.tailUp) { this.tailUp = false; this.tailWait = this.nextTailWait(); } else this.raiseTail();
    }
    // only on its feet: the tail goes up as it rises (sitting, the tail lies on the floor round it)
    const d = (this.tailUp && this.stand > 0.3 ? 1 : 0) - this.tailU;
    this.tailU += Math.sign(d) * Math.min(Math.abs(d), dt / CAT_TAIL_UP.blend);
  }

  /** Is the X showing to an eye at `eye` (world) from behind (#262)? Walls and the screen are main.js's business. */
  buttFacing(eye) {
    if (!this.visible || this.tailU < 0.8 || !this.parts.butt.visible || this.figure.opacity < 0.5) return false;
    const x = this.buttPoint(new THREE.Vector3()), yaw = this.object.rotation.y;
    const dx = eye.x - x.x, dz = eye.z - x.z, dist = Math.hypot(dx, dz, eye.y - x.y);
    if (dist > CAT_TAIL_UP.dist || dist < 1e-3) return false;
    const h = Math.hypot(dx, dz) || 1e-9;
    return (-Math.sin(yaw) * dx - Math.cos(yaw) * dz) / h > Math.cos(THREE.MathUtils.degToRad(CAT_TAIL_UP.cone));
  }

  /** Where the X is (world). */
  buttPoint(out) {
    this.parts.butt.updateWorldMatrix(true, false);
    return this.parts.butt.getWorldPosition(out);
  }

  /** Walked `m` metres this frame (#224): the legs move on in the gait. */
  stride(m) {
    this.gaitPhase = (this.gaitPhase + (m / this.figure.stride(this.shape.size)) * 2 * Math.PI) % (2 * Math.PI);
    this.stepped += m;
    this.walked = true;
  }

  /** &catwalk (screenshots): up on all four at once, walking on the spot; `t` = the moment in the gait. */
  walkOnTheSpot() {
    this.treadmill = true;
    this.stand = this.gaitAmp = 1;
    this.stride(this.t * CAT_FISH.speed);
  }

  /** Is it up on all four (the rise finished)? */
  get standing() { return this.stand >= 1; }

  /**
   * Move the body (#224, #3552). The behaviours set `wantStand`, `act`, `shut` and the head's turn and call `stride`; this runs after them
   * every frame, eases what comes and goes, and hands it all to the model (catfigure.js). Afterwards `head` is where the head is.
   */
  pose(dt) {
    const W = CAT_WALK, CL = CAT_LIFE, f = this.figure;
    const d = (this.wantStand && f.asleep > 0.05 && dt > 0 ? 0 : this.wantStand) - this.stand; // (it uncurls before it gets up)
    this.stand += Math.sign(d) * Math.min(Math.abs(d), dt / W.rise);
    const da = (this.walked ? 1 : 0) - this.gaitAmp;
    this.gaitAmp += Math.sign(da) * Math.min(Math.abs(da), dt / 0.2);
    const k = smooth(0, 1, this.stand);
    this.crouch = approach(this.crouch ?? 0, this.wantCrouch ?? 0, dt * CL.crouch.speed); // #2125: a stalking cat creeps low
    this.tailWrap = approach(this.tailWrap ?? 0, (this.wantWrap ?? 0) * (1 - k), dt / CL.sit.wrap);
    this.live(dt, k);
    f.update(this, dt);
    this.stepped = 0;
    if (!f.point('head', this.head.position)) this.head.position.set(0, 0.31 * this.shape.size, 0.2 * this.shape.size);
    const butt = this.parts.butt; // the X under the tail root while the tail is up (#262)
    butt.visible = this.tailU > 0.6 && !!f.point('rump', butt.position);
    if (butt.visible) butt.position.z -= 0.002;
  }

  /** What the cat is doing this frame (petting, leaving, a fish finger, washing). */
  behave(dt) {
    this.t += dt;
    if (this.treadmill) { // &catwalk: on its feet, walking on the spot at the fish-finger pace
      this.wantStand = 1;
      if (this.standing) this.stride(CAT_FISH.speed * dt);
      this.head.rotation.set(0.12, 0, 0);
      this.tailGroup.rotation.y = 0.25 * Math.sin(this.t * 4.5);
      return;
    }
    if (this.petting) {
      this.updatePetting(dt);
      return;
    }
    if (this.rest && this.restBehave(dt)) return; // #2192
    if (this.leaving) { this.updateLeaving(dt); return; } // after a pat it walks off and is gone (#206)
    if (!this.on && this.updateFish(dt)) return; // after a fish finger on the floor (#163; not while up on the furniture)
    if (this.kitten && !this.on && this.updateToy(dt)) return; // a kitten: after a cup on the floor, to bat it over (#363)
    // meow when found, then now and then
    this.nextMeow -= dt;
    if (this.nextMeow <= 0) {
      const p = this.object.position;
      sfx.meow({ x: p.x, y: p.y + 0.3, z: p.z }, this.variant.pitch * (this.breed.pitch ?? 1) * (0.92 + this.rand() * 0.16), this.voice);
      this.nextMeow = 8 + this.rand() * 14;
    }
    if (this.tailUp) { this.tailIdle(dt); return; } // up on its feet with the tail up (#262)
    this.tailTurn = null; this.stretchT = null;
    if (this.kitten && this.updatePlay(dt)) return; // a kitten plays on the spot now and then (#363)
    // #2125: sitting idle it grooms (the washing cycle: lift paw, lick it, wipe over the face, pause; or the flank), sits with the tail
    // round its paws, or looks about: blocks of CAT_LIFE.sit.block s (catlife sitChoice), the first always grooming as before
    const choice = sitChoice(this.lifeSeed, this.t);
    if (choice === 'groom') { this.wantWrap = 0; this.groom(this.t); } else this.sitLook(this.t, choice === 'wrap');
  }

  /** Idle with the tail up (#262): it gets up, turns round on the spot (often showing its back) and looks about. */
  tailIdle(dt) {
    const o = this.object;
    this.wantStand = 1;
    // #2125: up after a long sit, it stretches first (front legs out, chest down), then turns round
    if (!this.tailTurn && this.stretchT == null && this.sitT > CAT_LIFE.stretch.after) this.stretchT = 0;
    if (this.stretchT != null) {
      if (this.standing) this.stretchT += dt;
      this.bow = stretchPose(this.stretchT / CAT_LIFE.stretch.secs);
      this.head.rotation.set(0, 0, 0);
      if (this.stretchT < CAT_LIFE.stretch.secs) return;
      this.stretchT = null; this.bow = null; this.sitT = 0;
    }
    if (!this.tailTurn) this.tailTurn = { from: o.rotation.y, by: (this.rand() < 0.5 ? -1 : 1) * Math.PI * (0.5 + this.rand() * 0.5), t: 0 };
    const T = this.tailTurn;
    if (this.standing && T.t < 1) {
      const before = T.t;
      T.t = Math.min(1, T.t + dt / CAT_TAIL_UP.turn);
      const e = (x) => x * x * (3 - 2 * x), yaw = T.from + T.by * e(T.t);
      this.stride(Math.abs(T.by * (e(T.t) - e(before))) * 0.15 * this.shape.size);
      o.rotation.y = yaw;
    }
    this.head.rotation.set(0.05, 0.4 * Math.sin(this.t * 0.7), 0);
    this.tailGroup.rotation.y = 0.12 * Math.sin(this.t * 2.3);
  }

  // --- a kitten at play (#363) ---------------------------------------------------------------------------------
  nextPlayWait() { const [a, b] = KITTEN.every; return a + this.rand() * (b - a); }

  /**
   * Now and then a kitten plays, always on the spot (it never moves, so never through a wall or a piece of furniture), for
   * KITTEN.play s: 'pounce' (up, a wiggle, a hop with the front paws up), 'spin' (chasing its tail: once round, the head
   * after it) or 'bat' (sitting, a front paw swiping at something). True while it plays (the washing waits).
   */
  updatePlay(dt) {
    if (!this.play) {
      this.playWait -= dt;
      if (this.playWait > 0) return false;
      const kinds = ['pounce', 'spin', 'bat'];
      this.play = { kind: this.playKind ?? kinds[Math.floor(this.rand() * kinds.length)], t: 0, from: this.object.rotation.y };
    }
    const P = this.play;
    if (P.kind !== 'bat' && !this.standing) { this.wantStand = 1; return true; } // up on its feet first
    P.t += dt;
    const u = Math.min(1, P.t / KITTEN.play);
    if (P.kind === 'pounce') this.pounceAnim(u);
    else if (P.kind === 'spin') {
      this.wantStand = 1;
      const e = (x) => x * x * (3 - 2 * x), yaw = P.from + 2 * Math.PI * e(u), before = this.object.rotation.y;
      this.object.rotation.y = yaw;
      this.stride(Math.abs(yaw - before) * 0.15 * this.shape.size);
      this.head.rotation.set(0.15, 0.9 * Math.sin(Math.PI * u), 0); // looking round after its tail
      this.tailGroup.rotation.y = -0.6 * Math.sin(Math.PI * u);
    } else { // bat: sitting, the left front paw swipes, the head down watching it
      const w = Math.sin(Math.PI * u);
      this.act.swat = w * (0.62 + 0.38 * Math.sin(P.t * 11));
      this.head.rotation.set(0.35 * w, -0.3 * w, 0);
      this.tailGroup.rotation.y = 0.3 * Math.sin(P.t * 7);
    }
    if (u >= 1) {
      if (P.kind === 'spin') this.object.rotation.y = P.from;
      this.play = null;
      this.playWait = this.nextPlayWait();
      this.t = 3.7; // back to washing at the start of a pause
    }
    return true;
  }

  /** A pounce at `u` (0 … 1): on its feet, a crouch and a bottom wiggle, a hop with both front paws up, landing. */
  pounceAnim(u) {
    this.wantStand = 1;
    const crouch = smooth(0, 0.3, u) * (1 - smooth(0.4, 0.45, u)), hop = u > 0.42 && u < 0.78 ? Math.sin(Math.PI * (u - 0.42) / 0.36) : 0;
    this.hopY = 0.18 * this.shape.size * hop;
    this.act.pounce = hop;
    this.wantCrouch = crouch > 0.3 ? 1 : 0;
    this.tailGroup.rotation.y = 0.5 * crouch * Math.sin(u * 60);
    this.head.rotation.set(0.25 * crouch - 0.2 * hop, 0, 0);
  }

  /**
   * A kitten and a light thing standing on its floor (#363): `toySource()` (main.js) = [{ thing, at }] standing out; one
   * within CAT_FISH.reach in the open catches its eye, it walks there and bats it over: `onTip(thing)` (main.js: a cup
   * falls over, what it held splashes out, no deduction). Then it leaves things alone for KITTEN.look s.
   */
  updateToy(dt) {
    if (!this.toy) {
      this.toyScan = (this.toyScan ?? 0) - dt;
      if (this.toyScan > 0 || !this.toySource) return false;
      this.toyScan = 0.5;
      const p = this.object.position;
      let best = null, bestD = CAT_FISH.reach;
      for (const c of this.toySource()) {
        if (Math.abs(c.at.y - p.y) > 0.06) continue; // on a table, or on another floor
        const d = Math.hypot(c.at.x - p.x, c.at.z - p.z);
        if (d < bestD && this.clearPath(c.at.x, c.at.z)) { best = c; bestD = d; }
      }
      if (!best) return false;
      this.toy = { ...best, phase: 'notice', t: 0 };
      this.play = null;
    }
    const T = this.toy, o = this.object;
    T.t += dt;
    if (!(this.toySource?.() ?? []).some((c) => c.thing === T.thing)) { this.toyDone(); return false; } // taken away
    if (T.phase === 'notice') {
      this.lookTowards(T.at, Math.min(1, T.t * 3));
      if (T.t > 0.6) { T.phase = 'walk'; T.t = 0; }
      return true;
    }
    if (T.phase === 'walk') {
      this.wantStand = 1;
      const dx = T.at.x - o.position.x, dz = T.at.z - o.position.z, dist = Math.hypot(dx, dz);
      const stop = KITTEN.stop + 0.15 * this.shape.size; // its paw reaches it
      o.rotation.y = Math.atan2(dx, dz);
      const go = this.standing ? Math.min(CAT_FISH.speed * KITTEN.run * dt, Math.max(0, dist - stop)) : 0;
      const nx = o.position.x + (dx / (dist || 1)) * go, nz = o.position.z + (dz / (dist || 1)) * go;
      if (go > 0 && this.obstacles().some((s) => distToSeg(nx, nz, s) < 0.08)) { this.toyDone(); return false; } // blocked: gives up
      o.position.x = nx; o.position.z = nz;
      this.followRug();
      if (go > 0) this.stride(go);
      this.head.rotation.set(0.2, 0, 0);
      this.tailGroup.rotation.y = 0.3 * Math.sin(T.t * 6);
      if (this.standing && dist - stop < 0.01) { T.phase = 'bat'; T.t = 0; }
      return true;
    }
    // bat: it sits, the front paw swipes; at the top of the second swipe the thing goes over
    const w = Math.min(1, T.t / 0.2);
    this.act.swat = w * (0.6 + 0.4 * Math.sin(T.t * 12));
    this.head.rotation.set(0.35, 0, 0);
    if (!T.tipped && T.t > 0.7) { T.tipped = true; this.onTip?.(T.thing); }
    if (T.t > 1.1) { this.toyDone(); this.t = 3.7; }
    return true;
  }

  toyDone() {
    this.toy = null;
    this.toyScan = KITTEN.look;
  }

  // --- walking off after a pat (#206) -------------------------------------------------------------------------
  /** Pick a way out: away from the visitor, the longest clear straight walk (up to CAT_LEAVE.dist) among a fan of directions. */
  leave() {
    const o = this.object, p = o.position, f = this.petFrom ?? { x: p.x, z: p.z - 1 };
    if (this.on || (this.outdoor && this.outdoorCat)) { // furniture / promoted outdoor cat: turn away and fade in place (#1830)
      this.leaveY = p.y;
      this.leaving = { t: 0, yaw: Math.atan2(p.x - f.x, p.z - f.z), d: 0, gone: 0, from: o.rotation.y };
      return;
    }
    const away = Math.atan2(p.x - f.x, p.z - f.z), segs = this.obstacles();
    let best = null;
    for (const off of [0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5, 2.2, -2.2]) {
      const yaw = away + off;
      let d = 0;
      for (let s = 0.25; s <= CAT_LEAVE.dist; s += 0.25) {
        const x = p.x + Math.sin(yaw) * s, z = p.z + Math.cos(yaw) * s;
        if (stairHeight(x, z) !== null || segs.some((sg) => distToSeg(x, z, sg) < 0.16) || segs.some((sg) => segIntersect(p.x, p.z, x, z, sg))) break;
        d = s;
      }
      if (!best || d > best.d + 0.3) best = { yaw, d };
    }
    this.leaveY = p.y;
    this.leaving = { t: 0, yaw: best.yaw, d: best.d, gone: 0, from: o.rotation.y, speed: CAT_LEAVE.speed * (this.kitten ? KITTEN.run : 1) }; // a kitten scampers (#363)
    if (this.rand() < CAT_TAIL_UP.leave) this.raiseTail(best.d / CAT_LEAVE.speed + 2); // off it goes, tail up (#262)
  }

  /** On the floor, walking: up onto a rug or down off it (#317; it kept the height it started at). */
  followRug() {
    if (this.rugY == null) return;
    const p = this.object.position, level = p.y > LEVELS[0].floor + 1.6 ? 1 : 0, h = rugLift(level, p.x, p.z);
    p.y += h - this.rugY;
    this.rugY = h;
  }

  updateLeaving(dt) {
    const L = this.leaving, o = this.object;
    if (L.pounce != null) { // a kitten after a pat (#363): a pounce at the visitor's hand / feet, then it turns and runs
      L.pounce += dt;
      const f = this.petFrom ?? { x: o.position.x, z: o.position.z + 1 };
      o.rotation.y = Math.atan2(f.x - o.position.x, f.z - o.position.z);
      this.pounceAnim(L.pounce / KITTEN.play);
      if (L.pounce >= KITTEN.play) { L.pounce = null; L.from = o.rotation.y; }
      return;
    }
    L.t += dt;
    // get up and turn round (0.5 s, stepping round on the spot), then walk off on all four (#224); fade out over the last
    // CAT_LEAVE.fade s of the walk (or in place if boxed in)
    this.wantStand = 1;
    const turn = Math.min(1, L.t / 0.5);
    let dy = L.yaw - L.from; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    const yaw = L.from + dy * turn * turn * (3 - 2 * turn);
    if (this.stand > 0.5) this.stride(Math.abs(yaw - o.rotation.y) * 0.15 * this.shape.size);
    o.rotation.y = yaw;
    this.head.rotation.set(0.1, 0, 0);
    if (turn >= 1 && this.standing) {
      const go = Math.min((L.speed ?? CAT_LEAVE.speed) * dt, Math.max(0, L.d - L.gone));
      o.position.x += Math.sin(L.yaw) * go; o.position.z += Math.cos(L.yaw) * go;
      L.gone += go;
      this.followRug();
      if (go > 0) this.stride(go);
      this.tailGroup.rotation.y = 0.3 * Math.sin(L.t * 4.5);
    }
    const walkTime = L.d / (L.speed ?? CAT_LEAVE.speed) + 0.5 + CAT_WALK.rise, fadeFrom = Math.max(0.5, walkTime - CAT_LEAVE.fade);
    const a = 1 - THREE.MathUtils.clamp((L.t - fadeFrom) / CAT_LEAVE.fade, 0, 1);
    this.setOpacity(a);
    if (a <= 0) { if (this.isMiele) this.mieleLock = false; this.hide(); this.onLeft?.(); } // Miele walked off: she may come again (#328)
  }

  // --- Miele in the visitor's arms (#328, miele.js) ---------------------------------------------------------
  /** Taken up: she becomes a child of `holder` (in the camera), sitting, nothing else going on. */
  pickUp(holder) {
    this.stopPetting();
    this.dropFish();
    this.play = null; this.toy = null; // no kitten pounce/batting survives reparenting (#1061)
    this.leaving = null;
    this.released = null;
    this.outdoor = false;
    this.setOpacity(1);
    this.tailUp = false; this.tailU = 0; this.tailWait = this.nextTailWait();
    this.root ??= this.object.parent;
    this.on = null; this.rugY = null; this.door = null;
    this.held = true;
    holder.add(this.object);
    this.object.position.set(0, 0, 0);
    this.object.rotation.set(0, 0, 0);
    this.t = 0;
  }

  /** Put down at world point `p` (the floor, a bed, a sofa), facing `face` (the visitor's eye): she looks, then walks off. */
  putDown(p, face) {
    this.held = false;
    this.hugging = false;
    (this.root ?? this.object.parent).add(this.object);
    const o = this.object, floor = p.y > LEVELS[0].floor + 1.6 ? LEVELS[1].floor : LEVELS[0].floor;
    o.position.set(p.x, p.y, p.z);
    o.rotation.set(0, Math.atan2(face.x - p.x, face.z - p.z), 0);
    this.outdoor = !!this.outdoorAt?.(p); // #1287: put down outdoors / on a roof (main.js): she stays where she is, no walking off
    this.on = this.outdoor || p.y - floor > 0.1 ? 'sit' : null; // on a bed / sofa / outdoors: she fades out there (`leave`)
    this.rugY = this.on ? null : rugLift(p.y > LEVELS[0].floor + 1.6 ? 1 : 0, p.x, p.z);
    this.petFrom = { x: face.x, z: face.z };
    this.shut = false;
    this.released = { t: 0, meowed: false };
  }

  /** Held: sitting in the arms, the front paws over your arm, looking up at you; eyes shut while hugged. */
  heldBehave(dt) {
    this.t += dt;
    this.head.rotation.set(-0.4 + 0.05 * Math.sin(this.t * 0.9), 0.18 * Math.sin(this.t * 0.5), 0.08 * Math.sin(this.t * 0.7));
    this.tailGroup.rotation.y = 0.15 * Math.sin(this.t * 1.7);
    const blink = this.t % 4 < 0.15, shut = this.hugging || blink;
    this.shut = shut;
  }

  /** Just put down: up on her feet (on the floor), a look and a meow at you, then off she goes (`leave`). */
  releasedBehave(dt) {
    const R = this.released, p = this.object.position;
    R.t += dt;
    this.wantStand = this.on ? 0 : 1;
    if (this.watchPoint) this.lookTowards(this.watchPoint(), Math.min(1, R.t * 3));
    if (!R.meowed && R.t > 0.5) { R.meowed = true; sfx.meow({ x: p.x, y: p.y + 0.3, z: p.z }, this.variant.pitch * (this.breed.pitch ?? 1), this.voice); }
    if (R.t >= MIELE.linger) { this.released = null; if (!this.outdoor) this.leave(); } // outdoors she sits on (#1287, CAT_OUTDOOR)
  }

  // --- a fish finger on the floor (#163) ---------------------------------------------------------------
  /** Which level the cat is on, and the walls + doors there (as they are now). */
  obstacles() {
    const level = this.object.position.y > LEVELS[0].floor + 1.6 ? 1 : 0;
    const onLevel = (d) => (d.object.position.y < LEVELS[0].floor + 1.6 ? 0 : 1) === level;
    return [...this.world.levels[level].segments, ...this.world.doors.filter(onLevel).map((d) => d.segment())];
  }

  /** Can it walk straight from where it sits to (x, z)? Nothing in the way, the spot itself free, no stairs. */
  clearPath(x, z) {
    const p = this.object.position, segs = this.obstacles();
    if (stairHeight(x, z) !== null) return false;
    if (segs.some((s) => segIntersect(p.x, p.z, x, z, s))) return false;
    return !segs.some((s) => distToSeg(x, z, s) < 0.1);
  }

  /** Look for a fish finger lying on the cat's floor within reach, in the open (same room). */
  findFish() {
    const p = this.object.position, v = new THREE.Vector3();
    let best = null, bestD = CAT_FISH.reach;
    for (const f of this.fishSource?.() ?? []) {
      if (f.state !== 'placed') continue;
      f.middle(v);
      if (Math.abs(v.y - p.y) > (f.held ? 2 : 0.05)) continue; // on a table, or on another floor (a fish held out: the hand's height, #1766)
      const d = Math.hypot(v.x - p.x, v.z - p.z);
      if (d < bestD && this.clearPath(v.x, v.z)) { best = f; bestD = d; }
    }
    return best;
  }

  dropFish() {
    if (this.fish?.phase === 'eat') this.fish.f.model.scale.setScalar(1); // interrupted: the fish finger is whole again
    this.fish = null;
    this.toy = null; this.play = null; // a kitten's game stops too (#363)
  }

  /** Turn the head towards world point `q` (eased by k). */
  lookTowards(q, k = 1) {
    const o = this.object;
    let yaw = Math.atan2(q.x - o.position.x, q.z - o.position.z) - o.rotation.y;
    yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw));
    this.head.rotation.set(0.2 * k, THREE.MathUtils.clamp(yaw, -1.1, 1.1) * k, 0);
  }

  /** The fish finger behaviour; true while it runs (the washing waits). */
  updateFish(dt) {
    if (!this.fish) {
      this.fishScan -= dt;
      if (this.fishScan > 0 || !this.fishSource) return false;
      this.fishScan = 0.4;
      const f = this.findFish();
      if (!f) return false;
      this.fish = { f, phase: 'notice', t: 0, at: f.middle(new THREE.Vector3()) };
      this.nextMeow = 0; // a meow at once: "is that for me?"
    }
    const F = this.fish, o = this.object, size = this.shape.size;
    F.t += dt;
    this.nextMeow -= dt;
    if (this.nextMeow <= 0) {
      sfx.meow({ x: o.position.x, y: o.position.y + 0.3, z: o.position.z }, this.variant.pitch * (this.breed.pitch ?? 1), this.voice);
      this.nextMeow = 6 + this.rand() * 6;
    }
    // taken away before it got there: it only looks after it (at the visitor) for a while
    if (F.phase !== 'look' && F.f.state !== 'placed') {
      F.phase = 'look'; F.t = 0; F.f.model.scale.setScalar(1);
    }
    if (F.phase === 'look') {
      this.lookTowards(this.watchPoint?.() ?? F.at, Math.min(1, F.t * 3));
      if (F.t > CAT_FISH.look) this.dropFish();
      return true;
    }
    if (F.phase === 'notice') { // turns its head to it, then gets up
      this.lookTowards(F.at, Math.min(1, F.t * 3));
      if (F.t > CAT_FISH.notice) { F.phase = 'walk'; F.t = 0; }
      return true;
    }
    if (F.phase === 'walk') {
      this.wantStand = 1; // up on all four first (#224), then it walks
      if (F.f.held) F.f.middle(F.at); // a fish held out moves with the hand (#1766)
      const dx = F.at.x - o.position.x, dz = F.at.z - o.position.z, dist = Math.max(1e-6, Math.hypot(dx, dz));
      const stop = CAT_FISH.stop * size;
      o.rotation.y = Math.atan2(dx, dz);
      const go = this.standing ? Math.min(CAT_FISH.speed * dt, Math.max(0, dist - stop)) : 0;
      const nx = o.position.x + (dx / dist) * go, nz = o.position.z + (dz / dist) * go;
      if (go > 0 && this.obstacles().some((s) => distToSeg(nx, nz, s) < 0.08)) { F.phase = 'look'; F.t = 0; return true; } // blocked: gives up
      o.position.x = nx; o.position.z = nz;
      this.followRug();
      if (go > 0) this.stride(go); // the legs (pose), the head looks ahead and down a little, the tail sways
      this.head.rotation.set(0.15, 0, 0);
      this.tailGroup.rotation.y = 0.25 * Math.sin(F.t * 4.5);
      if (this.standing && dist - stop < 0.01) { F.phase = 'eat'; F.t = 0; F.chew = 0; }
      return true;
    }
    // eat: it bends down to the floor on all four (or takes it from the hand, #1766), the fish finger shrinks, small munching sounds; then a purr
    const down = Math.min(1, F.t / 0.4);
    this.wantStand = 1;
    Object.assign(this.act, { eat: F.f.held ? 0 : down, jaw: down * (0.35 + 0.35 * Math.sin(F.t * 14)) });
    this.head.rotation.set(0.04 * Math.sin(F.t * 14), 0, 0);
    F.f.model.scale.setScalar(Math.max(0.05, 1 - F.t / CAT_FISH.eat));
    F.chew -= dt;
    if (F.chew <= 0 && F.t < CAT_FISH.eat) { sfx.chew(F.at, 0.45); F.chew = 0.6; }
    if (F.t >= CAT_FISH.eat) {
      F.f.model.scale.setScalar(1);
      this.onFishEaten?.(F.f);
      sfx.purr({ x: o.position.x, y: o.position.y + 0.3, z: o.position.z }, 3, this.variant.pitch * (this.breed.pitch ?? 1), this.voice);
      this.dropFish();
      this.t = 0; // then it sits down and washes itself
      this.nextMeow = 8 + this.rand() * 8;
    }
    return true;
  }

  updatePetting(dt) {
    this.petT -= dt;
    this.petPhase += dt;
    if (!this.photoTaken && this.petPhase >= 0.7) { this.photoTaken = true; this.photoOnce(); } // eyes shut, the hand there: a photo (game time, it walks off afterwards, #206)
    const k = Math.min(1, this.petPhase / 0.4) * Math.min(1, this.petT / 0.4); // ease in/out
    const closed = this.petPhase > 0.3 && this.petT > 0.2;
    this.shut = closed;
    // head turns towards the visitor, tips up into the hand and rubs side to side
    const o = this.object, f = this.petFrom ?? { x: o.position.x, z: o.position.z + 1 };
    let yaw = Math.atan2(f.x - o.position.x, f.z - o.position.z) - o.rotation.y;
    yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw));
    const rub = Math.sin(this.petPhase * 2.6);
    this.head.rotation.set(-0.3 * k, THREE.MathUtils.clamp(yaw, -0.9, 0.9) * 0.5 * k + 0.25 * rub * k, 0.35 * rub * k);
    this.tailGroup.rotation.y = 0.15 * Math.sin(this.petPhase * 1.3);
    // the hand strokes from the forehead back along the neck, following the rub
    const s = (Math.sin(this.petPhase * 2.6 - Math.PI / 2) + 1) / 2; // 0 = head, 1 = back
    this.hand.visible = this.petT > 0.15 && this.ownHand; // else the visitor's own hand strokes it (#242, petHand)
    if (this.figure.point('crown', this.hand.position)) this.hand.position.lerp(this.figure.point('back', palmAt), s);
    this.hand.position.x += 0.02 * rub; this.hand.position.y += 0.016;
    this.hand.rotation.set(0.25 - 0.35 * s, Math.PI, 0);
    if (this.breed.rare) this.updateStars(k);
    if (this.petT <= 0) {
      this.stopPetting();
      this.leave();
      if (this.kitten && this.rand() < KITTEN.pounce) this.leaving.pounce = 0; // a kitten pounces at you first (#363)
    }
  }

  /** Stars rise in a slow spiral around the cat and fade, faded in/out with the pat (`k`). */
  updateStars(k) {
    const st = this.stars, pos = st.geometry.attributes.position, col = st.geometry.attributes.color;
    st.visible = true;
    st.userData.seeds.forEach((sd, i) => {
      const life = (this.petPhase / 1.8 + sd.phase) % 1;
      const a = sd.angle + life * 1.8, r = 0.16 + 0.08 * life;
      pos.setXYZ(i, Math.sin(a) * r, 0.12 + 0.5 * life, Math.cos(a) * r);
      const b = k * Math.sin(Math.PI * life) * (0.7 + 0.3 * Math.sin(this.petPhase * 9 + i)); // twinkle
      col.setXYZ(i, sd.tint[0] * b, sd.tint[1] * b, sd.tint[2] * b);
    });
    pos.needsUpdate = col.needsUpdate = true;
  }
}

// Stable numbers are append-only, independent of spawn weights, import order and UI grouping.
registerCats(BREEDS, {
  'huskatt/svartvit': [1, 2],
  'huskatt/rödrandig': [3, 4],
  'huskatt/grå': [5, 6],
  'huskatt/svart': [7, 8],
  'huskatt/vit': [9, 10],
  'huskatt/röd och vit': [11, 12],
  'siames/siames': [13, 14],
  'brittiskt korthår/blå': [15, 16],
  'maine coon/rödrandig': [17, 18],
  'maine coon/grå': [19, 20],
  'maine coon/brunrandig': [21, 22],
  'norsk skogkatt/svartvit': [23, 24],
  'norsk skogkatt/grå': [25, 26],
  'norsk skogkatt/vit': [27, 28],
  'perser/vit': [29, 30],
  'perser/gräddvit': [31, 32],
  'perser/grå': [33, 34],
  'sphynx/naken': [35, 36],
  'Miele/Miele': [37],
});
