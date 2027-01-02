// #2710: Christmas Eve's visit, gifts and programme for the Unreal port (python/build_santa.py, tests/test_santa.py). From
// the real web code:
//   * the visit's state at a civil date and hour (src/santaconfig.js santaState: 'sitting' 15–16, 'sleeping' 16–21 on
//     24 December, else 'away'), run here at the times the test visits and along a timeline over the day;
//   * the greeting (main.js santa.onInteract: the words, SANTA.greetingSeconds, the laugh at its last SANTA.laugh.seconds,
//     then christmasGifts.give()), the laugh's synthesis (src/audio.js santaLaugh) and the sleeper's text;
//   * the gifts (src/santagifts.js ChristmasGifts.give / ChristmasGift.onUse: a wrapped parcel into the hand, a toy drawn
//     once from SANTA_GIFTS.pool, "Öppna julklappen", "Du fick <name>!"; the hand must be empty);
//   * the programme (src/santatv.js SantaTV: the living-room TV is locked on while he is there and watched, its power
//     given back afterwards; the clip's words; santaTvPosition / santaTvDrift on the shared wall clock).
// The geometry (the posed figure on the real sofa, the gift's models) comes from the export (export-santa.js).
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/santa-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SANTA, santaState } from '../../src/santaconfig.js';
import { SANTA_GIFTS } from '../../src/santagiftconfig.js';
import { SANTA_TV, SANTA_TV_SYNC, santaTvPosition, santaTvDrift } from '../../src/santatvconfig.js';
import { breathing, sleepPose, laughShake, headYawToward, headPitchToward } from '../../src/santalife.js';
import * as THREE from 'three';
import { Holdable, pocketable, restPose } from '../../src/holdable.js';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { handPose } from './export-hand.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const config = read('src/santaconfig.js'), santa = read('src/santa.js'), gifts = read('src/santagifts.js'), tv = read('src/santatv.js'), main = read('src/main.js'), audio = read('src/audio.js');
const TRANSCRIBED = {
  santaState: hash(body(config, 'export function santaState(', '\n}\n')),
  schedule: hash(body(config, '  month: 12,', 'leaves: 21,')),
  giftConfig: hash(read('src/santagiftconfig.js')),
  give: hash(body(gifts, '  give() {', '\n  }\n')),
  stackHit: hash(body(gifts, '  stackHit(raycaster, item) {', '\n  }\n')), // #3097: python/gift_stack.py
  removeSupport: hash(body(gifts, '  removeSupport(item) {', '\n  }\n')),
  putBack: hash(body(gifts, '  putBack() {', '\n  }\n')),
  onUse: hash(body(gifts, '  onUse() {', '\n  }\n')),
  tvConfig: hash(read('src/santatvconfig.js')),
  santaTv: hash(tv),
  onInteract: hash(body(main, 'santa.onInteract = () => {', '};')),
  delivery: hash(body(main, '  if (santaDelivery) {', 'christmasGifts.give(); }')),
  laugh: hash(body(audio, '  santaLaugh(pos) {', '\n  },\n')),
  // #3239: the living figure (src/santalife.js and Santa's per-frame pose, head and blush)
  life: hash(read('src/santalife.js')),
  lifeConfig: hash(body(config, '  blush: {', '\n  laugh: {')),
  bodyShader: hash(body(santa, 'function livingBodyMaterial(base) {', '\n}\n')),
  updateBlush: hash(body(santa, '  updateBlush() {', '\n  }\n')),
  keepState: hash(body(santa, '  keepState() {', '\n  }\n')),
  lookTarget: hash(body(santa, '  lookTarget() {', '\n  }\n')),
  updateHead: hash(body(santa, '  updateHead(dt, sp) {', '\n  }\n')),
  update: hash(body(santa, '  update(dt) {', '\n  }\n}\n')),
  say: hash(body(read('src/greet.js'), '  say(f, line, voice, secs = G.bubble, avatar = null) {', '\n  }\n')),
  // #3239: the gift as an ordinary Holdable in the hand (transcribed below for its carry row: santagifts.js pulls in the DOM)
  wrapping: hash(body(gifts, 'function wrapping() {', '\n}\n')),
  giftConstructor: hash(body(gifts, 'class ChristmasGift extends Holdable {', '\n  rebuild(opened) {')),
};
const SOURCES = ['src/santalife.js', 'src/santaconfig.js', 'src/santagifts.js', 'src/santagiftconfig.js', 'src/santatv.js', 'src/santatvconfig.js', 'tools/unreal-engine/santa-contract.mjs'];
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const day = (y, mo, d, h, mi = 0, s = 0) => ({ year: y, month: mo, date: d, hour: h + mi / 60 + s / 3600 });
const civil = (y, mo, d, h, mi = 0, s = 0) => `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}T${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
const visit = (label, ...t) => ({ label, civil: civil(...t), state: santaState(day(...t)) });
// the test's visits (test_santa.py): before, sitting, asleep, after, another day
const visits = [
  visit('before', 2026, 12, 24, 14, 59, 50), visit('arrives', 2026, 12, 24, 15, 0, 5), visit('sitting', 2026, 12, 24, 15, 30, 0),
  visit('sleeps', 2026, 12, 24, 16, 0, 5), visit('sleeping', 2026, 12, 24, 18, 0, 0), visit('leaves', 2026, 12, 24, 21, 0, 5),
  visit('christmasDay', 2026, 12, 25, 15, 30, 0), visit('dayBefore', 2026, 12, 23, 15, 30, 0),
];
const timeline = [];
for (let h = 14; h <= 22; h += 0.25) timeline.push({ hour: h, state: santaState(day(2026, 12, 24, h)) });
// #3057: Unreal has no web view (#3020), so E on the locked TV opens the same video in the player's browser (as #3222 for
// films) where the web's wall clock would be in it. `seconds` is what the web's own player reports for this video
// (YT.Player getDuration() in headless Chromium, 2026-12-24; YouTube's lengthSeconds).
const watch = { url: 'https://www.youtube.com/watch?v=', seconds: 232, prompt: 'Titta på Kalle Anka i webbläsaren' };
// the clip on the shared wall clock: positions at a few instants for an assumed duration, and the drift rule
const duration = 437;
const clock = [0, 1, 436.5, 437, 1e12 + 0.25].map((ms) => ({ nowMs: ms * 1000, position: r6(santaTvPosition(ms * 1000, duration)) }));
const drift = [[10, 9.5], [1, 436], [436, 1], [200, 10]].map(([target, current]) => ({ target, current, drift: r6(santaTvDrift(target, current, duration)) }));
// #3239: Santa's living figure (src/santa.js update/updateHead/updateBlush, src/santalife.js, SANTA.life/sip/blush; all
// visual guesses in the web). Colours are three's working (linear) colours, as updateBlush lerps them. `samples` are the
// web's own curves at a few instants for the test; `gaze` checks headYawToward/headPitchToward on two points.
const linear = (hex) => { const c = new THREE.Color(hex); return [r6(c.r), r6(c.g), r6(c.b)]; };
const L = SANTA.life;
const life = {
  ...L, sip: SANTA.sip, blush: { base: linear(SANTA.blush.base), red: linear(SANTA.blush.red), fullAfterSips: SANTA.blush.fullAfterSips },
  armRest: -0.6, wave: { x: -2.35, swing: 0.18, hz: 10 }, headPoint: [0, 0.84, 0.02], bellyCentre: [0, 0.03], cheek: { at: [0.092, 0.785, 0.132], radius: 0.045 },
  roughness: 0.88, // the figure's MeshStandardMaterial (vertexColors)
  bubble: { up: 0.42, fade: 0.4 }, // greet.js: the bubble 0.42 × f.s over f.head (s = 1), its opacity min(1, t / 0.4)
  samples: [0, 0.4, 1.3, 3.7, 9.9, 10.5, 10.7].map((t) => ({ t, breathAwake: r6(breathing(t, false)), breathAsleep: r6(breathing(t, true)),
    laugh: r6(laughShake(Math.min(t, 0.8) * 0.5)), sleep: Object.fromEntries(Object.entries(sleepPose(t)).map(([k, v]) => [k, r6(v)])) })),
  gaze: [[0.5, 0.2, 2], [-3, 1.5, 0.4]].map(([x, y, z]) => ({ local: [x, y, z], yaw: r6(headYawToward({ x, z })), pitch: r6(headPitchToward(y - 0.84, Math.hypot(x, z))) })),
};
// #3239: the carry row of one gift (export-scene.js carryData for a Holdable): the web's ChristmasGift with its wrapping,
// transcribed (hashed above) so this runs without a DOM; the class name keeps pocketable() and inventoryIcon() the web's.
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y];
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
function wrapping() {
  const model = new THREE.Group(), G = SANTA_GIFTS;
  const add = (size) => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size)); mesh.position.y = G.size[1] / 2; model.add(mesh); };
  add(G.size);
  add([G.ribbon, G.size[1] + G.floorLift, G.size[2] + G.floorLift]);
  add([G.size[0] + G.floorLift, G.size[1] + G.floorLift, G.ribbon]);
  return model;
}
class ChristmasGift extends Holdable {}
const giftModel = new THREE.Group();
giftModel.add(wrapping());
const gift = new ChristmasGift(new THREE.Scene(), new THREE.PerspectiveCamera(), { name: 'julklappen', model: giftModel,
  home: { pos: new THREE.Vector3(), rot: new THREE.Euler() }, heldPose: { pos: new THREE.Vector3(...SANTA_GIFTS.held), rot: new THREE.Euler(...SANTA_GIFTS.heldRotation) },
  pick: { pos: new THREE.Vector3(), size: SANTA_GIFTS.size } });
const giftRest = restPose(giftModel);
giftModel.removeFromParent(); giftModel.position.set(0, 0, 0); giftModel.quaternion.identity(); giftModel.updateMatrixWorld(true);
const giftBox = new THREE.Box3().setFromObject(giftModel), c100 = (v) => v.map((x) => r4(100 * x));
const viewQ = new THREE.Quaternion().setFromEuler(gift.heldPose.rot);
const giftCarry = { name: gift.name, pocketable: pocketable(gift), icon: inventoryIcon(gift),
  held: { location: c100(view(gift.heldPose.pos)), axes: axes(viewQ, view) },
  rest: { lift: r4(100 * giftRest.lift), axes: axes(giftRest.q, swap) },
  grab: { centre: c100(swap(giftBox.getCenter(new THREE.Vector3()))), half: c100(swap(giftBox.getSize(new THREE.Vector3()).multiplyScalar(0.5))) },
  hand: handPose(gift, gift.heldPose.pos, viewQ, giftModel.scale),
  // ChristmasGifts.give: the floor 0.7 m ahead of the eye is the gift's home until it is put down somewhere
  homeAhead: r4(SANTA_GIFTS.handReach * 100), floorLift: r4(SANTA_GIFTS.floorLift * 100),
  // #3097: a parcel on another's top (stackHit, removeSupport): how far up the next one stands, and how near the middle counts as the same pile
  stack: { step: r4(100 * (giftBox.max.y - giftBox.min.y + SANTA_GIFTS.stack.gap)), tolerance: r4(100 * SANTA_GIFTS.stack.tolerance) } };
const contract = {
  issue: 2710,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  schedule: { month: SANTA.month, date: SANTA.date, arrives: SANTA.arrives, sleeps: SANTA.sleeps, leaves: SANTA.leaves },
  greeting: { seconds: SANTA.greetingSeconds, words: ['HO HO HO', 'God jul'], laughAtLeft: SANTA.laugh.seconds },
  // src/audio.js santaLaugh: per beat a triangle sweep hz → 0.72 hz (gain 0.7), its third harmonic 3 hz → 2.4 hz (0.22) and a
  // band of noise at 550 Hz (Q 0.7, 0.15, attack 0.025 s); beat i at i × gap, hz × (1 − 0.06 i); all at SANTA.laugh.gain
  laugh: { ...SANTA.laugh, harmonic: { from: 3, to: 2.4, gain: 0.22 }, base: { to: 0.72, gain: 0.7 }, noise: { freq: 550, q: 0.7, gain: 0.15, attack: 0.025 }, drop: 0.06 },
  sleepText: { text: 'Zzzzz', seconds: SANTA.sleep.textSeconds, rise: SANTA.sleep.textRise },
  gifts: { pool: SANTA_GIFTS.pool, words: { open: 'Öppna julklappen', got: 'Du fick {name}!', busy: 'Lägg ifrån dig det du håller först' } },
  tv: { video: SANTA_TV.video, sync: SANTA_TV_SYNC, words: { loading: 'Laddar Kalle Anka…', press: 'Tryck på TV:n för att starta Kalle Anka.',
    failed: 'Kalle Anka kunde inte spelas. Försök starta TV:n igen.', unloadable: 'Kalle Anka kunde inte laddas. Kontrollera anslutningen.' },
    title: 'Kalle Anka – Toy Tinkers', clock, drift, duration, watch },
  visits,
  timeline,
  life,
  carry: giftCarry,
};
const json = JSON.stringify(contract, null, 1) + '\n';
const file = new URL('./santa-contract.json', import.meta.url);
if (process.argv.includes('--check')) {
  if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== json) { console.error('santa-contract.json is stale: node tools/unreal-engine/santa-contract.mjs'); process.exit(1); }
  console.log('santa-contract.json is current');
} else {
  fs.writeFileSync(file, json);
  console.log(`wrote santa-contract.json: ${visits.map((v) => `${v.label} ${v.state}`).join('; ')}`);
}
