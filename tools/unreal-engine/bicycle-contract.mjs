// #2702: the parked bicycles' riding rules from the real web code, for the Unreal port (python/build_yard_bicycle.py,
// yard_bicycle_ride.py, tests/test_bicycles.py). Which bicycles can be ridden (the yard racks, the courtyard rack and
// the bike rooms' rows; src/streetlife.js, src/courtyard.js, src/garage.js), mounting (Player.mountBicycle: within
// mountReach, out of the rack backwards up to `extract`), what a held thing does (holdable.js stowBicycleHand /
// restoreBicycleHand: it leaves the hand while riding and comes back after a safe dismount), the ground contact
// (Player.bikeSupport: both wheels on the ground, the frame pitched between them up to maxTilt, a rise of maxRise and a
// drop of maxDrop per step), the safe dismount (Player.bikeStanding: BICYCLE.stand either side, standDrop; else
// Player.bicycleSavePlace: back where the rider stood to mount, if that is still clear and on its ground) and where a
// bike stays (where it was left; a storage cage's bike goes back to its cage, restoreOnDismount). A change to any of
// these bodies fails --check until the port is looked at again.
//   node tools/unreal-engine/bicycle-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { BICYCLE as B, BIKE_RIDE as R, GARAGE as G, REST, RIDE_CRASH, SOUNDS } from '../../src/config.js';
import { bikeGrip, bikeSeat } from '../../src/bikeride.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end = '\n  }\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const player = read('src/player.js'), holdable = read('src/holdable.js'), config = read('src/config.js'), garage = read('src/garage.js');
const motion = read('src/bikemotion.js'), bikeride = read('src/bikeride.js');
const TRANSCRIBED = {
  mountBicycle: hash(body(player, '  mountBicycle(bike) {')),
  dismountBicycle: hash(body(player, '  dismountBicycle() {')),
  bikeStanding: hash(body(player, '  bikeStanding() {')),
  bicycleSavePlace: hash(body(player, '  bicycleSavePlace() {')),
  bikeSupport: hash(body(player, '  bikeSupport(p, yaw) {')),
  stowBicycleHand: hash(body(holdable, 'export function stowBicycleHand() {', '\n}\n')),
  restoreBicycleHand: hash(body(holdable, 'export function restoreBicycleHand() {', '\n}\n')),
  BICYCLE: hash(body(config, 'export const BICYCLE = {', '\n};\n')),
  rideableRows: hash(body(garage, '    const rideableRows = new Set(', '\n')),
  garageRestore: hash(body(garage, '        restore() {', '\n        },\n')),
  // #3033: the ride's speed on a slope and in the air, the take-off off a crest, the turning wheels / crank / pedals
  bicycleSpeed: hash(body(motion, 'export function bicycleSpeed(', '\n}\n')),
  bicycleTakeoff: hash(body(motion, 'export function bicycleTakeoff(', '\n}\n')),
  stepBikeRide: hash(body(bikeride, 'export function stepBikeRide(', '\n}\n')),
  bikeVertexParts: hash(body(bikeride, 'const HUB_R = ', '\n}\n')),
  bikeVertexAt: hash(body(bikeride, 'export function bikeVertexAt(', '\n}\n')),
  BIKE_RIDE: hash(body(config, 'export const BIKE_RIDE = {', '\n};\n')),
  // #3045: another player's bicycle (ghosts.js poseBike) and the bell (main.js ringBell, audio.js bell)
  poseBike: hash(body(read('src/ghosts.js'), '  poseBike(dt, speed, turn = 0, vy = 0) {')),
  bikeGrip: hash(body(bikeride, 'export function bikeGrip(', '\n}\n')),
  ringBell: hash(body(read('src/main.js'), 'function ringBell() {', '\n}\n')),
  bell: hash(body(read('src/audio.js'), '  bell(pos, gain = 1) {', '\n  },\n')),
  // #3486: ridden into a wall (python/ride_crash.py)
  bikeCrash: hash(body(player, '  bikeCrash(speed, yaw) {')),
  ridecrash: hash(read('src/ridecrash.js')),
  crashStep: hash(body(read('src/main.js'), 'function crashStep(dt) {', '\n}\n')),
};
// the words (main.js use / standUp)
const texts = { ride: 'cykla', noStand: 'Här finns ingen säker plats att kliva av.', name: 'Cykeln' };
for (const [key, file] of [['ride', 'src/garage.js'], ['noStand', 'src/main.js'], ['name', 'src/garage.js']])
  if (!read(file).includes(texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(texts[key])}`);
const cm = (m) => Math.round(m * 1000) / 10;
// #3045: the hands of another player's cyclist on the grips of the unturned handlebar (ghosts.js poseBike: bikeGrip(side, steer),
// the figure's frame x left, y up from the ground, z forward), in the figure's component space as scooter-contract.json's
// peerHands (cm: X = the web's x, Y = its z, Z = its y over the figure's lifted feet, BP_LundenPeer's RideLift = the seated
// hips' rise to the saddle). The elbow poles beside and behind the seated shoulder are a *guess* (the web's pole [s, 0, -0.5]).
const peerLiftCm = cm(bikeSeat(0).hip[0] - REST.avatarSeat);
const peerHands = Object.fromEntries([['left', 1], ['right', -1]].flatMap(([side, s]) => {
  const [x, y, z] = bikeGrip(s, 0);
  return [[side, [cm(x), cm(z), cm(y - peerLiftCm / 100)]], [`pole${side === 'left' ? 'L' : 'R'}`, [s * 120, -50, 110]]];
}));
const contract = {
  formatVersion: 1, what: '#2702: the web bicycles\' mount, held-item, ground-contact and dismount rules for the Unreal port',
  transcribed: TRANSCRIBED,
  rideable: { areas: ['yard', 'courtyard', 'garage'], garageRows: G.rideableBikeRows, later: ['storage'] },
  mount: { reachCm: cm(B.mountReach), extractCm: cm(B.extract), extractStepCm: cm(B.extractStep), heldItem: 'stowed while riding, restored after a safe dismount' },
  ground: { wheelRearCm: cm(B.wheelRear), wheelFrontCm: cm(B.wheelFront), wheelRadiusCm: cm(B.wheelRadius), maxTiltDeg: Math.round(B.maxTilt * 180 / Math.PI * 1000) / 1000,
    maxRiseCm: cm(B.maxRise), maxDropCm: cm(B.maxDrop), launchSpeedCm: cm(B.motion.launchSpeed), minLiftCm: cm(B.motion.minLift) },
  // #3033 (bikemotion.js bicycleSpeed / bicycleTakeoff, Player.bikeStep): metres as cm
  motion: { gravityCm: cm(B.motion.gravity), stillCm: cm(B.motion.still), airDrag: B.motion.airDrag, launchSpeedCm: cm(B.motion.launchSpeed),
    minLiftCm: cm(B.motion.minLift), maxLiftCm: cm(B.motion.maxLift), contactGapCm: B.motion.contactGap * 100, airPitch: B.motion.airPitch, stepCm: cm(B.step) },
  // #3033 (bikeride.js stepBikeRide; the hubs, crank and pedal centres of bikeVertexParts / bikeVertexAt, transcribed in bicycle_parts.py)
  turn: { wheelRadiusCm: cm(R.wheelRadius), gear: R.gear, crankEase: R.crankEase, freewheelDecel: R.freewheelDecel, freewheelSlope: R.freewheelSlope,
    accelTau: R.accelTau, slopeTau: R.slopeTau, pitchMax: R.pitchMax,
    // #3045: the lean into a curve (v * yawRate / g, times leanGain, up to leanMax; the yaw rate eased over yawTau)
    yawTau: R.yawTau, leanMax: R.leanMax, leanGain: R.leanGain, leanEase: R.leanEase,
    // #3226: the own bike's steered fork, front wheel and handlebar (atan(wheelbase * yawRate / max(1.5, v)) up to steerMax,
    // eased by steerEase, about the vertical axis at steerPivotX; the pieces wholly forward of steerX turn with it)
    steerMax: R.steerMax, steerEase: R.steerEase, wheelbaseCm: cm(R.wheelbase), steerPivotXCm: cm(R.steerPivotX), steerXCm: 28 },
  // #3045: another player's bicycle (ghosts.js poseBike) and the bell (#1302: B while riding, at most one every `every` s,
  // heard by the players within `rangeCm` with a squared fade, audio.js bell)
  peer: { hands: peerHands, liftCm: peerLiftCm },
  bell: { key: SOUNDS.bellKey.replace('Key', ''), every: SOUNDS.every, rangeCm: cm(SOUNDS.range.bell), gain: SOUNDS.gain.bell },
  dismount: { standCm: B.stand.map(cm), standDropCm: cm(B.standDrop),
    fallback: 'where the rider stood to mount, if still clear and on its ground (bicycleSavePlace: riding.lastStanding)', stays: 'where it was left (a storage cage\'s bike: back in its cage)' },
  view: { eyeCm: cm(B.eye), cameraBackCm: cm(B.cameraBack), pitchDeg: Math.round(B.pitch * 180 / Math.PI * 1000) / 1000 },
  crash: RIDE_CRASH, // #3486 (src/ridecrash.js, #3474): metres, seconds and radians as in src/config.js
  texts,
};
const target = new URL('./bicycle-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== text) {
    console.error('bicycle-contract.json is stale: the web bicycle changed; review the Unreal port, then run node tools/unreal-engine/bicycle-contract.mjs');
    process.exit(1);
  }
  console.log('bicycle-contract.json is current');
} else { fs.writeFileSync(target, text); console.log(`wrote ${target.pathname}`); }
