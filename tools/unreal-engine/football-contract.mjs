// #2683: constants and repeatable fixtures from the real campus football (src/footballphysics.js advanceFootball and
// footballCommand, src/config.js FOOTBALL) for the Unreal port (python/football_air.py, tests/test_football_air.py).
// Everything is in the pitch's own frame in cm: u across (the export's pitch.side), v along (pitch.forward), h above the
// ground; Unreal world = pitch.centreCm + u * side + v * forward. Times are seconds from the fixture's start.
//   node tools/unreal-engine/football-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { FOOTBALL as C, HOLD } from '../../src/config.js';
import { advanceFootball, footballCommand, footballWorld, initialFootball } from '../../src/footballphysics.js';

const cm = (v) => Math.round(v * 100 * 1e9) / 1e9;
const hash = (input) => createHash('sha256').update(input).digest('hex');
const sources = Object.fromEntries(['src/config.js', 'src/footballphysics.js', 'src/footballmodel.js', 'src/footballlife.js', 'tools/unreal-engine/football-contract.mjs'].map((path) => [path,
  hash(fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))]));

const constants = {
  ballR: cm(C.ballR), width: cm(C.width), length: cm(C.length), runoff: cm(C.runoff), goalWidth: cm(C.goalWidth),
  goalHeight: cm(C.goalHeight), goalDepth: cm(C.goalDepth), postR: cm(C.postR), reserveSpacing: cm(C.reserveSpacing),
  gravity: cm(C.gravity), airDrag: cm(C.airDrag), friction: cm(C.friction), stopSpeed: cm(C.stopSpeed),
  ballBounce: C.ballBounce, postBounce: C.postBounce, kick: C.kick.map(cm), step: C.tickMs / 1000,
  goalReset: C.goalResetMs / 1000, outReset: C.outResetMs / 1000, headerReach: cm(C.headerReach),
  headerHeight: C.headerHeight.map(cm), headerSpeed: cm(C.headerSpeed), headerLift: cm(C.headerLift),
  headerEvery: .35, takeHeight: 70, maxLoft: .85, loftMin: .05, kickStart: 5, landSpeed: 120, landKeep: .88,
  restClimb: 10, crossbarFrom: .7, footAhead: cm(C.footAhead), reach: cm(C.reach),
  // the literal numbers of src/footballphysics.js: take only below 0.7 m, header every 350 ms, a header puts the ball
  // 0.45 m ahead of the head at least 1.4 m up; a loft over 0.05 starts 5 cm up; a landing faster than 1.2 m/s bounces and
  // keeps 0.88 of the roll; a resting ball has under 0.1 m/s of climb; the crossbar is tested from 0.7 of its height.
  headerAhead: 45, headerMinHeight: 140, loftSpeedShare: .35, loftLift: .85,
};

// A web player standing at (u, v) cm and facing (du, dv), for the header (src/footballphysics.js footballActor/headers)
function actor(at, dir, id = 'player') {
  if (!at) return () => null;
  const [x, z] = footballWorld(C, at[0] / 100, at[1] / 100), r = C.yaw + Math.atan2(-dir[0], -dir[1]);
  const a = { id, p: [x, 2.9, z], r, at: 0 }, fn = () => a;
  fn.all = () => [a];
  return fn;
}

const ballOut = (b) => ({ p: b.p.map(cm), vel: b.vel.map(cm), h: cm(b.h ?? 0), vy: cm(b.vy ?? 0), reset: b.reset ? b.reset / 1000 : 0,
  headerAt: b.headerAt ? b.headerAt / 1000 : 0 });

/** balls: [{ p:[u,v], vel:[du,dv], h, vy }] in metres; runs `seconds` of fixed ticks from t = 0. */
function fixture(name, balls, seconds, { player = null, dir = [0, 1], checkpoints = [] } = {}) {
  const s = initialFootball(C, 'contract', 0);
  balls.forEach((b, i) => Object.assign(s.balls[i], { p: [...b.p], vel: [...(b.vel ?? [0, 0])], h: b.h ?? 0, vy: b.vy ?? 0 }));
  const start = s.balls.map(ballOut), actors = actor(player && player.map((v) => v * 100), dir), points = [];
  for (const t of [...checkpoints, seconds]) {
    advanceFootball(C, s, Math.round(t * 1000), actors);
    points.push({ t, balls: s.balls.map(ballOut), score: [...s.score] });
  }
  return { name, seconds, player: player && { at: player.map(cm), dir }, start, points };
}

/** A kick from footballCommand: the player at (u, v) m facing `dir` with `loft` (the view's upward share). */
function kickFrom(at, dir, power, loft, ballAt = null) {
  const s = initialFootball(C, 'contract', 0), a = actor(at.map((v) => v * 100), dir)();
  s.balls[0].p = ballAt ?? [at[0], at[1]];
  if (!footballCommand(C, s, a, 0, 'take')) throw new Error('take failed');
  if (!footballCommand(C, s, a, 0, 'kick', { direction: dir, power, l: loft })) throw new Error('kick failed');
  return s.balls[0];
}

function kickFixture(name, at, dir, power, loft, seconds, checkpoints) {
  const b = kickFrom(at, dir, power, loft);
  const f = fixture(name, [{ p: b.p, vel: b.vel, h: b.h, vy: b.vy }], seconds, { checkpoints });
  return { ...f, kick: { at: at.map(cm), dir, power, loft } };
}

const kicks = [[1, 0], [1, .2], [0, .5], [1, .85]].map(([power, loft]) => {
  const dir = [.6, .8], b = kickFrom([0, 0], dir, power, loft);
  return { dir, power, loft, vel: b.vel.map(cm), h: cm(b.h), vy: cm(b.vy) };
});

const L = C.length / 2;
const physics = [
  fixture('ground-roll', [{ p: [-1.5, 0], vel: [0, 5] }], 3, { checkpoints: [.5, 1.5] }),
  fixture('two-balls', [{ p: [0, -2], vel: [0, 6] }, { p: [.05, 0] }], 2, { checkpoints: [.25, .4, 1] }),
  fixture('two-balls-angled', [{ p: [-1, -1], vel: [4, 4] }, { p: [0, 0], vel: [-1, 0] }], 1.5, { checkpoints: [.3, .6] }),
  kickFixture('lofted-under-bar', [0, L - 9], [0, 1], 1, .3, 2, [.3, .6]),
  kickFixture('lofted-over-bar', [0, L - 9], [0, 1], 1, .6, 3, [.5, 1, 1.5]),
  fixture('crossbar', [{ p: [0, L - 1.2], vel: [0, 6], h: 1.95, vy: 0 }], 1, { checkpoints: [.15, .3] }),
  fixture('post', [{ p: [C.goalWidth / 2 - .3, L - 3], vel: [1.4, 10] }], 1, { checkpoints: [.2, .35] }),
  fixture('header', [{ p: [0, 2], vel: [0, -4], h: 1.6, vy: 1 }], 1.5, { player: [0, 1], dir: [.6, .8], checkpoints: [.2, .4, .8] }),
  fixture('header-too-high', [{ p: [0, 2], vel: [0, -4], h: 2.6, vy: 1 }], 1, { player: [0, 1], dir: [.6, .8], checkpoints: [.3] }),
  fixture('bounce', [{ p: [3, 0], vel: [2, 0], h: 2, vy: 0 }], 2.5, { checkpoints: [.6, 1.2] }),
];

// the acceptance cases must really happen in the web's own physics
const find = (n) => physics.find((f) => f.name === n), last = (f) => f.points.at(-1);
if (last(find('lofted-under-bar')).score.join() !== '0,1') throw new Error('the lofted shot under the bar must be a goal');
if (last(find('lofted-over-bar')).score.join() !== '0,0' || !find('lofted-over-bar').points.some((p) => p.balls[0].reset)) throw new Error('the shot over the bar must go out without a goal');
if (!find('lofted-over-bar').points.some((p, i) => i < 2 && p.balls[0].h > constants.goalHeight)) throw new Error('the shot over the bar must be above it');
if (!find('crossbar').points.some((p) => p.balls[0].vel[1] < 0) || last(find('crossbar')).score.join() !== '0,0') throw new Error('the crossbar fixture must hit the bar');
if (!find('header').points.some((p) => p.balls[0].headerAt)) throw new Error('the header fixture must head the ball');
if (find('header-too-high').points.some((p) => p.balls[0].headerAt)) throw new Error('a ball over the head must not be headed');
{ if (!find('two-balls').points.some((p) => p.balls[1].vel[1] > 100)) throw new Error('the two balls must collide'); }

// The drinking fountain beside the pitch (src/footballmodel.js, src/footballlife.js): its spot (u, v), the invisible pick
// box (base x base x height), the stream's curve from the tap down to the bowl as 11 points [u, v, h], and the sip.
const F = C.fountain, [fu, fv] = F.at;
const bezier = [[fu, fv, F.height], [fu - .10, fv, F.height + F.streamRise], [fu - .18, fv, F.height * .85]];
const fountain = { at: [cm(fu), cm(fv)], base: cm(F.base), height: cm(F.height), reach: cm(HOLD.reach),
  stream: Array.from({ length: 11 }, (_, i) => { const t = i / 10, w = [(1 - t) ** 2, 2 * t * (1 - t), t ** 2];
    return [0, 1, 2].map((k) => cm(w.reduce((sum, x, j) => sum + x * bezier[j][k], 0))); }),
  streamRadius: cm(F.streamR), colour: C.colors.water, opacity: .75, drinkSeconds: F.drinkSeconds, every: F.everyMs / 1000 };

const contract = { formatVersion: 1, sources, frame: 'pitch-local cm: u = pitch.side, v = pitch.forward, h up; seconds',
  homes: [[-cm(C.reserveSpacing), 0], [cm(C.reserveSpacing), 0]], constants, fountain, kicks, physics };
const file = new URL('./football-contract.json', import.meta.url);
const stored = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/football-contract.mjs'), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) throw new Error('football-contract.json is stale: run node tools/unreal-engine/football-contract.mjs');
  console.log(`football-contract: current, ${physics.length} fixtures and ${kicks.length} kicks from the real web game`);
} else {
  fs.writeFileSync(file, text);
  console.log(`football-contract: ${physics.length} fixtures and ${kicks.length} kicks from the real web game`);
}
