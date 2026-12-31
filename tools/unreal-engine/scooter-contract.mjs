// #2703: the rental e-scooters' riding rules from the real web code, for the Unreal port (python/build_scooters.py,
// tests/test_scooters.py). The scooter rides through the bicycle's Player path (mount, hull, ground support, dismount:
// bicycle-contract.mjs) with its own speed profile (src/scootermotion.js scooterProfile: SCOOTER.untuned; bikemotion.js
// bicycleSpeed), its standing rider's eye and pitch, and its placement (scooterSpots). Fixtures: the web's speed from
// rest with W held, after letting go and while braking with S (60 steps a second, flat ground), which the PIE test
// compares with the game's. A change to any of these bodies fails --check until the port is looked at again.
//   node tools/unreal-engine/scooter-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SCOOTER as S, SCOOTER_TUNING, BICYCLE, HOLD } from '../../src/config.js';
import { bicycleSpeed } from '../../src/bikemotion.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end = '\n}\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const scooters = read('src/scooters.js'), motion = read('src/scootermotion.js'), bike = read('src/bikemotion.js'), config = read('src/config.js'), main = read('src/main.js'), ghosts = read('src/ghosts.js');
const TRANSCRIBED = {
  buildScooters: hash(body(scooters, 'export function buildScooters(')),
  scooterGeometry: hash(body(scooters, 'export function scooterGeometry() {')),
  scooterSpots: hash(body(motion, 'export function scooterSpots(')),
  scooterProfile: hash(body(motion, 'export const scooterProfile', '\n')),
  bicycleSpeed: hash(body(bike, 'export function bicycleSpeed(')),
  SCOOTER: hash(body(config, 'export const SCOOTER = {', '\n};\n')),
  // #3040: the take-off, the jump's slow motion and chase camera, the speedometer and the frame that drives them
  scooterTakeoff: hash(body(motion, 'export const scooterTakeoff', '\n')),
  bicycleTakeoff: hash(body(bike, 'export function bicycleTakeoff(')),
  slowMoStep: hash(body(motion, 'export function slowMoStep(')),
  chaseCamera: hash(body(motion, 'export function chaseCamera(')),
  buildSpeedo: hash(body(scooters, 'function buildSpeedo() {')),
  scooterFrame: hash(body(main, 'function scooterFrame(dt) {')),
  scooterChase: hash(body(main, 'function scooterChase() {')),
  // the tuned profile and the hold-to-tune at the hatch with the screwdriver (#3040, part 3)
  hatchLocal: hash(body(scooters, 'export function hatchLocal() {')),
  tuneStep: hash(body(motion, 'export function tuneStep(')),
  Tuner: hash(body(scooters, 'export class Tuner {')),
  ScooterTuning: hash(read('src/scootertuning.js')), // #3473
  // #3040: another player standing on an e-scooter (ghosts.js poseScooter: the hands on the grips)
  poseScooter: hash(body(ghosts, '  poseScooter() {', '\n  }\n')),
  SCOOTER_GHOST: hash(body(config, 'export const SCOOTER_GHOST', '\n')),
};
const texts = { name: 'elsparkcykeln', verb: 'köra', unit: ' km/h', untuned: 'Max 20', tuned: 'Trimmad · max 90', tunedBlocked: 'Den här elsparkcykeln är redan trimmad' };
for (const key of Object.keys(texts)) if (!scooters.includes(`'${texts[key]}'`)) throw new Error(`src/scooters.js no longer says ${texts[key]}`);
// the hatch's prompt while tuning (main.js updateFocus: `… trimma elsparkcykeln · ${pct} %`), without the mouse button: in Unreal
// the left button uses the thing in the hand, so only E (the pad's X) holds the screwdriver to the hatch
const tunePrompt = { keyboard: 'Håll inne E för att trimma elsparkcykeln · ', pad: 'Håll inne X för att trimma elsparkcykeln · ' };
if (!main.includes('för att trimma elsparkcykeln · ${pct} %')) throw new Error('src/main.js no longer prompts the tuning');

// the web's speed (cm/s) on flat ground at 60 steps a second: W held from rest for 4 s, then released for 2 s;
// and from the top speed, S held (the brake) until stopped
const P = S.untuned, dt = 1 / 60, r1 = (v) => Math.round(v * 1000) / 10;
let v = 0; const pedalling = [], coasting = [], braking = [];
for (let i = 1; i <= 240; i++) { v = bicycleSpeed(v, 1, 0, false, dt, P); if (i % 30 === 0) pedalling.push([i / 60, r1(v)]); }
const top = v;
for (let i = 1; i <= 120; i++) { v = bicycleSpeed(v, 0, 0, false, dt, P); if (i % 30 === 0) coasting.push([i / 60, r1(v)]); }
v = top; let brakeSteps = 0, brakeDistance = 0;
while (v > 0 && brakeSteps < 600) { const was = v; v = bicycleSpeed(v, -1, 0, false, dt, P); brakeDistance += (was + v) / 2 * dt; brakeSteps++; }
braking.push([brakeSteps / 60, r1(brakeDistance)]);
// #3040: the tuned scooter (S.tuned): W held from rest until it no longer gains, at 60 steps a second
const T = S.tuned; let tv = 0; const tunedPedalling = [];
for (let i = 1; i <= 360; i++) { tv = bicycleSpeed(tv, 1, 0, false, dt, T); if (i % 60 === 0) tunedPedalling.push([i / 60, r1(tv)]); }
// the screwdriver's hatch (hatchLocal): on the front of the stem, in the scooter's frame (x forward, y up)
const G = S.grip, H = S.hatch, xf = BICYCLE.wheelFront - 0.02, b = [xf - 0.06, 0.17], d = [G.x - b[0], G.y - b[1]];
const hatch = { forwardCm: r1(b[0] + d[0] * ((H.y - b[1]) / d[1]) + 0.03), upCm: r1(H.y), aimCm: r1(H.aim), reachCm: r1(HOLD.reach) };
// #3040: another player's hands on the grips (ghosts.js poseScooter: at [s * grip.z, grip.y - deck, grip.x], pole [s, 0, -.5] in the
// figure's frame over the deck), in the figure's component space as gym-contract.json's hands (cm: X = the web's x, Y = its z,
// Z = its y over the feet; the elbow's pole beside the standing shoulder, SK_LundenLook's shoulder 20 cm out and 145 cm up)
const SHOULDER = [20, 0, 145];
const peerHands = Object.fromEntries([['left', 1], ['right', -1]].flatMap(([side, s]) => [
  [side, [s * S.grip.z, S.grip.x, S.grip.y - S.deck].map(r1)],
  [`pole${side === 'left' ? 'L' : 'R'}`, [s * (SHOULDER[0] + 100), -50, SHOULDER[2]]]]));
const contract = {
  formatVersion: 1, what: '#2703: the web e-scooter\'s speed profile, view and words for the Unreal port (the mount, hull and dismount: bicycle-contract.json)',
  transcribed: TRANSCRIBED,
  profile: { speedCm: r1(P.speed), reverseCm: r1(P.reverse), pedalCm: r1(P.motion.pedal), brakeCm: r1(P.motion.brake), capCm: r1(P.motion.maxSpeed),
    rollingCm: r1(P.motion.rolling), coastCm: r1(P.motion.coast), drag: P.motion.drag, kmh: Math.round(P.speed * 3.6) },
  view: { eyeCm: r1(S.eye), cameraBackCm: r1(S.cameraBack), pitchDeg: Math.round(S.pitch * 180 / Math.PI * 1000) / 1000 },
  // #3040: the scooter's own take-off terms (the rest of bicycleTakeoff is the bicycle's: bicycle-contract.json motion)
  launch: { launchSpeedCm: r1(P.motion.launchSpeed), maxLiftCm: r1(P.motion.maxLift) },
  // the slow motion of a big jump (slowMoStep) and its chase camera (chaseCamera, main.js scooterChase)
  jump: { minCm: r1(S.jump.min), slowmoCm: r1(S.jump.slowmo), scale: S.jump.scale, ease: S.jump.ease, maxCm: S.jump.maxCm },
  chase: { backCm: r1(S.chase.back), upCm: r1(S.chase.up), lookCm: r1(S.chase.look) },
  // the speedometer (buildSpeedo): bottom centre 16 px up, whole km/h, the line under it upper case
  speedo: { bottomPx: 16, valuePx: 30, unitPx: 14, linePx: 11, background: [10, 24, 22, .72], text: '#e9fff9', ring: [22, 168, 143, .8],
    untunedColor: '#9fe8d8', tunedColor: '#ffb199' },
  placement: { count: S.count, spacingCm: r1(S.spacing), stepCm: r1(S.step), area: S.area },
  fixtures: { pedalling, topCm: r1(top), coasting, braking: { seconds: braking[0][0], distanceCm: braking[0][1] }, tunedPedalling },
  // #3040: the tuned profile (S.tuned: Player.bikeStep takes its own travel step), the hold-to-tune (tuneStep, Tuner: `timeS` in
  // all with E held and the hatch aimed at, a click every `tinkerS`), the hatch and the tool that tunes (the screwdriver's carry id)
  tuned: { speedCm: r1(T.speed), reverseCm: r1(T.reverse), pedalCm: r1(T.motion.pedal), brakeCm: r1(T.motion.brake), capCm: r1(T.motion.maxSpeed),
    stepCm: r1(T.step), launchSpeedCm: r1(T.motion.launchSpeed), maxLiftCm: r1(T.motion.maxLift), kmh: Math.round(T.speed * 3.6) },
  tune: { timeS: S.tune.time, tinkerS: S.tune.tinker, stat: 'scooterTunes', tool: 'furn_screwdriver_l1007' },
  // #3473: how long a tuned scooter stays tuned after its last ride, and how often a ride says it goes on (src/scootertuning.js)
  keep: { seconds: SCOOTER_TUNING.ms / 1000, everyS: SCOOTER_TUNING.every / 1000 },
  hatch,
  peerHands,
  // (#3040: the screwdriver is an exported carry thing, export-scooters.js exportScrewdriver; the tunings are in build_stats.py)
  later: [],
  texts: { ...texts, tunePrompt },
};
const target = new URL('./scooter-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== text) {
    console.error('scooter-contract.json is stale: the web e-scooter changed; review the Unreal port, then run node tools/unreal-engine/scooter-contract.mjs');
    process.exit(1);
  }
  console.log('scooter-contract.json is current');
} else { fs.writeFileSync(target, text); console.log(`wrote ${target.pathname}`); }
