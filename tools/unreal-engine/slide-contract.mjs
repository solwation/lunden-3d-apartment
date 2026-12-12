// #2708: the courtyard slide ride (#1414, src/slidemovement.js SlideRide) for the Unreal port (python/slide_ride.py,
// tests/test_slide_ride.py). From the real web code:
//   * the slide's place and size and the ride's timings, seated eye, view and exit rules (COURTYARD.slide, its `ride`);
//   * the path's nodes (slideLayout: the ladder's foot, its top, the deck, the chute's bottom, the run-out, the exit) and
//     its sampling (slideSample: smoothstep per leg), with PLAYER.eye / stepUp / radius;
//   * the entry rule (begin: on the deck, or west of the deck within entryReach of the ladder's foot with the feet on the
//     ground), the two pick boxes (src/courtyard.js `slide-ladder`, `slide-top`) and main.js's words (use / updateFocus).
// Fixtures: a ride from the ladder's foot and one from the deck, sampled every 0.05 s as SlideRide.update places the player.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/slide-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { COURTYARD, PLAYER } from '../../src/config.js';
import { slideLayout, slideSample } from '../../src/slidemovement.js';
import { webToUnrealRounded } from './coordinates.mjs';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const slide = read('src/slidemovement.js'), config = read('src/config.js'), courtyard = read('src/courtyard.js'), main = read('src/main.js');
const TRANSCRIBED = {
  slidemovement: hash(slide),
  COURTYARD_slide: hash(body(config, '  slide: { x:', '} },')),
  picks: hash(body(courtyard, "for (const [name,px,py,sx,sy,sz] of [['ladder'", "targets.push(target);")),
  use: hash(body(main, "if (thing.kind === 'courtyardSlide')", 'return; }')),
  focus: hash(body(main, '  if (slideRide.active) {\n    focused=null', 'return;\n  }')),
  keys: hash(body(main, "if (e.code === 'KeyE' && slideRide.active)", '}')),
};
const SOURCES = ['src/slidemovement.js', 'src/courtyard.js', 'tools/unreal-engine/slide-contract.mjs'];
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const L = COURTYARD.slide, R = L.ride, B = slideLayout(L), eye = PLAYER.eye, seat = R.eye * eye / 1.62;

/** SlideRide.begin's nodes for a start `p` (exit: where finish() puts the player; the Unreal exit is found the same way). */
function nodes(p, atop, exit) {
  return [{ ...p, eye }, ...(!atop ? [{ ...B.ladder, eye, seconds: R.approach, phase: 'approach' }, { ...B.top, eye, seconds: R.climb, phase: 'climb' }] : []),
    { ...B.deck, eye: seat, seconds: R.settle, phase: 'sit' }, { ...B.bottom, eye: seat, seconds: R.slide, phase: 'slide' },
    { ...B.runout, eye: seat, seconds: R.runout, phase: 'runout' }, { ...exit, eye, seconds: R.exit, phase: 'exit' }];
}
const EXIT = { x: B.end + PLAYER.radius + R.exitGap, y: 0, z: L.z }; // (the first candidate, on the courtyard's level ground)
function ride(name, p, atop) {
  const list = nodes(p, atop, EXIT), total = list.slice(1).reduce((s, n) => s + n.seconds, 0), samples = [];
  for (let t = 0; t <= total + 1e-9; t += 0.05) {
    const q = slideSample(list, t);
    samples.push({ t: r6(t), phase: q.phase ?? 'start', at: [r6(q.x), r6(q.y), r6(q.z)], eye: r6(q.eye), eyeAt: webToUnrealRounded([q.x, q.y + q.eye, q.z]) });
  }
  return { name, start: [p.x, p.y, p.z], atop, seconds: r6(total), samples };
}
const ladderStart = { x: B.ladder.x - 0.35, y: 0, z: L.z };
const contract = {
  issue: 2708,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  slide: { x: L.x, z: L.z, h: L.h, len: L.len, ride: R },
  player: { eye: PLAYER.eye, stepUp: PLAYER.stepUp, radius: PLAYER.radius, seatEye: r6(seat) },
  // web metres and the Unreal cm the port uses (coordinates.mjs: X = x, Y = z, Z = y)
  layout: Object.fromEntries(Object.entries(B).map(([k, v]) => [k, typeof v === 'number' ? { web: r6(v), unreal: r6(v * 100) } : { web: [r6(v.x), r6(v.y), r6(v.z)], unreal: webToUnrealRounded([v.x, v.y, v.z]) }])),
  picks: [{ name: 'ladder', centre: webToUnrealRounded([L.x - .52, L.h / 2, L.z]), size: [50, 50, r6((L.h + .3) * 100)] }, // (Unreal X, Y, Z: web x, z, y)
    { name: 'top', centre: webToUnrealRounded([L.x, L.h + .1, L.z]), size: [55, 55, 25] }],
  // entry (SlideRide.begin): atop = feet within stepUp of the deck and within .31 of its centre; else west of the deck's
  // edge (x <= L.x - .3), within entryReach of the ladder's foot and the feet within stepUp of the ground there
  entry: { atopHalf: 0.31, westOf: r6(L.x - 0.3), reach: R.entryReach },
  // the view at the start (camera.rotation.set(R.pitch, -PI/2, 0): east, pitched down) in Unreal degrees
  view: { yaw: 0, pitch: r6(R.pitch * 180 / Math.PI) },
  // exitSpot's candidates past the chute's end (B.end + radius + dx, L.z + dz), the first free one with level ground
  exits: [[R.exitGap, 0], [R.exitGap, R.exitSide], [R.exitGap, -R.exitSide], [R.exitGap + R.exitSide, 0]].map(([dx, dz]) => webToUnrealRounded([B.end + PLAYER.radius + dx, 0, L.z + dz])),
  texts: { verb: 'Klättra upp och åk', name: 'rutschkanan', blocked: 'Gå till stegen med tomma händer och utan annan utrustning',
    riding: 'Åker rutschkana · E / mellanslag avbryter', interrupt: 'åker rutschkana' },
  rides: [ride('ladder', ladderStart, false), ride('deck', { x: B.deck.x, y: L.h, z: L.z }, true)],
};
const json = JSON.stringify(contract, null, 1) + '\n';
const file = new URL('./slide-contract.json', import.meta.url);
if (process.argv.includes('--check')) {
  if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== json) { console.error('slide-contract.json is stale: node tools/unreal-engine/slide-contract.mjs'); process.exit(1); }
  console.log('slide-contract.json is current');
} else {
  fs.writeFileSync(file, json);
  console.log(`wrote slide-contract.json: ${contract.rides.map((r) => `${r.name} ${r.seconds} s, ${r.samples.length} samples`).join('; ')}`);
}
