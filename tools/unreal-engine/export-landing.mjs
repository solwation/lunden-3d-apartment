// #2719: the web's landing feedback for the Unreal port, read from the web's own modules (never typed in by hand).
// Writes tools/unreal-engine/landing-params.json, which tools/unreal-engine/python/build_landing.py turns into
// BPC_LundenLanding's variable defaults and baked sounds, and which tests/test_landing.py checks the component against.
//
// It stores src/config.js FALL and AVATAR_JUMP.cameraDip, the eye's ease rate (src/player.js settleEye, a literal),
// the red cover of a survived hurt (src/fall.js paint, literals), hashes of src/audio.js sfx.landing and sfx.ouch (the
// Python baker transcribes both, so a changed web sound makes --check fail) and the answers of the web's own
// Fall.land / Fall.hurt for a set of drops: the eye dip, the landing sound's strength, the damage request, the "Aj!"
// and the jolt. The drops are free drops (gap = drop), the only falls Unreal's CharacterMovement makes.
//
//   THREE_DIR=<node_modules/three> node tools/unreal-engine/export-landing.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'landing-params.json');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) {
  console.error(`export-landing: three.js not found at ${three} (set THREE_DIR)`); process.exit(2);
}
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };

const src = (f) => pathToFileURL(path.join(root, 'src', f)).href;
const text = (f) => fs.readFileSync(path.join(root, 'src', f), 'utf8').replace(/\r\n/g, '\n'); // (a Windows checkout has CRLF)
const { FALL, AVATAR_JUMP, PLAYER } = await import(src('config.js'));
const { Fall } = await import(src('fall.js'));
const { sfx } = await import(src('audio.js'));

const fail = (what) => { console.error(`export-landing: ${what} not found`); process.exit(3); };
const need = (re, file, what) => re.exec(text(file)) ?? fail(`${file} ${what}`);
// settleEye: this.eyeY += (target - this.eyeY) * Math.min(1, dt * 14)
const ease = need(/settleEye\(dt\) \{[\s\S]*?this\.eyeY \+= \(target - this\.eyeY\) \* Math\.min\(1, dt \* ([\d.]+)\);/, 'player.js', 'settleEye ease');
// paint: a survived hurt fades rgba(150, 0, 0, a) in to `alpha` over red and out over back
const paint = need(/if \(!this\.fatal\) \{[\s\S]*?a = t < F\.red \? ([\d.]+) \* t \/ F\.red : ([\d.]+) \* Math\.max\(0, 1 - \(t - F\.red\) \/ F\.back\);\s*s\.background = `rgba\((\d+), 0, 0,/, 'fall.js', 'paint of a survived hurt');
if (paint[1] !== paint[2]) fail('fall.js paint: one alpha for the fade in and out');
// The two sounds' bodies: build_landing.py transcribes them; a changed body changes the hash and fails --check.
const body = (name) => {
  const m = new RegExp(`\\n  ${name}\\([^)]*\\) \\{\\n([\\s\\S]*?)\\n  \\},\\n`).exec(text('audio.js')) ?? fail(`audio.js sfx.${name}`);
  return { sha256: crypto.createHash('sha256').update(m[1]).digest('hex'), lines: m[1].split('\n').length };
};

// The web's own answers: a stand-in player, camera and cover; the sounds recorded instead of played.
let heard = [];
sfx.landing = (k = 1) => heard.push(['landing', k]);
sfx.ouch = () => heard.push(['ouch']);
const cover = () => ({ hidden: true, style: {}, querySelector: () => ({ innerHTML: '', hidden: true }) });
function answer(drop) {
  const player = { eyeY: 0, pos: { y: 0 }, keys: new Set(), suit: null };
  const camera = { position: { y: PLAYER.eye } };
  let requested = null;
  const fall = new Fall({ el: cover(), player, camera, onHurt: () => {}, onDamage: (d) => { requested = d; } });
  heard = [];
  const result = fall.land(drop, drop);
  const out = { drop, result, eyeDip: r6(-player.eyeY), sounds: heard, damageRequested: requested !== null };
  if (result === 'hurt') { // Combat's confirmed answer: survived; then the jolt's lowest eye
    heard = [];
    fall.resolve({ dead: false });
    fall.update(FALL.red * 0.5);
    out.onConfirm = { sounds: heard, joltEye: r6(camera.position.y - PLAYER.eye) };
  }
  return out;
}
const r6 = (v) => (typeof v === 'number' ? Math.round(v * 1e6) / 1e6 + 0 : v);
const drops = [0, 0.2, 0.34, 0.35, 0.5, 0.9, 1, 1.01, 1.5, 2, 2.5, 3, 3.01, 4.5, 6, 6.5];

const data = {
  formatVersion: 1,
  kind: 'lunden-landing-params',
  generator: 'tools/unreal-engine/export-landing.mjs',
  owner: '#2719',
  units: 'web units: metres, seconds, 1/s; build_landing.py converts lengths to centimetres',
  fall: Object.fromEntries(['soft', 'free', 'hurt', 'fatal', 'maxReport', 'ackMs', 'dip', 'jolt', 'red', 'back'].map((k) => [k, FALL[k]])),
  cameraDip: { ...AVATAR_JUMP.cameraDip },
  eyeEase: Number(ease[1]),
  hurtCover: { alpha: Number(paint[1]), red: Number(paint[3]) / 255 },
  sounds: { landing: body('landing'), ouch: body('ouch'),
    about: 'src/audio.js sfx.landing(k) and sfx.ouch(); build_landing.py bakes landing at k = 0, 0.1 .. 0.5 (an ordinary soft landing) and 1 (a hurt), and the ouch' },
  cases: drops.map(answer),
  source: 'src/fall.js Fall.land / resolve / update, src/player.js settleEye, src/config.js FALL and AVATAR_JUMP.cameraDip, src/audio.js sfx.landing / sfx.ouch',
};

const json = JSON.stringify(data, (_, v) => r6(v), 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8') : '';
  if (have !== json) { console.error('export-landing: landing-params.json is stale (run export-landing.mjs)'); process.exit(1); }
  console.log('export-landing: landing-params.json is current');
} else {
  fs.writeFileSync(OUT, json);
  console.log(`export-landing: wrote ${path.relative(root, OUT)} (${data.cases.length} cases)`);
}
