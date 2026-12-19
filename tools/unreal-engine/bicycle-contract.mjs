// #2702: the parked bicycles' riding rules from the real web code, for the Unreal port (python/build_yard_bicycle.py,
// yard_bicycle_ride.py, tests/test_bicycles.py). Which bicycles can be ridden (the yard racks, the courtyard rack and
// the bike rooms' rows; src/streetlife.js, src/courtyard.js, src/garage.js), mounting (Player.mountBicycle: within
// mountReach, out of the rack backwards up to `extract`), what a held thing does (holdable.js stowBicycleHand /
// restoreBicycleHand: it leaves the hand while riding and comes back after a safe dismount), the ground contact
// (Player.bikeSupport: both wheels on the ground, the frame pitched between them up to maxTilt, a rise of maxRise and a
// drop of maxDrop per step), the safe dismount (Player.bikeStanding: BICYCLE.stand either side, standDrop) and where a
// bike stays (where it was left; a storage cage's bike goes back to its cage, restoreOnDismount). A change to any of
// these bodies fails --check until the port is looked at again.
//   node tools/unreal-engine/bicycle-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { BICYCLE as B, BIKE_RIDE as R, GARAGE as G } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end = '\n  }\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const player = read('src/player.js'), holdable = read('src/holdable.js'), config = read('src/config.js'), garage = read('src/garage.js');
const motion = read('src/bikemotion.js'), bikeride = read('src/bikeride.js');
const TRANSCRIBED = {
  mountBicycle: hash(body(player, '  mountBicycle(bike) {')),
  dismountBicycle: hash(body(player, '  dismountBicycle() {')),
  bikeStanding: hash(body(player, '  bikeStanding() {')),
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
};
// the words (main.js use / standUp)
const texts = { ride: 'cykla', noStand: 'Här finns ingen säker plats att kliva av.', name: 'Cykeln' };
for (const [key, file] of [['ride', 'src/garage.js'], ['noStand', 'src/main.js'], ['name', 'src/garage.js']])
  if (!read(file).includes(texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(texts[key])}`);
const cm = (m) => Math.round(m * 1000) / 10;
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
    accelTau: R.accelTau, slopeTau: R.slopeTau, pitchMax: R.pitchMax },
  dismount: { standCm: B.stand.map(cm), standDropCm: cm(B.standDrop), stays: 'where it was left (a storage cage\'s bike: back in its cage)' },
  view: { eyeCm: cm(B.eye), cameraBackCm: cm(B.cameraBack), pitchDeg: Math.round(B.pitch * 180 / Math.PI * 1000) / 1000 },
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
