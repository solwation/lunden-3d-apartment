// #2671: pure web -> Unreal contract for avatar gaze, blinking, facial expressions, talking mouth & head motion,
// breathing, exertion flush/sheen, cold breath puffs, wetness/snow and outerwear (src/avatargaze.js, src/avatarlids.js,
// src/avatarface.js, src/avatartalk.js, src/avatarbreath.js, src/avatarchest.js, src/avatarweather.js,
// src/avataroutwear.js, src/config.js, src/olof.js).
//
//   node tools/unreal-engine/avatar-life.mjs [--check]
//
// Writes tools/unreal-engine/avatar-life.json with all web constants, precomputed outerwear colour tables per top
// palette index, bind positions, and exact web reference vectors checked by Unreal tests.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'tools/unreal-engine/avatar-life.json');
const check = process.argv.includes('--check');

globalThis.self ??= globalThis;
const C = await import(pathToFileURL(path.join(ROOT, 'src/config.js')).href);
const GAZE = await import(pathToFileURL(path.join(ROOT, 'src/avatargaze.js')).href);
const WEATHER = await import(pathToFileURL(path.join(ROOT, 'src/avatarweather.js')).href);
const FACE = await import(pathToFileURL(path.join(ROOT, 'src/avatarface.js')).href);
const BREATH = await import(pathToFileURL(path.join(ROOT, 'src/avatarbreath.js')).href);
const CHEST = await import(pathToFileURL(path.join(ROOT, 'src/avatarchest.js')).href);
const OUTER = await import(pathToFileURL(path.join(ROOT, 'src/avataroutwear.js')).href);
const OLOF = await import(pathToFileURL(path.join(ROOT, 'src/olof.js')).href);
const LOOKS = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/avatar-looks.json'), 'utf8'));

// The web's face-part ids (src/avatar.js FACE_PART, not exported): parsed from the source so the shader's ids follow it.
const FACE_PART = (() => {
  const src = fs.readFileSync(path.join(ROOT, 'src/avatar.js'), 'utf8');
  const body = src.match(/const FACE_PART = \{([^}]*)\}/)[1].replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '');
  return Object.fromEntries([...body.matchAll(/(\w+):\s*(\d+)/g)].map(([, k, v]) => [k, Number(v)]));
})();

const hex = (c) => '#' + (c >>> 0).toString(16).padStart(6, '0');
const srgbLinear = (c) => [16, 8, 0].map((sh) => {
  const v = ((c >>> sh) & 255) / 255;
  return Math.round((v < 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4) * 1e6) / 1e6;
});
const round6 = (v) => Math.round(v * 1e6) / 1e6;
const roundObj = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === 'number' ? round6(v) : v]));

// Precompute outerColour(lk) for every top palette entry (looks["palettes"]["top"]) so Blueprint reads by top index.
const topHexes = LOOKS.palettes.top.map((h) => parseInt(h.slice(1), 16));
const jacketColours = topHexes.map((top) => hex(OUTER.outerColour({ outer: 1, top })));
const coatColours = topHexes.map((top) => hex(OUTER.outerColour({ outer: 2, top })));

const headBind = OLOF.bindAt('head');
const torsoBind = OLOF.bindAt('torso');
const hipsBind = OLOF.bindAt('hips');

// --- Web reference vectors (verified in Unreal PIE tests) ---
const gazeCases = [
  { yaw: 0.4, pitch: 0.1, turn: 0, headPitch: 0 },
  { yaw: -0.9, pitch: -0.25, turn: 0.1, headPitch: 0.05 },
  { yaw: 1.5, pitch: 0.35, turn: 0, headPitch: 0 },
  { yaw: 2.2, pitch: 0.0, turn: 0, headPitch: 0 }, // outside cone -> all 0
].map((c) => ({ ...c, out: roundObj(GAZE.solveGaze(c.yaw, c.pitch, c.turn, c.headPitch)) }));

const blinkTrace = (() => {
  const s = { wait: 0.05, t: -1, again: false, second: false };
  const steps = [0.02, 0.03, 0.03, 0.03, 0.03, 0.05, 0.06, 0.05];
  const values = steps.map((dt) => round6(GAZE.stepBlink(s, dt, () => 0.9))); // 0.9 >= double (0.18): single blink
  return { steps, values };
})();

const wetCases = (() => {
  const run = (steps) => {
    const s = WEATHER.newWet();
    for (const st of steps) WEATHER.stepWet(s, st.dt, { ...WEATHER.falling(st.rain, st.kind), outdoors: st.outdoors, temp: st.temp });
    return { wet: round6(s.wet), snow: round6(s.snow) };
  };
  return [
    { name: 'rain-soak', steps: [{ dt: 40, rain: 1, kind: 'rain', outdoors: true, temp: 10 }], out: run([{ dt: 40, rain: 1, kind: 'rain', outdoors: true, temp: 10 }]) },
    { name: 'rain-then-indoor-dry', steps: [{ dt: 80, rain: 1, kind: 'rain', outdoors: true, temp: 10 }, { dt: 150, rain: 1, kind: 'rain', outdoors: false, temp: 20 }], out: run([{ dt: 80, rain: 1, kind: 'rain', outdoors: true, temp: 10 }, { dt: 150, rain: 1, kind: 'rain', outdoors: false, temp: 20 }]) },
    { name: 'snow-settle', steps: [{ dt: 60, rain: 1, kind: 'snow', outdoors: true, temp: -4 }], out: run([{ dt: 60, rain: 1, kind: 'snow', outdoors: true, temp: -4 }]) },
    { name: 'snow-indoor-melt', steps: [{ dt: 100, rain: 1, kind: 'snow', outdoors: true, temp: -4 }, { dt: 75, rain: 1, kind: 'snow', outdoors: false, temp: 20 }], out: run([{ dt: 100, rain: 1, kind: 'snow', outdoors: true, temp: -4 }, { dt: 75, rain: 1, kind: 'snow', outdoors: false, temp: 20 }]) },
    { name: 'hail-half-wet', steps: [{ dt: 40, rain: 1, kind: 'hail', outdoors: true, temp: 5 }], out: run([{ dt: 40, rain: 1, kind: 'hail', outdoors: true, temp: 5 }]) },
  ];
})();

const outerCases = [
  { name: 'warm-dry-outdoors', temp: 16, rain: 0, snow: 0, kind: null, wasWorn: false },
  { name: 'cold-outdoors', temp: 4, rain: 0, snow: 0, kind: null, wasWorn: false },
  { name: 'hysteresis-still-worn', temp: 11.5, rain: 0, snow: 0, kind: null, wasWorn: true },
  { name: 'hysteresis-not-worn', temp: 11.5, rain: 0, snow: 0, kind: null, wasWorn: false },
  { name: 'warm-rain-outdoors', temp: 18, rain: 0.6, snow: 0, kind: 'rain', wasWorn: false },
  { name: 'snow-outdoors', temp: -2, rain: 0, snow: 0.5, kind: 'snow', wasWorn: false },
].map((c) => ({ ...c, worn: OUTER.outerWeather(c, c.wasWorn) }));

const exprCases = [
  { name: 'smile-wave', cues: { wave: 1 }, dt: 0.5 },
  { name: 'surprise-scream', cues: { react: 'scream' }, dt: 0.5 },
  { name: 'grimace-run', cues: { run: 1 }, dt: 0.5 },
  { name: 'grimace-mutes-smile', cues: { wave: 1, run: 1 }, dt: 0.5 },
].map((c) => {
  const s = FACE.newFace();
  FACE.stepFace(s, c.dt, c.cues);
  return { ...c, goal: roundObj(FACE.faceGoal(c.cues, 0)), after: roundObj({ smile: s.smile, surprise: s.surprise, grimace: s.grimace }) };
});

const breathCases = (() => {
  const cold = [-10, -6, 0, 6, 12].map((temp) => ({ temp, clear: round6(BREATH.coldness(temp, null)), snow: round6(BREATH.coldness(temp, 'snow')) }));
  const s = BREATH.newBreath(0);
  let exhales = 0;
  for (let i = 0; i < 120; i++) exhales += BREATH.stepBreath(s, 0.25, 1); // 30 s full run
  const ch = CHEST.chestBreath(s, 1);
  return {
    cold,
    after30sRun: { heat: round6(s.heat), flush: round6(s.flush), sheen: round6(s.sheen), drive: round6(s.drive), exhales,
      chest: round6(ch.chest), belly: round6(ch.belly), shoulder: round6(ch.shoulder) },
    waveSamples: [0, 0.225, 0.45, 0.725, 0.95].map((p) => ({ phase: p, wave: round6(CHEST.breathWave(p)) })),
  };
})();

const out = {
  formatVersion: 1,
  what: 'Avatar gaze, blink, facial expressions, talking, breathing, exertion, wetness/snow and outerwear parameters from the web (#2671). Written by tools/unreal-engine/avatar-life.mjs.',
  blink: C.AVATAR_BLINK,
  gaze: C.AVATAR_GAZE,
  lids: {
    eyeAt: C.AVATAR_FACE.eye.at,
    eyeRadius: C.AVATAR_FACE.eye.r,
    eyeScale: C.AVATAR_FACE.eye.scale,
    warpWidth: C.AVATAR_FACE.warp.width,
    upper: C.AVATAR_SURFACE.eye.upper,
    lower: C.AVATAR_SURFACE.eye.lower,
    scleraBase: C.AVATAR_SURFACE.eye.scleraBase,
    scleraRound: C.AVATAR_SURFACE.eye.scleraRound,
    close: C.AVATAR_LIDS.blink.close,
    fold: C.AVATAR_LIDS.blink.fold,
    foldLower: C.AVATAR_LIDS.blink.foldLower,
    push: C.AVATAR_LIDS.blink.push,
    lashRoot: C.AVATAR_LIDS.lash.root,
    lashDown: C.AVATAR_LIDS.lash.down,
    lashFlip: C.AVATAR_LIDS.lash.flip,
    lidThick: C.AVATAR_LIDS.lid.thick,
    lidCorner: C.AVATAR_LIDS.lid.corner,
  },
  expr: C.AVATAR_EXPR,
  mouth: C.AVATAR_MOUTH,
  talk: C.AVATAR_TALK,
  breath: C.AVATAR_BREATH,
  chest: C.AVATAR_CHEST,
  // #2348: the wind on long hair, the bun and the hem (src/avatarwind.js round src/sitewind.js siteWindOffset; the
  // weights of src/avatarsway.js swayGLSL). The springs between are not carried: the wind is far slower than they are.
  wind: {
    groups: C.AVATAR_WIND, ease: C.AVATAR_WIND.ease, powerEase: C.SITE_WIND.easeSeconds, power: C.WIND.power,
    site: (({ lean, side, harmonic, gust, phase, maxDisplacement, crown }) => ({ lean, side, harmonic, gust, phase, max: maxDisplacement, flutterFreq: crown.flutterFreq, flutterCap: crown.flutterCap }))(C.SITE_WIND),
    hairY: C.AVATAR_HAIR.centre[1], bun: [C.AVATAR_HAIR.bunAt[1], C.AVATAR_HAIR.bunAt[2]], hairDepth: C.AVATAR_SWAY.hairDepth,
    bunRadius: C.AVATAR_SWAY.bunRadius, hemFade: C.AVATAR_SWAY.hemFade,
  },
  // #2348: the springs of the same groups, driven by the figure's own motion (src/avatarsway.js; AVATAR_SWAY)
  sway: C.AVATAR_SWAY,
  // #2348: the skirt / dress flaring out with the hem's spring (src/avatarskirt.js skirtGLSL: the thighs' share `ramp` /
  // the hips' bind height, the gain `sway`). The drape on a flexed thigh is not carried.
  skirt: { ramp: C.AVATAR_SKIRT.ramp, sway: C.AVATAR_SKIRT.sway },
  // #2348: the flyaway hairs (src/avatarflyaway.js; AVATAR_FLYAWAY): the strands' half-width [root, tip] m, the fade
  // [from, to] m, the flutter on the hair's spring, the hair centre (head frame, m; its bind is bind.head + centre).
  // `bake` m: avatar-parts.mjs stands each side of a strand this far off its centre line (Unreal drops zero-area triangles).
  // Not carried: the web's least drawn width (minPx; Unreal's temporal AA resolves a sub-pixel strand as the web's
  // alpha-to-coverage does) and the backlit rim (Unreal's own sun lights the hair).
  flyaway: { width: C.AVATAR_FLYAWAY.width, fade: C.AVATAR_FLYAWAY.fade, flutter: C.AVATAR_FLYAWAY.flutter, centre: C.AVATAR_HAIR.centre, bake: 0.00005 },
  wet: { ...C.AVATAR_WET, snowColorHex: hex(C.AVATAR_WET.snowColor), snowColorLinear: srgbLinear(C.AVATAR_WET.snowColor) },
  outer: {
    coldBelow: C.AVATAR_OUTERWEAR.coldBelow,
    warmAbove: C.AVATAR_OUTERWEAR.warmAbove,
    rainMin: C.AVATAR_OUTERWEAR.rainMin,
    takeOffDelay: C.AVATAR_OUTERWEAR.takeOffDelay,
    jacketColours,
    coatColours,
  },
  bind: {
    head: [round6(headBind.x), round6(headBind.y), round6(headBind.z)],
    torso: [round6(torsoBind.x), round6(torsoBind.y), round6(torsoBind.z)],
    hips: [round6(hipsBind.x), round6(hipsBind.y), round6(hipsBind.z)],
    faceParts: Object.fromEntries(['head', 'eye', 'iris', 'nose', 'ear', 'brow', 'hair', 'cowlHide'].map((k) => [k, FACE_PART[k]])),
  },
  reference: { gazeCases, blinkTrace, wetCases, outerCases, exprCases, breathCases },
};

const text = JSON.stringify(out, null, 2) + '\n';
if (check) {
  const old = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (old !== text) {
    console.error('avatar-life: tools/unreal-engine/avatar-life.json is stale; run node tools/unreal-engine/avatar-life.mjs');
    process.exit(1);
  }
  console.log('avatar-life: avatar-life.json matches the web');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`avatar-life: wrote ${path.relative(ROOT, OUT)}`);
}
