// #2706: diving in Höje å for the Unreal port (python/river_swim.py, tests/test_river_dive.py). From the real web code:
//   * the dive (src/swim.js diveStep / diveMax / isDiving / swimEye, SWIM.dive) and the swimmer's camera height;
//   * the air (src/swim.js airRate / airStep / airWarning / upstreamPart, SWIM.air, src/diveair.js the meter);
//   * the view under the surface (src/divelook.js, SWIM.dive.look) and the meter's look (index.html #air);
//   * the water and the bed along the local swim reach east of the car bridge (export-river-swim.js START → END), where the
//     Unreal bed is traced: riverbridge.js waterYAt and farwalk.js swimBedY at its centre line, with each point's diveMax.
// Fixtures: the rates in each state the port can be in, a dive held to the bed and released at the web's 60 Hz step, and an
// air sequence (still, stroking, upstream, recovery) with the warning. The web bodies it transcribes are hashed: a change
// fails --check until the port is looked at again.
//   node tools/unreal-engine/dive-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SWIM, WALK } from '../../src/config.js';
import { riverAt, waterYAt } from '../../src/riverbridge.js';
import { swimBedY } from '../../src/farwalk.js';
import { airRate, airStep, airWarning, upstreamPart, diveStep, diveMax, isDiving, swimEye, currentDir, kickState, kickStart, kickStep, kickDepth } from '../../src/swim.js';
import { webToUnrealRounded } from './coordinates.mjs';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const swim = read('src/swim.js'), config = read('src/config.js'), html = read('index.html'), audio = read('src/audio.js');
const TRANSCRIBED = {
  diveMax: hash(body(swim, 'export function diveMax(', '\n}\n')),
  diveStep: hash(body(swim, 'export function diveStep(', '\n}\n')),
  isDiving: hash(body(swim, 'export const isDiving', ';\n')),
  swimEye: hash(body(swim, 'export function swimEye(', '\n}\n')),
  upstreamPart: hash(body(swim, 'export function upstreamPart(', '\n}\n')),
  airRate: hash(body(swim, 'export function airRate(', '\n}\n')),
  airStep: hash(body(swim, 'export function airStep(', '\n}\n')),
  airWarning: hash(body(swim, 'export function airWarning(', '\n}\n')),
  SWIM_dive_air: hash(body(config, '  dive: {', '\n  kick: {')),
  swimStep: hash(body(read('src/player.js'), '  swimStep(dt, ', '\n  }\n')),
  diveair: hash(read('src/diveair.js')),
  divelook: hash(read('src/divelook.js')),
  airMeter: hash(body(html, '    #air {', '#air.low .bar i { background: #e5484d; }')),
  // #3035: the stroke with the jump button and the diver's sounds (python/river_dive.py, python/dive_audio.py)
  kick: hash(body(swim, '// ---- #1951: a swim stroke with the jump button ----', '\n}\n') + body(swim, 'export const kickSpeed', ';\n')
    + body(swim, 'export function kickStep(', '\n}\n') + body(swim, 'export function kickDepth(', '\n}\n')),
  SWIM_kick: hash(body(config, '\n  kick: {', '\n  },\n')),
  sounds: hash(['  swimStroke(', '  bubbles(', '  heartbeat(', '  gasp(', '  drown('].map((s) => body(audio, s, '\n  },\n')).join('')
    + body(audio, 'export function setMuffled(', '\n}\n')),
};
// (src/player.js is the whole walking code: only its swimStep is the dive's business, #3498)
const SOURCES = ['src/swim.js', 'src/diveair.js', 'src/divelook.js', 'tools/unreal-engine/dive-contract.mjs'];

// the reach (export-river-swim.js): centre-line points from its east end (START) to its west end (END)
const START = [43, 120.8], END = [33, 120.8];
const a = riverAt(...START), b = riverAt(...END), flow = currentDir(a);
const reach = Array.from({ length: 5 }, (_, i) => {
  const r = riverAt(a.x + (b.x - a.x) * i / 4, a.z + (b.z - a.z) * i / 4), water = waterYAt(r.x, r.z, r), bed = swimBedY(r.x, r.z);
  const r6 = (v) => Math.round(v * 1e6) / 1e6;
  return { at: webToUnrealRounded([r.x, water, r.z]), water: r6(water), bed: r6(bed), depth: r6(water - bed), diveMax: r6(diveMax(water - bed)),
    deepestEye: r6(water + swimEye(0, diveMax(water - bed))) };
});

// the air rate in each state: still, stroking across / down / straight up / at 45° against the current
const c = { x: flow.x * SWIM.current, z: flow.z * SWIM.current };
const stroke = (dx, dz) => ({ sx: dx * SWIM.speed, sz: dz * SWIM.speed });
const rates = [['still', false, null], ['across', true, stroke(-flow.z, flow.x)], ['downstream', true, stroke(flow.x, flow.z)],
  ['upstream', true, stroke(-flow.x, -flow.z)], ['upstream45', true, stroke((-flow.x - flow.z) / Math.SQRT2, (-flow.z + flow.x) / Math.SQRT2)]]
  .map(([name, moving, s]) => { const up = s ? upstreamPart(s.sx, s.sz, c.x, c.z) : 0; return { name, moving, up, rate: airRate(moving, up) }; });

// a dive held to the bed of the reach's middle and released, at the web's 60 Hz (player.js swimStep with dt 1/60)
const STEP = 1 / 60, mid = reach[2];
const dive = []; let depth = 0;
for (let t = 1; t <= 180; t++) {
  depth = diveStep(depth, t <= 120, mid.depth, STEP);
  if (t % 15 === 0) dive.push({ t, held: t <= 120, depth: Math.round(depth * 1e6) / 1e6, diving: isDiving(depth) });
}

// the air: 20 s still under, 10 s stroking across, 10 s straight upstream, then at the surface until full again
const airSeq = []; let air = SWIM.air.seconds;
const phases = [['still', 20, true, false, 0], ['across', 10, true, true, 0], ['upstream', 10, true, true, 1], ['surface', 6, false, false, 0]];
let t = 0;
for (const [name, seconds, under, moving, up] of phases)
  for (let i = 0; i < Math.round(seconds / STEP); i++) {
    air = airStep(air, under, moving, up, STEP); t += STEP;
    if (Math.round(t / STEP) % 30 === 0) airSeq.push({ t: Math.round(t * 1000) / 1000, phase: name, air: Math.round(air * 1e6) / 1e6,
      warn: under ? Math.round(airWarning(air, airRate(moving, up)) * 1e6) / 1e6 : 0 });
  }

// #3035: one stroke at the web's 60 Hz: its speed each 0.1 s, the pause before the next, and a stroke up from the bed with crouch
// held (kickDepth: the push takes the sinking rule's place while it is strong enough)
const kickSeq = []; const k = kickState(), kv = {};
kickStart(k, 0, 0, false);
for (let i = 1; i <= 60; i++) { kickStep(k, STEP, kv); if (i % 6 === 0) kickSeq.push({ t: Math.round(i * STEP * 1e6) / 1e6, v: Math.round(Math.hypot(kv.x, kv.y, kv.z) * 1e6) / 1e6, left: Math.round(k.left * 1e6) / 1e6, on: k.on }); }
const kickUp = []; const ku = kickState(); let kd = mid.diveMax;
kickStart(ku, 0, Math.PI / 2, true);
for (let i = 1; i <= 60; i++) { kickStep(ku, STEP, kv); kd = kickDepth(kd, true, kv.y, mid.depth, STEP); if (i % 6 === 0) kickUp.push({ t: Math.round(i * STEP * 1e6) / 1e6, depth: Math.round(kd * 1e6) / 1e6 }); }

const contract = {
  issue: 2706,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  swim: { eye: SWIM.eye, bob: SWIM.bob, bobHz: SWIM.bobHz, speed: SWIM.speed, current: SWIM.current, waterDepth: WALK.waterDepth },
  dive: { rate: SWIM.dive.rate, eyeOverBed: SWIM.dive.eyeOverBed, under: SWIM.dive.under, divingDepth: SWIM.eye + SWIM.dive.under,
    input: 'crouch held (Ctrl / C; the pad\'s crouch) while swimming; released rises; climbing out always surfaces' },
  air: { ...SWIM.air, meter: { width: 120, height: 8, panel: 'rgba(20, 35, 45, 0.6)', track: 'rgba(255,255,255,.3)',
    fill: ['#6fd0f0', '#bfeaff'], low: { panel: 'rgba(120, 10, 10, 0.8)', fill: '#e5484d', blinkSeconds: 0.35 },
    shown: 'under the surface, and until the air is full again', icon: '🫧', label: 'Luft' } },
  look: SWIM.dive.look,
  downstream: [flow.x, flow.z],
  reach, rates, diveSequence: dive, airSequence: airSeq,
  kick: SWIM.kick, kickSequence: kickSeq, kickUpFromBed: kickUp,
};
const json = JSON.stringify(contract, null, 1) + '\n', file = new URL('./dive-contract.json', import.meta.url);
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== json) { console.error('dive-contract.json is out of date: run node tools/unreal-engine/dive-contract.mjs and look at the port again'); process.exit(1); }
  console.log('dive-contract.json is current');
} else {
  fs.writeFileSync(file, json);
  console.log(`wrote dive-contract.json: ${reach.length} reach points, ${rates.length} rates, ${dive.length} dive and ${airSeq.length} air samples`);
}
