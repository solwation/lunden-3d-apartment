// Constants, placements and repeatable fixtures from the real web billiards (#2679): src/billiardphysics.js,
// src/billiardrules.js, src/billiardscore.js and src/billiards.js (local play). The Unreal controller
// (python/billiard_physics.py, billiard_rules.py, build_billiards.py) runs the same fixed-step game in table metres.
// `node tools/unreal-engine/billiard-contract.mjs [--check]` writes or checks billiard-contract.json.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { PLAYROOM as R } from '../../src/config.js';
import { BilliardPhysics } from '../../src/billiardphysics.js';
import { BilliardRules, MODE_NAMES } from '../../src/billiardrules.js';
import { billiardScore } from '../../src/billiardscore.js';
import { STEP, freshTable, simulateStroke, cleanDirection, restoreTable } from '../../src/billiardsync.js';
import { webToUnreal } from './coordinates.mjs';
import * as THREE from 'three';
import { handPose } from './export-hand.js';

const C = R.billiards, D = C.board, CL = R.clubhouse;
const hash = (input) => createHash('sha256').update(input).digest('hex');
export const SOURCES = ['src/config.js', 'src/billiardphysics.js', 'src/billiardrules.js', 'src/billiardscore.js', 'src/billiardsync.js',
  'src/billiards.js', 'src/playroomcues.js', 'src/playroomsound.js', 'src/hand.js', 'tools/unreal-engine/export-hand.js', 'tools/unreal-engine/coordinates.mjs', 'tools/unreal-engine/billiard-contract.mjs'];
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const cm = (v) => Math.round(v * 1e4) / 100;

// Table-local (tx along the length, tz across) -> web world; the table turns by C.yaw about y (src/billiards.js object).
const cx = R.x + C.x, cz = R.z + C.z, cos = Math.cos(C.yaw), sin = Math.sin(C.yaw);
const world = (tx, y, tz) => [cx + cos * tx + sin * tz, y, cz - sin * tx + cos * tz];
const unreal = (tx, y, tz) => webToUnreal(world(tx, y, tz)).map((v) => Math.round(v * 100) / 100);

// #2682: src/billiards.js NO_TEXT, the room's refusals as the board says them
const NO_TEXT = Function(`return ${/const NO_TEXT=(\{[^}]*\})/.exec(fs.readFileSync(new URL('../../src/billiards.js', import.meta.url), 'utf8'))[1]}`)();

/** #2682: the launcher's `pool` row (unreal/Launcher/SharedRoom.cs Snapshot) for a room table message. */
export function poolRow(stamp, k, by, d, w, e, seats) {
  const n = (v) => String(Number(v.toFixed(4))), bits = (mask) => Array.from({ length: 16 }, (_, id) => mask >> id & 1).join('');
  const text = e.s.replaceAll('%', '%25').replaceAll('\\', '%5C').replaceAll("'", '%27').replaceAll('"', '%22');
  return ['pool', stamp, k, by, n(d?.[0] ?? 0), n(d?.[1] ?? 0), n(w), e.q, e.m === 'eight' ? 1 : 0, e.t, e.g[0], e.g[1], e.o, e.w,
    bits(e.r), bits(e.a), e.p.join(','), text, seats[0] ?? '', seats[1] ?? ''].join('\t');
}

/** #2682: a table the room sends and another player's stroke on it, with the room's own end snapshot (simulateStroke). */
function sharedFixture() {
  const start = freshTable(C, 'eight', 5), d = cleanDirection([1, 0.02]), w = 0.9;
  const r = simulateStroke(C, start, d, w), end = { ...r.snap, q: 6 };
  // what billiards.js playStroke + update run locally before finishNow adopts `end`: mm missed (its `drift`)
  const physics = new BilliardPhysics(C), rules = new BilliardRules('eight');
  restoreTable(physics, rules, start);
  physics.shoot(d[0], d[1], w);
  for (let t = 0; t < C.strokeSeconds || physics.moving; t += STEP) physics.step(STEP);
  const drift = Math.max(...physics.balls.map((b, i) => b.active ? Math.hypot(b.x * 1000 - end.p[i * 2], b.z * 1000 - end.p[i * 2 + 1]) : 0));
  return { start, stroke: { by: 'peer-1', d, w, ms: r.ms }, end, driftMm: r6(drift),
    rows: { table: poolRow('1.1', 'T', '', null, 1, start, [null, null]), stroke: poolRow('1.2', 'S', 'peer-1', d, w, end, ['peer-1', null]),
      refusal: 'poolno\t1.3\tturn' } };
}

// #3000: the balls' look (src/billiards.js #1638 shader: the white caps of a stripe beyond `stripeY` x ballR, two numeral
// discs on +/-x of `spotRadius` sphere radii where |x| > `spotSide`, faded at the rim from 1 to `rimFade`), read from its source
const BILLIARDS_JS = fs.readFileSync(new URL('../../src/billiards.js', import.meta.url), 'utf8');
function ballLook() {
  const grab = (re, what) => { const m = re.exec(BILLIARDS_JS); if (!m) throw new Error('src/billiards.js ball shader changed: ' + what); return Number(m[1]); };
  return { stripeY: grab(/abs\(vBallP\.y\)>'\+String\(c\.ballR\*([\d.]+)\)/, 'stripe'), stripeWhite: grab(/diffuseColor\.rgb=vec3\(([\d.]+)\);/, 'cap colour'),
    spotSide: grab(/bn\.x\*side>([\d.]+)/, 'disc side'), rimFade: grab(/smoothstep\(1\.,([\d.]+),length\(q\)\)/, 'rim'),
    ink: [grab(/mix\(vec3\(([\d.]+)\),vec3\([\d.]+\),ink\)/, 'ink'), grab(/mix\(vec3\([\d.]+\),vec3\(([\d.]+)\),ink\)/, 'paper')],
    metalness: grab(/roughness:B\.roughness,metalness:([\d.]+)/, 'metalness'),
    ...Object.fromEntries(['roughness', 'spotRadius', 'atlasCell', 'fontScale', 'lampGloss', 'lampSharp'].map((k) => [k, C.ball[k]])) };
}

// #3000: the held cue (src/playroomcues.js BilliardCue heldPose: camera-local metres, three.js Euler XYZ; the cue's butt at
// its origin, the tip along +y). Unreal camera space: X ahead, Y right, Z up, in cm.
function heldCue() {
  const source = fs.readFileSync(new URL('../../src/playroomcues.js', import.meta.url), 'utf8');
  const m = /heldPose: \{\s*pos: new THREE\.Vector3\(([-\d., ]+)\),\s*rot: new THREE\.Euler\(-Math\.PI \/ 2 \+ ([\d.]+), ([-\d.]+), ([-\d.]+)\)/.exec(source);
  if (!m) throw new Error('src/playroomcues.js heldPose changed');
  const [x, y, z] = m[1].split(',').map(Number), a = -Math.PI / 2 + Number(m[2]), b = Number(m[3]), c = Number(m[4]);
  const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cc = Math.cos(c), sc = Math.sin(c);
  const tip = [-cb * sc, ca * cc - sa * sb * sc, sa * cc + ca * sb * sc]; // column y of Rx(a) Ry(b) Rz(c)
  // the model (buildCueGeometry): a tapered 8-sided shaft and a light tip, the tip a share of the length
  const g = /tipLen = cueLength \* ([\d.]+);[\s\S]*?CylinderGeometry\(([\d.]+), ([\d.]+), tipLen, (\d+)\)[\s\S]*?0x([0-9a-f]{6})\);[\s\S]*?CylinderGeometry\(([\d.]+), ([\d.]+), cueLength - tipLen, (\d+)\)[\s\S]*?0x([0-9a-f]{6})\);/.exec(source);
  if (!g) throw new Error('src/playroomcues.js buildCueGeometry changed');
  const mesh = { tipShare: Number(g[1]), tipRadiusCm: cm(Number(g[2])), shaftTipRadiusCm: cm(Number(g[6])), buttRadiusCm: cm(Number(g[7])),
    sides: Number(g[8]), tipColour: parseInt(g[5], 16), shaftColour: parseInt(g[9], 16) };
  // the arm round it: src/hand.js Hand.update for a held thing without `grip` (round the right edge of its box, low), as
  // export-hand.js handPose gives every carry item (#2619); the box is the shaft's
  const model = new THREE.Mesh(new THREE.CylinderGeometry(Number(g[6]), Number(g[7]), C.cueLength, mesh.sides).translate(0, C.cueLength / 2, 0));
  const hand = handPose({ model }, new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(a, b, c)));
  return { butt: [r6(-z * 100), r6(x * 100), r6(y * 100)], tip: [r6(-tip[2]), r6(tip[0]), r6(tip[1])], length: C.cueLength,
    hiddenWhileAimed: /if \(this\.held && this\.billiards\?\.cue\?\.visible\)/.test(source), mesh, hand };
}

// #3000: what the web's onSound reports for three physics fixtures, [kind, step, speed] at the fixed step
// (src/billiardphysics.js; src/playroomsound.js PlayroomSound.hit then throttles them and src/audio.js sfx.billiard sounds them)
function soundEvents(balls, steps) {
  const physics = new BilliardPhysics(C), events = [];
  physics.balls.forEach((b) => Object.assign(b, { active: false, vx: 0, vz: 0 }));
  for (const [id, x, z, vx, vz] of balls) Object.assign(physics.balls[id], { x, z, vx, vz, active: true });
  let step = 0;
  physics.onSound = (kind, x, z, speed) => events.push([kind, step, r6(speed)]);
  for (; step < steps; step++) physics.step(STEP);
  return events;
}

/** One stroke as the web's local table plays it (billiards.js strike + update, at the room's fixed STEP). */
function stroke(physics, rules, dir, power) {
  physics.onPocket = (id) => rules.notePocket(id);
  if (!physics.shoot(dir[0], dir[1], power)) throw new Error('the web refused a fixture stroke');
  rules.beginShot();
  let t = 0;
  while ((t < C.strokeSeconds || physics.moving) && t < 20) { physics.step(STEP); t += STEP; }
  const message = rules.endShot(physics.firstHit);
  const score = billiardScore(rules, physics.balls);
  return { message, firstHit: physics.firstHit, turn: rules.turn, groups: [...rules.groups], over: rules.over, winner: rules.winner,
    target: rules.target, total: score.total, players: score.players, active: physics.balls.map((b) => b.active), seconds: r6(t) };
}

/** Lay the table for a scripted stroke: listed balls at their spots, every other active object ball parked out of the way. */
export function place(physics, spots) {
  let k = 0;
  for (const b of physics.balls) {
    b.vx = b.vz = 0;
    if (spots[b.id]) { Object.assign(b, { x: spots[b.id][0], z: spots[b.id][1], active: true }); continue; }
    if (!b.active) continue;
    Object.assign(b, { x: -1.05 + 0.15 * k++, z: 0.45 });
  }
}

// A scripted 8-ball round (the PIE test plays it with real E presses): each row lays the table, then one stroke.
const SIDE = [[0, -0.40], [0, -0.10]];
export const ROUND = [
  { player: 0, spots: { 1: SIDE[0], 0: SIDE[1] }, dir: [0, -1], about: 'solid 1 into the side pocket: groups, keeps the turn' },
  { player: 0, spots: { 0: SIDE[1] }, dir: [1, 0], about: 'touches nothing: foul, turn passes' },
  { player: 1, spots: { 9: SIDE[0], 0: SIDE[1] }, dir: [0, -1], about: 'stripe 9: keeps the turn' },
  { player: 1, spots: { 8: SIDE[0], 0: SIDE[1] }, dir: [0, -1], about: 'the 8 too early: the round is over, Spelare 1 wins' },
];

function round(power) {
  const physics = new BilliardPhysics(C), rules = new BilliardRules('eight');
  return ROUND.map((row) => { place(physics, row.spots); return stroke(physics, rules, row.dir, power); });
}

function fixture(name, balls, steps) {
  const physics = new BilliardPhysics(C);
  physics.balls.forEach((b) => Object.assign(b, { active: false, vx: 0, vz: 0 }));
  for (const [id, x, z, vx, vz] of balls) Object.assign(physics.balls[id], { x, z, vx, vz, active: true });
  const pocketed = [];
  physics.onPocket = (id) => pocketed.push(id);
  for (let i = 0; i < steps; i++) physics.step(STEP);
  const state = (b) => ({ id: b.id, p: [r6(b.x), r6(b.z)], v: [r6(b.vx), r6(b.vz)], active: b.active });
  return { name, steps, start: balls.map(([id, x, z, vx, vz]) => ({ id, p: [x, z], v: [vx, vz] })),
    end: physics.balls.filter((b) => balls.some(([id]) => id === b.id)).map(state), pocketed, firstHit: physics.firstHit };
}

export function contract() {
  const base = new BilliardPhysics(C);
  const nominal = round(0.6);
  for (const power of [0.3, 0.45, 0.75, 0.9, 1]) { // the PIE test charges by time: the outcome must not depend on the exact power
    const other = round(power);
    other.forEach((s, i) => { if (s.message !== nominal[i].message) throw new Error(`Round stroke ${i} differs at power ${power}`); });
  }
  const last = nominal.at(-1);
  if (!last.over || last.winner !== 0) throw new Error('The scripted round must end with Spelare 1 winning');
  const physicsFixtures = [
    fixture('roll', [[0, -0.5, 0.1, 1.5, 0.3]], 60),
    fixture('cushion', [[0, 0.9, 0.05, 2.0, 0.4]], 120),
    fixture('pair', [[0, -0.3, 0, 2.0, 0], [1, 0, 0.012, 0, 0]], 90),
    fixture('pocket', [[1, 0, -0.45, 0, -1.2]], 60),
    fixture('corner', [[0, 1.0, 0.4, 1.4, 1.4]], 60),
  ];
  // The board's face and two buttons (src/billiards.js boardMatrix: wall-mounted on BILJARD's west wall, facing east).
  // just in front of the exported face box (export-clubhouse.js billiardBoardFace, 6 mm proud of the frame)
  const bx = -CL.side + CL.wall / 2 + D.wallGap + D.depth / 2 + 0.01, y = D.y;
  const face = webToUnreal([R.x + bx, y, R.z + C.z]);
  const button = (side) => webToUnreal([R.x + bx, y - D.height * D.buttonY, R.z + C.z - side * D.width / 4]);
  const CR = C.cueRack;
  return {
    formatVersion: 1,
    sources: Object.fromEntries(SOURCES.map((path) => [path, hash(fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))])),
    table: { centre: unreal(0, 0, 0), yawDeg: r6(C.yaw * 180 / Math.PI), heightCm: cm(C.height), railCm: cm(C.rail),
      // Unreal X = centre.X + tz*100, Unreal Y = centre.Y - tx*100 for this yaw (asserted by the Node test)
      axisX: unreal(1, 0, 0).map((v, i) => Math.round((v - unreal(0, 0, 0)[i]) * 100) / 100),
      axisZ: unreal(0, 0, 1).map((v, i) => Math.round((v - unreal(0, 0, 0)[i]) * 100) / 100) },
    constants: { length: C.length, width: C.width, ballR: C.ballR, pocketR: C.pocketR, friction: C.friction, bounce: C.bounce,
      cushionBounce: C.cushionBounce, stopSpeed: C.stopSpeed, strokeSpeed: C.strokeSpeed, minPower: C.minPower,
      step: STEP, substeps: Math.ceil(STEP / C.maxStep), h: STEP / Math.ceil(STEP / C.maxStep), maxFrame: 0.1,
      strokeSeconds: C.strokeSeconds, cueTravel: C.cueTravel, chargeSeconds: C.chargeSeconds, chargePull: C.chargePull,
      chargeGrace: C.chargeGrace, cueLength: C.cueLength, reach: 2.2 },
    rack: base.balls.map((b) => [r6(b.x), r6(b.z)]),
    // BilliardPhysics.respotCue's candidates in its order: the head spot, then the grid (each taken when free)
    respot: (() => { const r = C.ballR, out = [[r6(-C.length * 0.28), 0]];
      for (let x = -C.length / 2 + r * 3; x < C.length / 2 - r * 2; x += r * 3) for (let z = -C.width / 2 + r * 3; z < C.width / 2 - r * 2; z += r * 3) out.push([x, z]);
      return out; })(),
    pockets: base.pockets,
    colours: [0xf3f0e5, 0xe8b72b, 0x265bb6, 0xb92528, 0x643d83, 0xdf762a, 0x247046, 0x7e292e, 0x17191a],
    board: { face, ui: D.ui, size: [cm(D.width), cm(D.height)], buttons: { mode: button(-1), rack: button(1) },
      buttonSize: [cm(D.width / 2 - D.rim), cm(D.height * D.buttonHeight)] },
    cueRack: { center: webToUnreal([R.x + CR.x - 0.045, CR.y, R.z + CR.z]), size: [cm(0.09), cm(CR.w), cm(CR.h)] },
    texts: { modes: MODE_NAMES, noCue: 'Hämta en kö i stället först', over: 'Spelet är slut – ställ upp en ny omgång på tavlan',
      busy: 'Vänta tills bollarna ligger still', hand: 'Lägg ifrån dig det du håller först', empty: 'Kökstället är tomt', rack: 'Nya bollar uppställda',
      no: NO_TEXT, seat: 'Du är Spelare ' },
    physics: physicsFixtures,
    round: { placements: ROUND, nominalPower: 0.6, strokes: nominal },
    shared: sharedFixture(),
    look: ballLook(),
    held: heldCue(),
    sound: { ...R.sound, strokeSpeed: C.strokeSpeed,
      fixtures: { cushion: soundEvents([[0, 0.9, 0.05, 2.0, 0.4]], 120), pair: soundEvents([[0, -0.3, 0, 2.0, 0], [1, 0, 0.012, 0, 0]], 90),
        pocket: soundEvents([[1, 0, -0.45, 0, -1.2]], 60) } },
    // #3000: the HUD's power meter (index.html #cue-power, src/main.js updateCuePower) and the table's prompts (src/main.js)
    hud: { meter: 'Kraft', keys: 'E stöt · Esc avbryt', charge: 'Ladda stöt', stroke: 'Stöt ', percent: ' %' },
  };
}

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith('billiard-contract.mjs')) {
  const output = new URL('./billiard-contract.json', import.meta.url);
  const stored = fs.existsSync(output) ? fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') : '';
  const bytes = JSON.stringify(settleSources(contract(), stored, 'tools/unreal-engine/billiard-contract.mjs'), null, 1) + '\n';
  if (process.argv.includes('--check')) {
    if (stored !== bytes) throw new Error('Billiard contract is out of date: run node tools/unreal-engine/billiard-contract.mjs');
  } else fs.writeFileSync(output, bytes);
  console.log('billiard-contract: physics fixtures and a scripted 8-ball round from the real web game');
}
