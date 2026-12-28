// #2709: New Year on the home TVs, the champagne flutes and the midnight fireworks for the Unreal port
// (python/build_new_year.py, tests/test_new_year.py). From the real web code:
//   * the phases (src/newyear.js newYearPhase, glassesOut: run here from the file's own text) and NEW_YEAR's times;
//   * NewYear.update's life cycle: every TV switched on for the phase, the ones it switched on off again afterwards, the
//     overlay on every open TV, the fireworks started when the phase becomes 'cheer';
//   * the overlay drawn on the canvas (drawNewYear: background gradient, texts, sizes, places, colours, Ambilight HSL);
//   * the flutes (NEW_YEAR.glasses on the coffee table's top, the lathe profiles of fluteShapes, the champagne fill from
//     DRINKS.pour.glass.champagne through drinks.js liquidGeometry / innerRadius, the drink's colour and opacity);
//   * the fireworks' parameters (FIREWORKS, src/fireworks.js: launch, rise, burst, sparks, fall, fade, finale);
//   * #3048: the flutes as real glasses (things.js Glass and HELD, the champagne's level after each sip), the toast
//     (TOAST, main.js toastHandler) and the fireworks' sounds (fireworks.js soundPos, audio.js sfx.firework / clink).
// Fixtures: the phase and flutes at the times test_new_year.py visits, and a timeline across midnight.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/newyear-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { NEW_YEAR, FIREWORKS, DRINKS, TOAST } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';
import * as THREE from 'three';
import { handPose } from './export-hand.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const ny = read('src/newyear.js'), fw = read('src/fireworks.js'), config = read('src/config.js'), drinks = read('src/drinks.js');
const audio = read('src/audio.js'), things = read('src/things.js'), main = read('src/main.js');
const phaseText = body(ny, 'export function newYearPhase(', '\n}\n'), glassesText = body(ny, 'export const glassesOut', ';\n');
const TRANSCRIBED = {
  newYearPhase: hash(phaseText),
  glassesOut: hash(glassesText),
  drawNewYear: hash(body(ny, 'function drawNewYear(', '\n}\n')),
  fluteShapes: hash(body(ny, 'function fluteShapes(', '\n}\n')),
  update: hash(body(ny, '  update() {', '\n  }\n')),
  NEW_YEAR: hash(body(config, 'export const NEW_YEAR', '\n\n')),
  FIREWORKS: hash(body(config, 'export const FIREWORKS', '\n};\n')),
  fireworks: hash(fw),
  liquidGeometry: hash(body(drinks, 'function innerRadius(', '\n}\n') + body(drinks, 'export function liquidGeometry(', '\n}\n')),
  // #3048: the sounds (fireworks_audio.py), the flutes as glasses (Glass: held pose, sip, toast) and the toast's lines
  sfxFirework: hash(body(audio, '  firework(pos, kind', '\n  },\n')),
  sfxClink: hash(body(audio, '  clink(pos) {', '\n  },\n')),
  heldGlass: hash(body(things, 'const HELD = {', '\n};\n')),
  glass: hash(body(things, 'export class Glass extends Thing {', '\n}\n')),
  flute: hash(body(ny, 'export class Flute extends Glass {', '\n}\n') + body(ny, '  updateFlutes() {', '\n  }\n')),
  toastHandler: hash(body(main, 'toastHandler.fn = (glass', '\n};\n')),
  TOAST: hash(body(config, 'export const TOAST =', ';\n')),
  // #3237: the hand round the held flute (Hand.gripOf for a thing without `grip`)
  gripOf: hash(body(read('src/hand.js'), '  gripOf(item) {', '\n  }\n')),
};
const SOURCES = ['src/newyear.js', 'src/fireworks.js', 'tools/unreal-engine/newyear-contract.mjs'];  // (#3048: audio.js, things.js and main.js by their transcribed bodies only)
const r6 = (v) => Math.round(v * 1e6) / 1e6;
// the web's own functions, from the file's text (no three.js needed)
const strip = (t) => t.replace(/^export (function|const)/, '$1');
const { newYearPhase, glassesOut } = new Function('N', `${strip(phaseText)}\n${strip(glassesText)}\nreturn { newYearPhase, glassesOut };`)(NEW_YEAR);
const innerRadius = new Function(`${body(drinks, 'function innerRadius(', '\n}\n')}\nreturn innerRadius;`)();

/** The web's DayCycle fields for a civil time (hour as the decimal clock hour the web keeps). */
function day(y, mo, d, h, mi = 0, s = 0) { return { year: y, month: mo, date: d, hour: h + mi / 60 + s / 3600 }; }
function sample(label, y, mo, d, h, mi, s) {
  const dd = day(y, mo, d, h, mi, s), st = newYearPhase(dd);
  return { label, civil: `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}T${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}:${String(s).padStart(2, '0')}`,
    phase: st.phase, left: st.left, frac: r6(st.frac), glasses: glassesOut(dd), year: dd.month === 1 ? dd.year : dd.year + 1 };
}
// the test's visits (test_new_year.py): before, in and after the countdown, the greeting, the flutes' end
const visits = [
  sample('before', 2026, 12, 31, 23, 59, 45), sample('justBefore', 2026, 12, 31, 23, 59, 49.5), sample('count5', 2026, 12, 31, 23, 59, 55.5),
  sample('count1', 2026, 12, 31, 23, 59, 59.5), sample('midnight', 2027, 1, 1, 0, 0, 0), sample('cheer', 2027, 1, 1, 0, 0, 30),
  sample('afterCheer', 2027, 1, 1, 0, 1, 5), sample('glassesLast', 2027, 1, 1, 3, 59, 50), sample('glassesGone', 2027, 1, 1, 4, 0, 5),
  sample('otherDay', 2027, 1, 2, 0, 0, 30), sample('lastYearsEve', 2026, 12, 30, 23, 59, 55),
];
// every half second from 23:59:40 to 00:01:10 (the phases' edges)
const timeline = [];
for (let k = -40; k <= 70; k += 0.5) {
  const t = k < 0 ? day(2026, 12, 31, 24 + k / 3600) : day(2027, 1, 1, k / 3600), st = newYearPhase(t);
  timeline.push({ seconds: k, phase: st.phase, left: st.left, glasses: glassesOut(t) });
}

// the flutes: lathe profiles (m, as fluteShapes) and the champagne's profile (liquidGeometry at the poured fill)
const H = NEW_YEAR.h, foot = 0.035, stem = 0.004, bowl0 = H * 0.42, rim = 0.028;
const outer = [[0, 0], [foot, 0], [foot, 0.003], [stem * 1.6, 0.008], [stem, 0.014], [stem, bowl0 - 0.01], [stem * 2.5, bowl0],
  [rim * 0.85, bowl0 + (H - bowl0) * 0.25], [rim, bowl0 + (H - bowl0) * 0.7], [rim * 0.96, H]];
const inner = [[0.0001, bowl0 + 0.004], [stem * 2, bowl0 + 0.004], [rim * 0.8, bowl0 + (H - bowl0) * 0.25], [rim * 0.93, bowl0 + (H - bowl0) * 0.7],
  [rim * 0.9, H - 0.003]];
const fill = DRINKS.pour.glass.champagne.to, y0 = inner[0][1];
const liquidAt = (f) => { const yl = y0 + (inner.at(-1)[1] - y0) * Math.min(1, f);
  return [[0, y0], [innerRadius(inner, y0), y0], ...inner.filter(([, y]) => y > y0 && y < yl), [innerRadius(inner, yl), yl], [innerRadius(inner, yl) * 0.999, yl], [0, yl]]; };
const liquid = liquidAt(fill);
// #3048: a full flute's sips (Glass.onUse: contents.sip(DRINKS.sip) takes at most what is left), the level after each
const levels = [];
for (let f = fill; f > 0.01; f = Math.max(0, f - DRINKS.sip)) levels.push(r6(f));
// things.js HELD.glass (a Thing of kind 'glass': the flute's held pose in the camera's frame, m and rad)
const HELD = new Function(`${body(things, 'const HELD = {', '\n};\n')}\nreturn HELD;`)();
// #3237: the arm round the held flute: src/hand.js Hand.update for a held thing without `grip` (gripOf: the fingers round the
// right edge of its box, low: on the stem), at HELD.glass, as export-hand.js handPose gives every carry item
const fluteModel = new THREE.Mesh(new THREE.LatheGeometry(outer.map(([x, y]) => new THREE.Vector2(x, y)), 16));
const heldHand = handPose({ model: fluteModel }, new THREE.Vector3(...HELD.glass.pos), new THREE.Quaternion().setFromEuler(new THREE.Euler(...HELD.glass.rot)));
const TABLE = 0.47; // src/newyear.js TABLE: the ILVA coffee table's top
const hex = (c) => '#' + c.toString(16).padStart(6, '0');

const contract = {
  issue: 2709, issues: [2709, 3048],
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  newYear: { count: NEW_YEAR.count, cheer: NEW_YEAR.cheer, glassesUntil: NEW_YEAR.glassesUntil },
  // drawNewYear on a w × h canvas: y and size as fractions of h; colours; the Ambilight HSL it returns
  overlay: {
    background: { inner: '#1b2d63', outer: NEW_YEAR.colors.bg, innerRadius: 0.1, outerRadiusOfWidth: 0.7 },
    count: { title: { text: 'Nyårsafton {year-1}', y: 0.14, size: 0.09, weight: 600, colour: NEW_YEAR.colors.gold },
      digit: { y: 0.56, size: 0.62, weight: 800, colour: NEW_YEAR.colors.digit, pop: { from: 0.75, gain: 0.18 } }, glow: [0.62, 0.5, 0.28] },
    cheer: { title: { text: 'Gott nytt år!', y: 0.42, size: 0.2, weight: 800, colour: NEW_YEAR.colors.gold },
      digit: { text: '{year}', y: 0.7, size: 0.24, weight: 700, colour: NEW_YEAR.colors.digit }, glow: [0.12, 0.8, 0.45] },
  },
  flutes: {
    places: NEW_YEAR.glasses.map(([x, z]) => webToUnrealRounded([x, TABLE, z])),
    outer: outer.map(([r, y]) => [r6(r * 100), r6(y * 100)]), inner: inner.map(([r, y]) => [r6(r * 100), r6(y * 100)]),
    liquid: liquid.map(([r, y]) => [r6(r * 100), r6(y * 100)]), segments: 16, liquidSegments: 24,
    glass: { colour: hex(NEW_YEAR.colors.glass), opacity: 0.35, roughness: 0.05 },
    champagne: { colour: hex(DRINKS.champagne.color), opacity: DRINKS.champagne.opacity, roughness: 0.15 },
    // #3048: real glasses: a sip takes DRINKS.sip of the glass (the level meshes, full first), at most one per the
    // glass's cooldown; held at HELD.glass; Glass.tick's sip and toast motions; the take / put words
    fill, sip: DRINKS.sip, levels, levelProfiles: levels.map((f) => liquidAt(f).map(([r, y]) => [r6(r * 100), r6(y * 100)])),
    held: { pos: HELD.glass.pos, rot: HELD.glass.rot, hand: heldHand }, cooldown: 0.6, name: 'champagneglaset', stat: 'champagne',
    motion: { sipFall: 1.6, sipOffset: [-0.14, 0.15, 0.16], sipTip: 1.1, toastOffset: [0.04, 0.1, -0.14], toastJerk: 0.02,
      toastJerkFrom: 0.4, toastJerkTo: 0.55, toastRoll: 0.25 },
  },
  // #3048: "Skåla" (Glass.useAlt, main.js toastHandler): the lines while the flutes are out (glassesOut), else TOAST.lines
  toast: { lines: TOAST.lines, newYear: TOAST.newYear, raise: TOAST.raise, clinkDetune: [0.95, 1.05] },
  // #3048: soundPos (fireworks.js): the near stand-in's distance, its gain 25 / (25 + 0.6 d) (at most 1) x 0.45 indoors
  // and its delay d / 340 s (at most 0.5); FIREWORKS.volume is baked into the waves
  sound: { distance: FIREWORKS.soundDistance, volume: FIREWORKS.volume, near: 25, perMetre: 0.6, indoors: 0.45, speed: 340, maxDelay: 0.5 },
  fireworks: { ...FIREWORKS, areaUnreal: { x: FIREWORKS.area.x.map((v) => v * 100), y: FIREWORKS.area.z.map((v) => v * 100) },
    heightCm: FIREWORKS.height.map((v) => v * 100), radiusCm: FIREWORKS.radius.map((v) => v * 100), fallCmPerS2: 130,
    spreadRate: 2.6, slotFree: r6(FIREWORKS.rise[1] + FIREWORKS.life + 0.3),
    palette: [[1, 0.25, 0.2], [1, 0.75, 0.2], [0.3, 0.7, 1], [0.4, 1, 0.45], [1, 0.4, 0.9], [1, 1, 0.9], [0.7, 0.45, 1]], crackle: 0.3 },
  visits,
  timeline,
};
const json = JSON.stringify(contract, null, 1) + '\n';
const file = new URL('./newyear-contract.json', import.meta.url);
if (process.argv.includes('--check')) {
  if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== json) { console.error('newyear-contract.json is stale: node tools/unreal-engine/newyear-contract.mjs'); process.exit(1); }
  console.log('newyear-contract.json is current');
} else {
  fs.writeFileSync(file, json);
  console.log(`wrote newyear-contract.json: ${visits.map((v) => `${v.label} ${v.phase || '-'}${v.left || ''} ${v.glasses ? 'glasses' : ''}`).join('; ')}`);
}
