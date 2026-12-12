// #2703: the rental e-scooters' riding rules from the real web code, for the Unreal port (python/build_scooters.py,
// tests/test_scooters.py). The scooter rides through the bicycle's Player path (mount, hull, ground support, dismount:
// bicycle-contract.mjs) with its own speed profile (src/scootermotion.js scooterProfile: SCOOTER.untuned; bikemotion.js
// bicycleSpeed), its standing rider's eye and pitch, and its placement (scooterSpots). Fixtures: the web's speed from
// rest with W held, after letting go and while braking with S (60 steps a second, flat ground), which the PIE test
// compares with the game's. A change to any of these bodies fails --check until the port is looked at again.
//   node tools/unreal-engine/scooter-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SCOOTER as S } from '../../src/config.js';
import { bicycleSpeed } from '../../src/bikemotion.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end = '\n}\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const scooters = read('src/scooters.js'), motion = read('src/scootermotion.js'), bike = read('src/bikemotion.js'), config = read('src/config.js');
const TRANSCRIBED = {
  buildScooters: hash(body(scooters, 'export function buildScooters(')),
  scooterGeometry: hash(body(scooters, 'export function scooterGeometry() {')),
  scooterSpots: hash(body(motion, 'export function scooterSpots(')),
  scooterProfile: hash(body(motion, 'export const scooterProfile', '\n')),
  bicycleSpeed: hash(body(bike, 'export function bicycleSpeed(')),
  SCOOTER: hash(body(config, 'export const SCOOTER = {', '\n};\n')),
};
const texts = { name: 'elsparkcykeln', verb: 'köra' };
for (const key of Object.keys(texts)) if (!scooters.includes(`'${texts[key]}'`)) throw new Error(`src/scooters.js no longer says ${texts[key]}`);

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
const contract = {
  formatVersion: 1, what: '#2703: the web e-scooter\'s speed profile, view and words for the Unreal port (the mount, hull and dismount: bicycle-contract.json)',
  transcribed: TRANSCRIBED,
  profile: { speedCm: r1(P.speed), reverseCm: r1(P.reverse), pedalCm: r1(P.motion.pedal), brakeCm: r1(P.motion.brake), capCm: r1(P.motion.maxSpeed),
    rollingCm: r1(P.motion.rolling), coastCm: r1(P.motion.coast), drag: P.motion.drag, kmh: Math.round(P.speed * 3.6) },
  view: { eyeCm: r1(S.eye), cameraBackCm: r1(S.cameraBack), pitchDeg: Math.round(S.pitch * 180 / Math.PI * 1000) / 1000 },
  placement: { count: S.count, spacingCm: r1(S.spacing), stepCm: r1(S.step), area: S.area },
  fixtures: { pedalling, topCm: r1(top), coasting, braking: { seconds: braking[0][0], distanceCm: braking[0][1] } },
  later: ['tuned profile and the screwdriver at the hatch (SCOOTER.tuned, Tuner)', 'jump slow motion and chase camera', 'speedometer', 'other players\' scooters'],
  texts,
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
