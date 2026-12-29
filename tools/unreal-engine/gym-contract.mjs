// #2686: the outdoor gym's exercise rules from the real web code for the Unreal port (python/build_outdoor_gym.py,
// tests/test_outdoor_gym.py): GymEffort's constants and frame sequences played by src/gymeffort.js itself (F presses and
// 60 Hz frames: the level, the peak and the completed repetitions after every frame), and the HUD's Swedish lines from
// src/gymefforthud.js, src/main.js and src/gymapparatus.js (checked against the source text, so a changed line fails --check).
// The stations' places and the view along a cycle come with the export (export-outdoor-gym.js, measurements.json
// interaction.outdoorGym). #3011: the four course routes (armgång, sidoklättring, balansgång, stubbar), which the export
// lists as notPorted, come from here instead: the web's own OutdoorGym (src/gymapparatus.js) places each route's pick box,
// approach point and view, and its own moveApparatus gives the eye along the way out (every STEP m) and, for the routes
// that turn with the walker (followHeading), the heading of the leg under each sample.
//   node tools/unreal-engine/gym-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { roundCm, webToUnreal, webToUnrealRounded, webYawToUnrealYaw } from './coordinates.mjs';

// src/outdoorgym.js pulls in the wood grain's canvas: a minimal page for Node (as fishing-contract.mjs)
const ctx = new Proxy({ createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) },
  { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {} })), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.document ??= { createElement: () => ({ getContext: () => ctx, width: 0, height: 0, style: {} }), addEventListener() {},
  body: { appendChild() {} }, getElementById: () => null, querySelector: () => null };
const THREE = await import('three');
const { OUTDOOR_GYM: C } = await import('../../src/config.js');
const { GymEffort } = await import('../../src/gymeffort.js');
const { OutdoorGym } = await import('../../src/outdoorgym.js');
const { moveApparatus, legacyGymBody } = await import('../../src/gymapparatus.js');
const { parkGround } = await import('../../src/surroundings.js');
const { applyGymBodyPose } = await import('../../src/gymbodypose.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/gymeffort.js', 'src/gymefforthud.js', 'src/outdoorgym.js', 'src/gymapparatus.js', 'src/main.js',
  'src/remote-pose.js', 'src/gymposewire.js', 'src/gymbodypose.js',
  'tools/unreal-engine/gym-contract.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));

// src/gymefforthud.js update (keyboard, a station without a route), src/outdoorgym.js status, src/main.js the aim label,
// src/gymapparatus.js / src/outdoorgym.js blockedText
const texts = {
  ready: 'Gör dig redo…',
  top: 'Toppen nådd! Släpp ner helt för en repetition.',
  press: 'Tryck F snabbt flera gånger för att ta i. Släpp för att sänka.',
  exit: 'E / mellanslag / C: avsluta träningen',
  one: 'repetition', many: 'repetitioner', separator: ' · ',
  aim: 'Träna – ', blocked: 'Ställ dig på marken med tomma händer först',
  // #3011: a course route's HUD (src/gymefforthud.js, keyboard) and its share of the round in the status (src/outdoorgym.js)
  routeDone: 'Rundan klar! Fyll kraften och släpp helt för en repetition.',
  routePress: 'Tryck F för aktiva steg ut och tillbaka; E avslutar.', round: ' % av rundan',
};
const files = { ready: 'src/gymefforthud.js', top: 'src/gymefforthud.js', press: 'src/gymefforthud.js', exit: 'src/gymefforthud.js',
  one: 'src/outdoorgym.js', many: 'src/outdoorgym.js', separator: 'src/outdoorgym.js', aim: 'src/main.js', blocked: 'src/gymapparatus.js',
  routeDone: 'src/gymefforthud.js', routePress: 'src/gymefforthud.js', round: 'src/outdoorgym.js' };
for (const [key, file] of Object.entries(files)) if (!read(file).includes(texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(texts[key])}`);

/** Frames of `dt` s; `presses` are the frames that start with an F press (as main.js's keydown before the frame). */
function sequence(name, frames, presses, dt = 1 / 60) {
  const effort = new GymEffort(), rows = [];
  let reps = 0;
  for (let k = 0; k < frames; k++) {
    const pushed = presses.has(k) ? effort.push() : null;
    reps += effort.update(dt);
    rows.push({ k, pushed, level: Math.round(effort.level * 1e9) / 1e9, peaked: effort.peaked, reps });
  }
  return { name, dt, frames, presses: [...presses].sort((a, b) => a - b), rows };
}
const every = (from, to, step) => new Set(Array.from({ length: Math.floor((to - from) / step) + 1 }, (_, i) => from + i * step));
const sequences = [
  sequence('steady-presses', 600, every(0, 120, 6)), // a press every 0.1 s for 2 s, then let go: one repetition
  sequence('too-fast', 120, every(0, 60, 2)), // presses within pulseGap are refused
  sequence('two-reps', 900, new Set([...every(0, 60, 5), ...every(300, 360, 5)])),
  sequence('never-peaks', 400, every(0, 200, 20)), // too slow to reach the top: no repetition
  sequence('long-frame', 30, every(0, 10, 5), .3), // a frame over maxStep changes nothing
];
if (sequences[0].rows.at(-1).reps !== 1 || sequences[2].rows.at(-1).reps !== 2 || sequences[3].rows.at(-1).reps !== 0) throw new Error('the effort sequences changed meaning');

// #3011: the course routes. A route is walked out and back (distance 0..2 length, src/gymapparatus.js moveApparatus): the
// eye at `left` m along the way out is the same on the way back, and the heading turns round. Each push adds `stride` to
// the walk's goal and the walker moves `speed` m/s towards it; a followHeading route turns its view at `turn` rad/s.
const STEP = .05;
const deg = (r) => Math.round(r * 180 / Math.PI * 1e6) / 1e6;
const unreal = (v) => webToUnrealRounded([v.x, v.y, v.z]);
const gym = new OutdoorGym({ scene: new THREE.Group(), ground: parkGround });
const routes = gym.stations.filter((s) => s.route).map((s) => {
  const r = s.route, count = Math.ceil(r.length / STEP - 1e-9), eyes = [], headings = [], back = [];
  s.spot.yaw = s.initialYaw; // Carry the incoming heading across purely vertical steps (#3215).
  for (let k = 0; k <= count; k++) {
    r.distance = r.intent = Math.min(r.length * (1 - 1e-9), k * r.length / count); // (at the very end the web's leg search
    // can fall past the last leg by rounding and keep the old heading: sample just short of it)
    moveApparatus(s, 0, 1e6, 1); // (a long frame: the heading turns all the way to the leg's; dt does not move the eye)
    eyes.push(unreal(s.spot.pos));
    headings.push(roundCm(webYawToUnrealYaw(deg(s.spot.yaw))));
  }
  // the way back turns round (moveApparatus's `back`); a purely vertical step keeps the heading walked in with, so it
  // differs from the way out by more than 180 degrees there (#3215, #3011)
  for (let k = count; k >= 0; k--) {
    r.distance = r.intent = r.length * 2 - Math.min(r.length * (1 - 1e-9), k * r.length / count);
    moveApparatus(s, 0, 1e6, 1);
    back[k] = roundCm(webYawToUnrealYaw(deg(s.spot.yaw)));
  }
  r.distance = r.intent = 0; s.spot.yaw = s.initialYaw; moveApparatus(s, 0, 0, 1);
  const pick = s.target.pickable, p = pick.geometry.parameters;
  return { id: s.spec.id, label: s.spec.label, pose: s.pose, kind: s.spot.kind, follow: !!s.spot.followHeading,
    pick: { centre: unreal(pick.position), size: [p.width, p.depth, p.height].map((v) => roundCm(v * 100)), yaw: deg(-pick.rotation.y) },
    entry: webToUnrealRounded([s.entry[0], s.entryGround, s.entry[1]]),
    yaw: roundCm(webYawToUnrealYaw(deg(s.initialYaw))), startPitch: 0, // (Rest.begin: no lookPos, a sit)
    lengthCm: roundCm(r.length * 100), eyes, headings, back };
});
if (routes.length !== 4 || routes.some((r) => r.eyes.length < 2)) throw new Error('the outdoor gym no longer has four course routes');
const course = { strideCm: C.use.stride * 100, speedCm: C.use.speed * 100, turnDeg: roundCm(C.use.turn * 180 / Math.PI) };

// #3011: what the others see (src/remote-pose.js restState): gx = [kind, phase] (src/gymposewire.js: the exercise 1-8 and
// the effort level) and the figure's root p = spot.gymRoot. For a station the web's own legacyGymBody (räckhäv, bänkpress,
// step-up) or moveApparatus (sit-ups, dips) places it bilinearly in the effort level c and the figure's height scale s:
// root = base + c cycle + s scale + c s both (cm). On a route the root is the eye less its height (netEye on the net).
const rootOf = (s, cycle, scale) => {
  if (s.spot.gymWirePose) legacyGymBody(s, cycle, scale); else moveApparatus(s, cycle, 0, scale);
  return webToUnreal([s.spot.gymRoot.x, s.spot.gymRoot.y, s.spot.gymRoot.z]);
};
const poses = Object.fromEntries(gym.stations.map((s) => {
  const kind = s.spot.gymWirePose || s.pose;
  if (s.route) return [s.spec.id, { kind, dropCm: roundCm((s.pose === 3 ? C.use.netEye : C.eye) * 100) }];
  const [a, b, c, d] = [rootOf(s, 0, 1), rootOf(s, 1, 1), rootOf(s, 0, 2), rootOf(s, 1, 2)];
  return [s.spec.id, { kind, base: a.map((v, i) => roundCm(2 * v - c[i])), cycle: a.map((v, i) => roundCm(c[i] - d[i] + 2 * b[i] - 2 * v)),
    scale: a.map((v, i) => roundCm(c[i] - v)), both: a.map((v, i) => roundCm(d[i] - c[i] - b[i] + v)) }];
}));
// The hands the web's spectator body reaches for (src/gymbodypose.js applyGymBodyPose, poseOlof's targets collected
// instead of solved: fig.collectPose), at phase 0 and 1 for a figure of scale 1, in the figure's component space (cm:
// X = the web's x, Y = its z, Z = its y over the feet) with the elbow's pole beside the standing shoulder.
const SHOULDER = [20, 0, 145]; // (SK_LundenLook: shoulderL 20 cm out, 55 over the hips at 90)
const handsAt = (kind, phase) => {
  const fig = { object: { scale: { y: 1, z: 1 } }, collectPose: true };
  applyGymBodyPose(fig, [kind, phase]);
  return fig.pendingPose.hands.map((h, i) => ({
    at: [h.at[0], h.at[2], h.at[1]].map((v) => roundCm(v * 100)),
    pole: [(i ? -1 : 1) * SHOULDER[0] + h.pole[0] * 100, h.pole[2] * 100, SHOULDER[2] + h.pole[1] * 100].map(roundCm) }));
};
const hands = Object.fromEntries([1, 2, 3, 4, 5, 6, 7, 8].map((kind) => {
  const [low, high] = [handsAt(kind, 0), handsAt(kind, 1)];
  return [kind, { left: low[0].at, leftUp: high[0].at, right: low[1].at, rightUp: high[1].at, poleL: low[0].pole, poleR: low[1].pole }];
}));
if (Object.keys(poses).length !== 10 || Object.values(poses).some((p) => !(p.kind >= 1 && p.kind <= 8))) throw new Error('the gym poses changed');

// #3011: how near the bench press a remote presser lifts the shared log (src/outdoorgym.js observe, OUTDOOR_GYM.use.observerReach)
const observer = { reachCm: roundCm(C.use.observerReach * 100) };
const contract = { formatVersion: 2, sources, effort: C.effort, texts, sequences, course, routes, poses, hands, observer };
const file = new URL('./gym-contract.json', import.meta.url);
const stored = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
// (src/main.js: only its aim label, checked above)
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/gym-contract.mjs', ['src/main.js']), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) throw new Error('gym-contract.json is stale: run node tools/unreal-engine/gym-contract.mjs');
  console.log(`gym-contract: current, ${sequences.length} effort sequences and ${routes.length} routes from the real web game`);
} else { fs.writeFileSync(file, text); console.log(`gym-contract: ${sequences.length} effort sequences and ${routes.length} routes from the real web game`); }
