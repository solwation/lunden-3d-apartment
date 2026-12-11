// #2682: a web player at the shared clubhouse billiard table, built from the web's own table code (src/billiardsync.js,
// src/billiardphysics.js, src/billiardrules.js, src/billiardscore.js), for unreal/Launcher.Tests/SharedBilliardsTests.cs.
//   node tools/unreal-engine/tests/billiard-web-client.mjs <port> <name> <x> <z>
// It joins the local Worker's /players room standing at web (x, 0, z) and follows the table as src/billiards.js onNet does:
// a 'T' is adopted; an 'S' whose end snapshot is the next one (q = seq + 1) is played with the same fixed-step physics and
// then the room's end snapshot is adopted, reporting how far (mm) the local run missed it. Every table message, refusal
// and the state after it goes to stdout as one JSON line. Commands arrive as JSON lines on stdin:
//   {"do":"stroke","d":[dx,dz],"w":power}  {"do":"mode"}  {"do":"rack"}
//   {"do":"plan","goal":"sink"|"nohit"|"eight"}  -> {"ev":"plan","d":[dx,dz],"w":power} found with the room's simulateStroke
//   {"do":"quit"}
import readline from 'node:readline';
import { PLAYROOM } from '../../../src/config.js';
import { BilliardPhysics } from '../../../src/billiardphysics.js';
import { BilliardRules } from '../../../src/billiardrules.js';
import { billiardScore } from '../../../src/billiardscore.js';
import { STEP, MAX_STROKE_S, restoreTable, validSnapshot, simulateStroke } from '../../../src/billiardsync.js';

const [port, name, x, z] = process.argv.slice(2);
const c = PLAYROOM.billiards;
const physics = new BilliardPhysics(c), rules = new BilliardRules('free');
let seq = 0, snap = null, seats = [null, null], id = '';
const out = (m) => process.stdout.write(JSON.stringify(m) + '\n');
const state = () => {
  const s = billiardScore(rules, physics.balls);
  return { q: seq, snap, seats, turn: rules.turn, over: rules.over, winner: rules.winner, groups: rules.groups, players: s.players,
    total: s.total, message: rules.message, mode: rules.mode };
};

/** src/billiards.js playStroke + its fixed-step update until the balls rest: the local result before adopting e. */
function playStroke(d, w, e) {
  rules.beginShot();
  physics.onPocket = (pid) => rules.notePocket(pid);
  if (!physics.shoot(d[0], d[1], w)) return null;
  let t = 0;
  while ((t < c.strokeSeconds || physics.moving) && t < MAX_STROKE_S) { physics.step(STEP); t += STEP; }
  return Math.max(0, ...physics.balls.map((b, i) => b.active ? Math.hypot(b.x * 1000 - e.p[i * 2], b.z * 1000 - e.p[i * 2 + 1]) : 0));
}

const ws = new WebSocket(`ws://127.0.0.1:${port}/players?n=${encodeURIComponent(name)}`);
const send = (m) => ws.send(JSON.stringify(m));
const stand = () => send({ p: [Number(x), 0, Number(z)], r: 0 });
let standing = null;
ws.addEventListener('message', (event) => {
  if (event.data === 'q') return;
  const m = JSON.parse(event.data);
  if (m.t === 'w') { id = m.i; out({ ev: 'welcome', id }); stand(); standing = setInterval(stand, 2000); commands(); return; }
  if (m.t !== 'pool') return;
  if (m.k === 'no') { out({ ev: 'no', why: m.why, ...state() }); return; }
  if ((m.k !== 'T' && m.k !== 'S') || !validSnapshot(m.e)) return;
  seats = Array.isArray(m.st) ? m.st : [null, null];
  let drift = null;
  if (m.k === 'S' && m.e.q === seq + 1 && Array.isArray(m.d)) drift = playStroke(m.d, Number.isFinite(m.w) ? m.w : 1, m.e);
  restoreTable(physics, rules, m.e); seq = m.e.q; snap = m.e;
  out({ ev: m.k, by: m.i ?? null, d: m.d ?? null, w: m.w ?? null, ms: m.ms ?? 0, drift, ...state() });
});
ws.addEventListener('close', () => { clearInterval(standing); out({ ev: 'closed' }); process.exit(0); });

/** A stroke from the current table that does what `goal` asks, searched with the room's own simulateStroke. */
function plan(goal) {
  const cue = physics.balls[0];
  const aim = (b) => Math.atan2(b.z - cue.z, b.x - cue.x);
  const sweep = Array.from({ length: 72 }, (_, i) => i * Math.PI / 36);
  const near = physics.balls.filter((b) => b.id > 0 && b.active && (goal !== 'eight' || b.id === 8))
    .flatMap((b) => Array.from({ length: 11 }, (_, i) => aim(b) + (i - 5) * Math.PI / 180)); // (each ball +- 5 degrees)
  const angles = goal === 'nohit' ? sweep : [...near, ...sweep];
  for (const w of goal === 'nohit' ? [0.5] : [0.7, 1, 0.5]) for (const a of angles) {
    const d = [Math.round(Math.cos(a) * 1e4) / 1e4, Math.round(Math.sin(a) * 1e4) / 1e4];
    const r = simulateStroke(c, snap, d, w);
    if (r.error) continue;
    const e = r.snap, sunk = (snap.a & ~e.a & ~1) !== 0, cueIn = !(e.a & 1);
    const ok = goal === 'eight' ? e.o === 1 : goal === 'nohit' ? e.s.startsWith('Foul: ingen boll') && !e.o
      : sunk && !cueIn && !e.o && e.t === snap.t && !e.s.startsWith('Foul'); // (a ball of one's own: the turn stays)
    if (ok) return { d, w, ms: r.ms, message: e.s };
  }
  return null;
}

const commands = () => readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const m = JSON.parse(line);
  if (m.do === 'stroke') send({ t: 'pool', k: 's', q: seq, d: m.d, w: m.w });
  else if (m.do === 'mode') send({ t: 'pool', k: 'm', q: seq });
  else if (m.do === 'rack') send({ t: 'pool', k: 'r', q: seq });
  else if (m.do === 'plan') out({ ev: 'plan', goal: m.goal, ...(plan(m.goal) ?? { d: null }) });
  else if (m.do === 'quit') ws.close();
});
