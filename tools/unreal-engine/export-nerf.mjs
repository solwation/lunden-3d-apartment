// #2714: the web's Nerf blasters, foam darts and the Nerf target for the Unreal port, read from the web's own modules (never
// typed in by hand). Writes tools/unreal-engine/nerf-params.json, which tools/unreal-engine/python/build_nerf.py turns into
// BP_LundenNerf's defaults and baked sounds, and which tests/test_nerf.py checks the game against.
//
// It stores src/config.js TOYS.nerf (the board, the three blasters, the dart), LEVELS' floors (src/nerf.js nerfFloor),
// TARGET and TARGET_SCORE, the target's ground (src/surroundings.js groundY), the muzzle literals of src/toys.js Blaster.onUse (0.3 m ahead, 0.03 up) and its recoil
// (Blaster.tick), the score board's words (src/target.js draw) and the rise (Target.update), hashes of the web bodies the
// Python side transcribes (stepNerf, nerfFloor, Darts.fire / update / impact, Blaster.onUse / tick, Target.points / hit /
// reset / update / draw, sfx.nerf / pling / splat / click), and the web's own answers: stepNerf trajectories at 20 ms
// steps and Target.points for a set of hits and shooting distances.
//
//   THREE_DIR=<node_modules/three> node tools/unreal-engine/export-nerf.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'nerf-params.json');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) {
  console.error(`export-nerf: three.js not found at ${three} (set THREE_DIR)`); process.exit(2);
}
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };

const src = (f) => pathToFileURL(path.join(root, 'src', f)).href;
const text = (f) => fs.readFileSync(path.join(root, 'src', f), 'utf8').replace(/\r\n/g, '\n'); // (a Windows checkout has CRLF)
const THREE = await import('three');
const { TOYS, LEVELS, TARGET, TARGET_SCORE, COMBAT, MARKS, BOW, BUTTERFLY } = await import(src('config.js'));
const { stepArrow } = await import(src('bowflight.js'));
const { stepNerf, nerfFloor } = await import(src('nerf.js'));
const { groundY } = await import(src('surroundings.js'));
const { chooseTargetSpot, advanceTarget, initialTarget } = await import(src('targetmove.js'));
const { creditTarget } = await import(src('targetscore.js'));
const { magicButterflies, magicScale, foldButterfly } = await import(src('butterflymodel.js'));

const fail = (what) => { console.error(`export-nerf: ${what} not found`); process.exit(3); };
const need = (re, file, what) => re.exec(text(file)) ?? fail(`${file} ${what}`);
const hash = (s) => crypto.createHash('sha256').update(s).digest('hex');
// a method or function body by its first line's indent: `  name(args) {` … the next line at that indent with `}`
const method = (file, head, indent = '  ') => {
  const at = text(file).indexOf('\n' + indent + head);
  if (at < 0) fail(`${file} ${head}`);
  const rest = text(file).slice(at + 1), end = rest.indexOf('\n' + indent + '}');
  if (end < 0) fail(`${file} ${head} end`);
  const body = rest.slice(0, end + indent.length + 2);
  return { sha256: hash(body), lines: body.split('\n').length };
};
// #3063: a method of a class (the first `  head` after `class Name`), for methods several classes share a name with
const classMethod = (file, cls, head) => {
  const all = text(file), from = all.indexOf(`\nclass ${cls} `) >= 0 ? all.indexOf(`\nclass ${cls} `) : all.indexOf(`\nexport class ${cls} `);
  if (from < 0) fail(`${file} class ${cls}`);
  const at = all.indexOf('\n  ' + head, from);
  if (at < 0) fail(`${file} ${cls}.${head}`);
  const rest = all.slice(at + 1), end = rest.indexOf('\n  }');
  const body = rest.slice(0, end + 4);
  return { sha256: hash(body), lines: body.split('\n').length };
};
const sfxBody = (name) => {
  const m = new RegExp(`\\n {2,4}${name}\\([^)]*\\) \\{\\n([\\s\\S]*?)\\n {2,4}\\},\\n`).exec(text('audio.js')) ?? fail(`audio.js sfx.${name}`);
  return { sha256: hash(m[1]), lines: m[1].split('\n').length };
};

// src/toys.js Blaster.onUse: from = where().addScaledVector(dir, 0.3); dir.add((0, 0.03, 0)).normalize()
// #3079: cloudflare/players.js COMBAT.weapons ({ key: { range, every } }; the blaster's range is TOYS.nerf.dart.range)
function weaponRules() {
  const room = fs.readFileSync(path.join(root, 'cloudflare/players.js'), 'utf8').replace(/\r\n/g, '\n');
  const block = /\n  weapons: \{\n([\s\S]*?)\n  \},/.exec(room) ?? fail('cloudflare/players.js COMBAT.weapons');
  const out = {};
  for (const [, key, range, every] of block[1].matchAll(/(\w+): \{ range: ([^,]+), every: ([\d.]+) \}/g))
    out[key] = { range: range === 'TOYS.nerf.dart.range' ? TOYS.nerf.dart.range : Number(range), every: Number(every) };
  if (!COMBAT.weapons.every((k) => out[k] && Number.isFinite(out[k].range))) fail('a range for every COMBAT.weapons key');
  return out;
}
// #3079: combat.js remote's streak colours and lives (web / wand / rifle) and its balls (the constructor's sphere and colour)
function remoteLooks() {
  const body = text('combat.js');
  const c = need(/m\.w === 'web' \? 0x([0-9a-f]+) : m\.w === 'wand' \? 0x([0-9a-f]+) : 0x([0-9a-f]+), m\.w === 'web' \? ([\d.]+) : m\.w === 'wand' \? ([\d.]+) : ([\d.]+)\)/, 'combat.js', 'remote streaks');
  const ball = need(/new THREE\.SphereGeometry\(([\d.]+), 12, 8\), ballMat = new THREE\.MeshLambertMaterial\(\{ color: 0x([0-9a-f]+) \}\)/, 'combat.js', 'remote balls');
  const speed = need(/b\.v\.copy\(d\)\.multiplyScalar\(m\.s \|\| ([\d.]+)\)/, 'combat.js', 'remote ball speed');
  const lift = need(/o\.clone\(\)\.addScaledVector\(d, ([\d.]+)\)\.setY\(o\.y - ([\d.]+)\)/, 'combat.js', 'remote rifle streak start');
  return { streaks: { web: { color: parseInt(c[1], 16), life: Number(c[4]) } /* #3233 */, wand: { color: parseInt(c[2], 16), life: Number(c[5]) }, rifle: { color: parseInt(c[3], 16), life: Number(c[6]) },
    rifleFrom: { ahead: Number(lift[1]), down: Number(lift[2]) } },
    ball: { r: Number(ball[1]), color: parseInt(ball[2], 16), speed: Number(speed[1]) } };
}
const muzzle = need(/const from = this\.where\(\)\.addScaledVector\(dir, ([\d.]+)\);\s*this\.darts\.fire\(from, dir\.add\(new THREE\.Vector3\(0, ([\d.]+), 0\)\)\.normalize\(\)/, 'toys.js', 'Blaster.onUse muzzle');
// Blaster.tick: kick decays dt * 6; position.z = held.z + 0.05 * kick; rotation.x = 0.05 + 0.2 * kick
const recoil = need(/this\.kick = Math\.max\(0, this\.kick - dt \* ([\d.]+)\);\s*this\.model\.position\.z = T\.nerf\.held\.z \+ ([\d.]+) \* this\.kick;[^\n]*\n\s*this\.model\.rotation\.x = ([\d.]+) \+ ([\d.]+) \* this\.kick;/, 'toys.js', 'Blaster.tick recoil');
const cooldown = need(/backVerb: 'hänga tillbaka blastern på'[\s\S]*?cooldown: ([\d.]+), useLabel: '([^']+)'/, 'toys.js', 'Blaster cooldown');
// src/target.js draw: `Poäng: ${total}` and `Bästa skott: ${best}`; update: the rise over 0.6 s (smoothstep)
const words = need(/fillText\(`([^`$]+)\$\{this\.score\.total\}`[\s\S]*?fillText\(`([^`$]+)\$\{this\.score\.best\}`/, 'target.js', 'draw');
const rise = need(/const k = Math\.max\(0, Math\.min\(1, this\.k \+ \(show \? dt : -dt\) \/ ([\d.]+)\)\);/, 'target.js', 'update rise');
const badge = need(/badge\(`([^$`]*)\$\{pts\}`/, 'target.js', 'hit badge');
// #3061: Darts.impact's paint splash: the target's smaller one (size) and the ordinary one (MARKS.kinds.splash)
const targetSplash = need(/target\.hit\(h\.point, d\.from\); this\.marks\.add\('splash', h, \{ color: d\.color, force: true, size: ([\d.]+) \}\)/, 'toys.js', 'impact target splash');
// #3063: the wands' use (Holdable options in the Wand constructor)
const wandUse = need(/backVerb: 'hänga tillbaka trollstaven på'[\s\S]*?swing: ([\d.]+), cooldown: ([\d.]+), useLabel: '([^']+)'/, 'toys.js', 'Wand cooldown');
// #3065: the bow's loose (Bow.loose: from 0.35 m in front of the eye, 0.08 down) and the arrow's stuck depth (Arrows.update)
const bowLoose = need(/o\.addScaledVector\(d, ([\d.]+)\)\.y -= ([\d.]+);/, 'bow.js', 'Bow.loose origin');
const bowDepth = need(/addScaledVector\(a\.v\.clone\(\)\.normalize\(\), ([\d.]+) - B\.len\)/, 'bow.js', 'Arrows.update depth');
const bowTap = need(/performance\.now\(\) - this\.releasedAt < (\d+)\) return;/, 'bow.js', 'Bow.use guard');
// #2356: drawn, the bow comes towards the eye (Bow.setString: model.position.z = held.z + 0.04 k)
const bowToEye = need(/this\.model\.position\.z = B\.held\.z \+ ([\d.]+) \* k;/, 'bow.js', 'Bow.setString towards the eye');
const pitch = need(/sfx\.pling\(p, [^?]+\? ([\d.]+) : ([\d.]+)\)/, 'target.js', 'hit pling pitch');

// The web's own answers. stepNerf at the dart's 20 ms steps from a muzzle 1.5 m above the ground floor, three directions.
const r6 = (v) => (typeof v === 'number' ? Math.round(v * 1e6) / 1e6 + 0 : v);
const D = TOYS.nerf.dart;
const flights = [[0, 0.03, -1], [0, 0.3, -1], [0.5, -0.2, -1]].map((d) => {
  const dir = new THREE.Vector3(...d).normalize(), p = new THREE.Vector3(0, LEVELS[0].floor + 1.5, 0), v = dir.clone().multiplyScalar(D.speed);
  const floor = nerfFloor(p) + 0.008, path = [[p.x, p.y, p.z]];
  let travelled = 0;
  for (let i = 0; i < 200 && travelled < D.range - 1e-7 && p.y > floor; i++) {
    travelled += stepNerf(p, v, 0.02, D.range - travelled, floor);
    path.push([p.x, p.y, p.z]);
  }
  return { dir: dir.toArray(), floor, travelled, path };
});
// Target.points: the web's own method text (src/target.js pulls in the whole page, so it is not imported), run with the face at
// the origin (its local frame = the world's)
const pointsText = need(/\n  points\(p, from\) \{\n([\s\S]*?)\n  \}\n/, 'target.js', 'points')[1];
const points = new Function('T', `return function points(p, from) {\n${pointsText}\n};`)(TARGET);
const face = { worldToLocal: (v) => v };
const hits = [];
for (const [x, y] of [[0, 0], [0.05, 0], [0.1, 0.05], [0.2, 0], [0.3, 0.1], [0.39, 0], [0.41, 0]])
  for (const d of [1, 3, 5, 10])
    hits.push({ at: [x, y], from: d, points: points.call({ pending: null, k: 1, face }, new THREE.Vector3(x, y, 0), new THREE.Vector3(0, 0, -d)) });

// #3062: the target's move (src/targetmove.js) and its day score (src/targetscore.js), the web's own answers. The move's
// candidates from a few old spots (all choices for random() at each candidate's slice), the board turned to the shooter;
// advanceTarget's threshold; creditTarget over two days.
const shooter = [3, 1.6, 40];
const moveCases = [[TARGET.x, TARGET.z], TARGET.moveSpots[0], TARGET.moveSpots[20], [100, 100]].map(([x, z]) => {
  const old = { ...initialTarget(), x, z }, n = TARGET.moveSpots.length;
  const seen = new Map();
  for (let i = 0; i < 4 * n; i++) { const s = chooseTargetSpot(old, shooter, () => (i + 0.5) / (4 * n)); seen.set(`${s.x},${s.z}`, s); }
  return { old: [x, z], from: shooter, choices: [...seen.values()].map((s) => [s.x, s.z, s.rot]) };
});
const advance = [[49, 0], [49, 1], [40, 10], [0, 20]].map(([had, pts]) => {
  const s = advanceTarget({ ...initialTarget(), points: had }, pts, shooter, () => 0);
  return { had, pts, points: s.points, v: s.v, moved: s.x !== TARGET.x || s.z !== TARGET.z };
});
const credits = [];
{
  const s = { target: 0 };
  for (const [day, pts] of [['2026-12-20', 20], ['2026-12-20', 100], ['2026-12-20', 200], ['2026-12-20', 5], ['2026-12-21', 40]])
    credits.push({ day, pts, gain: creditTarget(s, pts, day), targetScore: s.targetScore, dayPts: s.targetDay.pts });
}

/** The wand's butterfly (#3559: src/butterflymodel.js magicButterflies, Foundry's tortoiseshell in greys) at Flutter's size, head along +z: its
 *  corners once each as `x y z grey wing` (1e-5 m, 1/1000 linear grey, 1 where the wing shapes move it), three indices a triangle, the hinge's
 *  distance from the middle and its height (m) and the beat's two angles (radians). One string each: a number a line would make the file four times as long. */
function wandButterfly() {
  const mesh = magicButterflies(new THREE.MeshBasicMaterial(), 0), g = mesh.geometry, k = magicScale(MARKS.magic.flutter.size);
  const at = g.attributes.position, grey = g.attributes.color, wings = g.morphAttributes.position[0], seen = new Map(), triangles = [];
  let hinge = 0, rise = 0;
  for (let i = 0; i < at.count; i++) {
    const wing = wings.getX(i) || wings.getY(i) ? 1 : 0;
    if (wings.getX(i)) [hinge, rise] = [Math.abs(at.getX(i) - wings.getX(i)) * k, (at.getY(i) - wings.getY(i)) * k];
    const key = [...[at.getX(i), at.getY(i), at.getZ(i)].map((v) => Math.round(v * k * 1e5) || 0), Math.round(grey.getX(i) * 1e3), wing].join(' ');
    if (!seen.has(key)) seen.set(key, seen.size);
    triangles.push(seen.get(key));
  }
  const angle = (amount) => { const [c, sn] = foldButterfly(mesh, amount).morphTargetInfluences; return Math.atan2(sn, 1 + c); };
  return { corners: [...seen.keys()].join(','), triangles: triangles.join(' '), hinge, rise, fold: { min: angle(BUTTERFLY.fold.min), max: angle(BUTTERFLY.fold.max), hz: BUTTERFLY.fold.hz } };
}

const data = {
  formatVersion: 1,
  kind: 'lunden-nerf-params',
  generator: 'tools/unreal-engine/export-nerf.mjs',
  owner: '#2714',
  units: 'web units: metres, seconds, radians; build_nerf.py converts lengths to centimetres and the web frame (x, y up, z) to Unreal (x, z, y)',
  nerf: { ...TOYS.nerf, muzzle: Number(muzzle[1]), lift: Number(muzzle[2]), cooldown: Number(cooldown[1]), useLabel: cooldown[2],
    recoil: { decay: Number(recoil[1]), back: Number(recoil[2]), pitch0: Number(recoil[3]), pitch: Number(recoil[4]) } },
  floors: LEVELS.map((l) => l.floor),
  target: { ...TARGET, range: TARGET.range.map(([upTo, k]) => [Number.isFinite(upTo) ? upTo : 1e9, k]), riseSeconds: Number(rise[1]),
    ground: groundY(TARGET.x, TARGET.z), spotGround: TARGET.moveSpots.map(([x, z]) => groundY(x, z)), board: [words[1], words[2]], badge: badge[1], pitch: { bullseye: Number(pitch[1]), other: Number(pitch[2]) } },
  targetScore: { ...TARGET_SCORE },
  // #3062: src/targetmove.js / src/targetscore.js answers (build_nerf.py MoveTarget / CreditTarget; test_nerf.py)
  targetMove: { cases: moveCases, advance, credits },
  // #3061: the darts' paint splashes (src/marks.js Marks.add / update, the 'splash' kind): size (m), life and fade (s), the pool
  marks: { splash: MARKS.kinds.splash, targetSize: Number(targetSplash[1]), fade: MARKS.fade, max: MARKS.max },
  // #3063: the wands (TOYS.wands, the Wand's swing / cooldown / use word) and their magic marks (MARKS.kinds.star, MARKS.magic)
  wands: { ...TOYS.wands, swing: Number(wandUse[1]), cooldown: Number(wandUse[2]), useLabel: wandUse[3], star: MARKS.kinds.star, magic: MARKS.magic, butterfly: wandButterfly() },
  // #3065: the bow and its arrows (src/config.js BOW; Bow.loose's origin, Arrows.update's stuck depth, Bow.use's guard, #2356 Bow.setString's towards the eye) and
  // stepArrow's answer for one shot at full draw, 20 ms steps over a second (bow_archery.py; test_bow.py)
  bow: { ...BOW, loose: { ahead: Number(bowLoose[1]), down: Number(bowLoose[2]) }, depth: Number(bowDepth[1]), tapGuard: Number(bowTap[1]) / 1000, toEye: Number(bowToEye[1]),
    trajectory: (() => { const p = new THREE.Vector3(0, 1.5, 0), vel = new THREE.Vector3(0, 0.6, -0.8).multiplyScalar(BOW.speed[1]), out = [];
      for (let i = 1; i <= 50; i++) { stepArrow(p, vel, 0.02); if (i % 10 === 0) out.push([p.x, p.y, p.z]); }
      return out; })(), trajectoryAbout: 'stepArrow from (0, 1.5, 0) at BOW.speed[1] along (0, 0.6, -0.8), 20 ms steps; the point every 0.2 s' },
  // #2715: the fight between armed players (src/combat.js): the body a dart meets, another player's dart's life, the red flash
  // and the hit marker's time; nerf_shared.py
  combat: { hitRadius: COMBAT.hitRadius, body: COMBAT.body, shotLife: COMBAT.shotLife, flash: COMBAT.flash,
    markerSeconds: COMBAT.hitMarker.lifeMs / 1000, dartColor: COMBAT.dartColor,
    fire: method('combat.js', 'fire(key, shot = null, held = false)'), remote: method('combat.js', 'remote(m, g)'),
    hit: method('combat.js', 'hit(m, g)'), hurt: method('combat.js', 'hurt(m, by = null)'), nerfBodyContact: method('nerf.js', 'export function nerfBodyContact(', ''),
    // #3079: the other weapons (weapons_shared.py): the room's ranges and rates (cloudflare/players.js COMBAT.weapons, sent to
    // the client in its welcome), the saber's cone, the others' streaks (remote: colour and life for the wand and the rifle)
    // and balls (the pool, its radius, colour and fallback speed), and aim()'s body, which the Unreal side follows
    weapons: weaponRules(), saberCone: COMBAT.saberCone, lines: COMBAT.lines, balls: COMBAT.balls, ...remoteLooks(),
    aim: method('combat.js', 'aim(key, shot = null)') },
  bodies: {
    stepNerf: method('nerf.js', 'export function stepNerf(', ''), nerfFloor: { sha256: hash(need(/export const nerfFloor = [^\n]+/, 'nerf.js', 'nerfFloor')[0]) },
    'Darts.fire': method('toys.js', 'fire(from, dir'), 'Darts.update': method('toys.js', 'update(dt) {\n    for (const d of this.list)'.split('\n')[0]),
    'Darts.impact': method('toys.js', 'impact(d, from)'), 'Blaster.onUse': method('toys.js', 'onUse() {\n    const cam = this.camera, dir'.split('\n')[0]),
    'Target.points': method('target.js', 'points(p, from)'), 'Target.hit': method('target.js', 'hit(p, from)'),
    'Target.reset': method('target.js', 'reset()'), 'Target.update': method('target.js', 'update(dt, show)'), 'Target.draw': method('target.js', 'draw()'),
    'Target.move': method('target.js', 'move(s, quiet = false)'), 'Target.place': method('target.js', 'place(s)'),
    chooseTargetSpot: method('targetmove.js', 'export function chooseTargetSpot(', ''), advanceTarget: method('targetmove.js', 'export function advanceTarget(', ''),
    facesShooter: { sha256: hash(need(/export const facesShooter = [^\n]+/, 'targetmove.js', 'facesShooter')[0]) },
    creditTarget: method('targetscore.js', 'export function creditTarget(', ''), targetScoreOf: method('targetscore.js', 'export function targetScoreOf(', ''),
    localDay: { sha256: hash(need(/export const localDay = [^\n]+/, 'targetscore.js', 'localDay')[0]) },
    'Wand.onUse': classMethod('toys.js', 'Wand', 'onUse(speed) {'), 'Wand.tick': classMethod('toys.js', 'Wand', 'tick(dt) {'),
    'Wand.onTake': classMethod('toys.js', 'Wand', 'onTake()'), 'Sparkles.constructor': classMethod('toys.js', 'Sparkles', 'constructor(scene) {'),
    'Sparkles.burst': classMethod('toys.js', 'Sparkles', 'burst(at, color'), 'Sparkles.update': classMethod('toys.js', 'Sparkles', 'update(dt) {'),
    'Marks.magic': method('marks.js', 'magic(hit, eye) {'), 'Flutter.spawn': classMethod('marks.js', 'Flutter', 'spawn(hit, color) {'),
    'Flutter.update': classMethod('marks.js', 'Flutter', 'update(dt) {'),
    'Bow.loose': classMethod('bow.js', 'Bow', 'loose(k) {'), 'Bow.tick': classMethod('bow.js', 'Bow', 'tick(dt) {'),
    'Bow.trigger': classMethod('bow.js', 'Bow', 'trigger(on) {'), 'Bow.use': classMethod('bow.js', 'Bow', 'use() {'),
    'Bow.setString': classMethod('bow.js', 'Bow', 'setString(k) {'), 'Arrows.fire': classMethod('bow.js', 'Arrows', 'fire(o, v'),
    'Arrows.update': classMethod('bow.js', 'Arrows', 'update(dt) {'), stepArrow: method('bowflight.js', 'export function stepArrow(', ''),
    'Marks.add': method('marks.js', 'add(kind, { point, normal, object }'), 'Marks.update': method('marks.js', 'update(dt) {\n    this.clock'.split('\n')[0]),
  },
  sounds: { playerHit: sfxBody('playerHit'), nerf: sfxBody('nerf'), pling: sfxBody('pling'), splat: sfxBody('splat'), click: sfxBody('click'), thwip: sfxBody('thwip'),
    about: 'src/audio.js; build_nerf.py transcribes nerf, pling (at the two pitches), splat; click is lift_audio.bake("Click")' },
  flights,
  hits,
  source: 'src/toys.js Darts / Blaster / nerfBoard, src/nerf.js stepNerf / nerfFloor, src/target.js Target, src/targetmove.js, src/targetscore.js, src/config.js TOYS.nerf / TARGET / TARGET_SCORE / LEVELS, src/audio.js',
};

const json = JSON.stringify(data, (_, v) => r6(v), 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8') : '';
  if (have !== json) { console.error('export-nerf: nerf-params.json is stale (run export-nerf.mjs)'); process.exit(1); }
  console.log('export-nerf: nerf-params.json is current');
} else {
  fs.writeFileSync(OUT, json);
  console.log(`export-nerf: wrote ${path.relative(root, OUT)} (${data.flights.length} flights, ${data.hits.length} hits)`);
}
