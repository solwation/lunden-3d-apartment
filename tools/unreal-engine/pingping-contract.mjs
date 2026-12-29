// #3348: hugging Pingping (src/pingping.js #269, main.js pingping.onHug) in the Windows game. Writes
// pingping-contract.json from src/config.js PINGPING and the lines of src/pingping.js, src/main.js, src/things.js and
// src/audio.js the port follows: the hug's timing, pull and squash, the hearts, the squeak and the plush sounds, the
// prompt and the stats key. Lengths are web metres in the camera's frame (x right, y up, -z ahead) or Pingping's own (x
// across, y up, z out of his front); build_pingping.py turns them into Unreal centimetres. Pingping himself is the
// export's carry item `furn_pingping` (export-home-things.js). `node tools/unreal-engine/pingping-contract.mjs --check`
// fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { PINGPING as P, PLAYER } from '../../src/config.js';
import { settleSources } from './contract-sources.mjs';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/pingping.js', 'src/main.js', 'src/things.js', 'src/audio.js', 'src/config.js', 'tools/unreal-engine/pingping-contract.mjs'];
const sources = Object.fromEntries(files.map(path => [path, hash(read(path))]));

// The lines the port follows; a change there must be looked at again.
const LINES = {
  'src/pingping.js': [
    "placeVerb: 'sätta ner', cooldown: P.hugTime * 0.7, hugT: 1, hugs: 0,",
    "get useLabel() { return 'Krama'; }",
    "onTake() { sfx.plush(this.where()); }",
    "onPut() { this.hugT = 1; this.model.scale.set(1, 1, 1); sfx.plush(this.where()); }",
    "sfx.squeak(this.where());",
    "this.hearts.burst(this.where().add(new THREE.Vector3(0, P.h * 0.75, 0)));",
    "const k = this.hugT < 1 ? Math.sin(Math.PI * this.hugT) : 0, h = P.held;",
    "this.model.position.set(h.x, h.y + 0.02 * k, h.z + P.pull * k);",
    "this.model.scale.set(1 + P.squash * 0.35 * k, 1 - P.squash * 0.2 * k, 1 - P.squash * k);",
    "if (this.hugT < 1) this.hugT = Math.min(1, this.hugT + dt / P.hugTime);",
    "this.hearts = new Hearts(scene, P.hearts);",
    "this.points = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.045 * scale, map: heartTexture(), vertexColors: true, transparent: true,",
    "const a = i * 2.39996, r = (0.05 + Math.random() * 0.1) * this.k;",
    "soft: true, // can go down on a bed or a sofa too",
    "discoverCreature('figure:pingping', 'hug'); this.onHug?.();"],
  'src/main.js': [
    "if (pingping) pingping.onHug = () => bump('pingpingHugs');",
    "&& (item.soft || !h.object.userData.soft)); // a bed / a sofa only for a plush toy (#269)",
    "const own = heldItem()?.useLabel && !heldItem().useAlt && !heldItem().clickIsUse ? ` · högerklick: ${heldItem().useLabel.toLowerCase()}` : ''; // (#443)"],
  'src/audio.js': [
    "  plush(pos) {\n    if (!ready()) return;\n    const t = ctx.currentTime, d = out(pos, 0.8);\n    noise(t, 0.16, d, { type: 'lowpass', freq: 900, gain: 0.18, attack: 0.02 });\n    tone(t, 0.1, d, { type: 'sine', from: 140, to: 80, gain: 0.08 });\n  },",
    "  squeak(pos) {\n    if (!ready()) return;\n    const t = ctx.currentTime, d = out(pos, 0.9);\n    noise(t, 0.3, d, { type: 'lowpass', freq: 700, gain: 0.16, attack: 0.08 });\n    const p = 0.92 + Math.random() * 0.16;\n    tone(t + 0.12, 0.11, d, { type: 'triangle', from: 950 * p, to: 1500 * p, gain: 0.09 });\n    tone(t + 0.26, 0.16, d, { type: 'triangle', from: 1150 * p, to: 1900 * p, gain: 0.08 });\n  },"],
};
for (const [file, lines] of Object.entries(LINES)) {
  const text = read(file);
  for (const line of lines) if (!text.includes(line)) throw new Error(`${file} no longer says: ${line} (update pingping-contract.mjs and build_pingping.py)`);
}

const r6 = v => Math.round(v * 1e6) / 1e6;
const contract = {
  formatVersion: 1,
  sources,
  id: 'furn_pingping',
  // the hug (Pingping.onUse / tick / update): hugT runs 0 -> 1 over hugTime s; k = sin(pi hugT); he moves up 0.02 k and
  // towards the camera pull k (the camera's +z), and scales (1 + squash 0.35 k, 1 - squash 0.2 k, 1 - squash k) on his
  // own x, y, z; a new hug only after cooldown s (Holdable.use)
  hug: { time: P.hugTime, cooldown: r6(P.hugTime * 0.7), pull: P.pull, lift: 0.02, squash: P.squash, across: 0.35, up: 0.2, depth: 1 },
  held: { ...P.held },
  height: P.h,
  // the hearts (Hearts(scene, P.hearts) at scale 1): from his position 0.75 of his height up; life 1.6 s, 0.03 s apart,
  // a point 0.045 x tan(fov / 2) m high (as export-paddock-ponies.js heartCm)
  hearts: { count: P.hearts, at: 0.75, scale: 1, life: 1.6, stagger: 0.03, heartCm: r6(0.045 * Math.tan(PLAYER.fov * Math.PI / 360) * 100) },
  // sfx.squeak and sfx.plush (out(pos, 0.9) / out(pos, 0.8)): baked by build_pingping.py
  sounds: {
    squeak: { gain: 0.9, noise: { duration: 0.3, type: 'lowpass', freq: 700, gain: 0.16, attack: 0.08 }, pitch: [0.92, 1.08],
      tones: [{ at: 0.12, duration: 0.11, from: 950, to: 1500, gain: 0.09 }, { at: 0.26, duration: 0.16, from: 1150, to: 1900, gain: 0.08 }] },
    plush: { gain: 0.8, noise: { duration: 0.16, type: 'lowpass', freq: 900, gain: 0.18, attack: 0.02 },
      tones: [{ at: 0, duration: 0.1, from: 140, to: 80, gain: 0.08, type: 'sine' }] },
  },
  texts: { prompt: 'Högerklick: krama', padPrompt: 'LT: krama' },
  open: { key: 'RightMouseButton', pad: 'Gamepad_LeftTrigger' },
  stats: { hugs: 'pingpingHugs' },
  // #3383: every hug records the action on his Djurbok card (discoverCreature: seen and found, the hug counted)
  card: { id: 'figure:pingping', action: 'hug' },
  // #3383: `soft`: he may be put down on the soft tops (the beds and sofas among world.cupSurfaces, main.js), which the
  // hard-top things skip; build_hand.py appends those tops (the export's indoorCats.carry.soft) to the hand's
  soft: true,
};

const output = new URL('./pingping-contract.json', import.meta.url);
let stored = '';
try { stored = fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n'); } catch {}
const bytes = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/pingping-contract.mjs', ['src/main.js']), null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== bytes) throw new Error('Pingping contract is out of date: run node tools/unreal-engine/pingping-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`pingping-contract: hug ${P.hugTime} s, ${P.hearts} hearts, pull ${P.pull} m, squash ${P.squash}`);
