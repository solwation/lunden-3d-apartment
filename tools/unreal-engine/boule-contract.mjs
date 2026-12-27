// Constants and repeatable fixtures from the real courtyard game (#2350).
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { BOULE, COURTYARD, HOLD, PLAYROOM } from '../../src/config.js';
import { BouleRules } from '../../src/boulerules.js';
import { BoulePhysics } from '../../src/boulephysics.js';
import { circle, freshBoule, playBoule } from '../../src/boulesync.js';
import { planToUnreal, rectToUnreal } from './coordinates.mjs';

const court = COURTYARD.boule;
const ref = (x, y) => [circle.x + x, circle.z + y];
const cm = value => value * 100;
const position = (x, y) => planToUnreal(x, y, BOULE.surface);
const hash = input => createHash('sha256').update(input).digest('hex');
const sources = Object.fromEntries(['src/config.js', 'src/boule.js', 'src/boulerules.js', 'src/boulephysics.js', 'src/boulesync.js',
  'src/bouleclient.js', 'tools/unreal-engine/coordinates.mjs', 'tools/unreal-engine/boule-contract.mjs'].map(path => [path,
  hash(fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))]));

const { balls, target, friction, bounce, edgeBounce, stopSpeed, scatter, flight, flightPerM, arc, sync, desk } = BOULE;
const constants = { balls, target, friction: cm(friction), bounce, edgeBounce, stopSpeed: cm(stopSpeed), scatter,
  flight, flightPerCm: flightPerM / 100, arc, step: BOULE.maxStep, maxFrame: .1, maxSeconds: sync.maxSeconds,
  ballRadius: cm(BOULE.ballR), jackRadius: cm(BOULE.jackR), ballMass: BOULE.ballMass, jackMass: BOULE.jackMass,
  edge: cm(BOULE.edge), circleReach: cm(BOULE.circle.reach), jackMin: cm(BOULE.jackMin), jackMax: cm(BOULE.jackMax),
  roll: cm(BOULE.roll), minLand: cm(BOULE.minLand), reach: cm(BOULE.reach), tieTolerance: .01 };

function rollFixture(name, balls, steps) {
  const sim = new BoulePhysics({ ...BOULE, court });
  for (const [id, x, y, vx, vy] of balls) sim.land(sim.objects[id], ...ref(x, y), vx, vy);
  for (let i = 0; i < steps; i++) sim.step(1 / 120);
  const coordinates = rows => rows.map(([id, x, y, vx, vy]) => ({ id, position: position(x, y), velocity: [cm(vx), cm(vy), 0] }));
  return { name, steps: steps * 2, start: coordinates(balls.map(([id, x, y, vx, vy]) => [id, ...ref(x, y), vx, vy])),
    end: coordinates(sim.objects.filter(o => o.active).map(o => [o.id, o.x, o.z, o.vx, o.vz])) };
}

const physics = [rollFixture('gravel', [[1, 0, 3, 0, 1.2]], 120),
  rollFixture('boule-to-boule', [[1, 0, 3, 0, 2], [2, 0, 3.5, 0, 0]], 240),
  rollFixture('boule-to-jack', [[0, 0, 3.4, 0, 0], [1, 0, 3, 0, 1.5]], 240),
  rollFixture('edge', [[1, 1.47, 3, 3, 0]], 20)];

let state = freshBoule();
const end = [[0, 2], [0, 5.5], [-.65, 5.6], [.75, 3], [1.01, 7.4], [-.94, 2.7], [-.85, 5.8], [.45, 5.6]].map(([x, y], i) => {
  const aim = ref(x, y);
  const played = playBoule(state, { k: 't', aim }, i + 1);
  if (!played.end) throw new Error(`Web fixture ${i} failed: ${played.error}`);
  state = played.end;
  const { phase, turn, left, scores, last } = state.rules;
  return { aim: position(...aim), phase, turn, left, scores, last };
});
if (state.rules.phase !== 'done' || state.rules.scores.join() !== '3,0') throw new Error('Boule fixture must play and score one full end');

// #2680: the lectern's two buttons (src/boule.js: "Ny omgång" left, "Nytt parti" right in the board's bottom strip, used
// within HOLD.reach) and what each does to the real web rules: a new round keeps the score (and the round number until
// the round is scored), a new game resets everything; neither changes a finished game's round.
const boardSource = fs.readFileSync(new URL('../../src/boule.js', import.meta.url), 'utf8');
const labels = boardSource.match(/\['(Ny omgång)', '(Nytt parti)'\]\.forEach/);
if (!labels) throw new Error('src/boule.js no longer draws the two lectern buttons');
const rulesState = r => ({ phase: r.phase, turn: r.turn, left: [...r.left], scores: [...r.scores], mene: r.mene, over: r.over });
const controls = (() => {
  const cases = [];
  const r = new BouleRules(balls, target);
  r.jackThrown(true); r.ballThrown([{ team: 0, d: 1 }]);
  cases.push({ name: 'new round with balls out', before: rulesState(r), action: 'round', after: rulesState((r.restartMene(), r)) });
  r.jackThrown(true); for (let i = 0; i < 2 * balls; i++) r.ballThrown([{ team: 0, d: .2 }, { team: 1, d: .9 }]);
  cases.push({ name: 'new round after a scored round', before: rulesState(r), action: 'round', after: rulesState((r.restartMene(), r)) });
  r.jackThrown(true); r.ballThrown([{ team: 0, d: 1 }]);
  cases.push({ name: 'new game with balls out', before: rulesState(r), action: 'game', after: rulesState((r.reset(), r)) });
  r.scores = [target - 1, 0]; r.jackThrown(true); for (let i = 0; i < 2 * balls; i++) r.ballThrown([{ team: 0, d: .2 }, { team: 1, d: .9 }]);
  cases.push({ name: 'new round after the game is won', before: rulesState(r), action: 'round', after: rulesState((r.restartMene(), r)) });
  return cases;
})();
const lectern = { labels: [labels[1], labels[2]], boardCm: desk.board.map(cm), buttonY: desk.buttonY, buttonH: desk.buttonH,
  faceCm: cm(0.022), reach: cm(HOLD.reach), cases: controls };

// The web's words and impact sound (src/boule.js, src/bouleclient.js; sfx.billiard with strength speed / 2 m/s).
const clientSource = fs.readFileSync(new URL('../../src/bouleclient.js', import.meta.url), 'utf8');
const said = (source, text) => { if (!source.includes(`'${text}'`)) throw new Error(`The web no longer says "${text}"`); return text; };
const texts = { busy: said(boardSource, 'Vänta tills klotet ligger still'),
  over: said(boardSource, 'Partiet är slut – välj Nytt parti på pulpeten'),
  circle: said(boardSource, 'Ställ dig i kastringen vid banans norra ände'),
  waiting: said(clientSource, 'Väntar på gemensamma banan…') };
if (!boardSource.includes("sfx.billiard?.(this.soundPoint.set(x, Y + B.ballR, z), kind === 'edge' ? 'rail' : 'ball', speed / 2)")
  || !boardSource.includes("this.physics.onHit?.('edge', f.to.x, f.to.z, 1)")) throw new Error('src/boule.js impact sounds changed');
const sound = { impactGain: PLAYROOM.sound.impactGain, minGain: PLAYROOM.sound.minGain, fullSpeed: cm(2), landingSpeed: cm(1),
  interestMargin: cm(2) };

const contract = { formatVersion: 1, texts, sound, sources, court: rectToUnreal(court), circle: position(circle.x, circle.z),
  desk: planToUnreal(desk.x, desk.z, desk.h), deskTiltDeg: desk.tilt * (180 / Math.PI), lectern, constants, physics, end };
const output = new URL('./boule-contract.json', import.meta.url);
const stored = fs.existsSync(output) ? fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') : '';
const bytes = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/boule-contract.mjs'), null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== bytes) throw new Error('Boule contract is out of date');
} else fs.writeFileSync(output, bytes);
console.log(`boule-contract: ${physics.length} physics fixtures and ${end.length} throws from the real web game`);
