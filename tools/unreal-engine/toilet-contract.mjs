// #3346: the toilet's lid, flush and paper (src/toilet.js #155/#321, src/toiletpaper.js #426) for the Windows game.
// Writes toilet-contract.json from src/config.js TOILET, TOILET_PAPER and TOWEL_HOOKS.hook (the holder's steel) and the
// lines of src/toilet.js, src/toiletpaper.js and src/main.js the port follows. All lengths are web metres in the toilet's
// own frame (x along its wall, y up from its floor, z out of the wall; toilet.js `Toilet`, toiletpaper.js `Holder`);
// build_toilet.py turns them into Unreal centimetres. The toilet itself (porcelain, button, water, the lid on its hinge)
// is the export's `int_toalettlocket_*` node with its parts. `node tools/unreal-engine/toilet-contract.mjs --check` fails
// when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { TOILET as T, TOILET_PAPER as C, TOWEL_HOOKS } from '../../src/config.js';
import { settleSources } from './contract-sources.mjs';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/toilet.js', 'src/toiletpaper.js', 'src/config.js', 'tools/unreal-engine/toilet-contract.mjs'];
const sources = Object.fromEntries(files.map(path => [path, hash(read(path))]));

// The lines the port follows; a change there must be looked at again.
const LINES = {
  'src/toilet.js': [
    'this.t += Math.sign(target - this.t) * Math.min(Math.abs(target - this.t), dt * 2.5);',
    'this.hinge.rotation.x = -e * THREE.MathUtils.degToRad(93); // rests just short of the tank',
    "const pick = at(new THREE.Mesh(new THREE.BoxGeometry(T.width * 0.8, 0.06, T.tankDepth + 0.02), new THREE.MeshBasicMaterial()), 0, T.tankHeight + 0.03, T.tankDepth / 2);",
    'if (!this.ready) return false;',
    'this.button.position.y = this.buttonY - (secs < 0.35 ? 0.004 : 0); // the button stays down a moment',
    'const k = this.t < 0.15 ? this.t / 0.15 : 1 - (this.t - 0.15) / 0.85;',
    'this.setLevel(F.drop * Math.max(0, k));',
    'this.pool.scale.set(a * s * 1.02, 1, b * s * 1.02);'],
  'src/toiletpaper.js': [
    "get blocked() { return !!heldItem() || self.left <= 0 || self.hang >= C.hang; },",
    "get blockedText() { return heldItem() ? pack.busyText() : self.left <= 0 ? 'Rullen är slut' : 'Riv av pappret först'; },",
    "busyText() { return heldItem() === this.wad ? 'Släng pappret i toaletten först' : undefined; }",
    'get hang() { return Math.round((this.to - C.tail) / C.sheet); }',
    'this.from = this.len; this.to = this.to + C.sheet; this.anim = C.pullTime;',
    'targets() { return this.hang >= 1 && this.anim <= 0 ? [this.rollTarget, this.stripTarget] : [this.rollTarget]; }',
    "if (!t.isOpen) { t.toggle(); sfx.lid(t.object.position, true); }",
    'if (t.flush.toggle()) this.onFlush?.(t.flush);',
    'if (this.sink === 0 && f.t < 1) this.sink = 0.001; // the flush has started: it swirls away',
    'const a = this.sink * 9, r = 0.04 * (1 - k);',
    'this.model.position.set(pool.x + Math.cos(a) * r, pool.y + this.model.scale.x * 0.4 - 0.06 * k, pool.z + Math.sin(a) * r);',
    'this.model.scale.setScalar(Math.max(0.001, this.model.scale.x * (1 - dt * 1.2)));',
    'if (k >= 1) { this.hide(); this.pack.onThrown?.(this.sheets); }',
    "this.model.position.copy(t.flush.pool.getWorldPosition(new THREE.Vector3())).y += this.model.scale.x * 0.4;",
    'this.model.scale.setScalar(C.wad[0] + (C.wad[1] - C.wad[0]) * Math.min(1, (sheets - 1) / (C.hang - 1)));'],
  'src/main.js': [
    "else if (thing.kind === 'flush') { if (thing.toggle()) bump('flushes', 1, idOf(thing)); } // the toilet's flush button (#155)",
    "if (thing.isOpen) bump('lids', 1, idOf(thing));",
    "Object.assign(toiletPaper, { onFlush: (f) => bump('flushes', 1, idOf(f)), onThrown: () => bump('toiletPaper') });"],
};
for (const [file, lines] of Object.entries(LINES)) {
  const text = read(file);
  for (const line of lines) if (!text.includes(line)) throw new Error(`${file} no longer says: ${line} (update toilet-contract.mjs and build_toilet.py)`);
}

const r6 = v => Math.round(v * 1e6) / 1e6;
const v3 = (x, y, z) => [r6(x), r6(y), r6(z)];

// The water surface while it flushes (Flush.setLevel): `drop` m below its rest level it sits at the bowl profile's
// height there, scaled to the bowl (profileAt). Sampled every 5 mm; the profile's rings fall on those steps, so a
// linear interpolation between the samples is the web's own.
function profileAt(dy) {
  const P = T.bowl.profile;
  for (let i = 1; i < P.length; i++) {
    if (dy >= P[i][0]) {
      const [y0, s0, z0] = P[i - 1], [y1, s1, z1] = P[i];
      const k = (dy - y0) / (y1 - y0);
      return { s: s0 + (s1 - s0) * k, dz: z0 + (z1 - z0) * k };
    }
  }
  const l = P[P.length - 1];
  return { s: l[1], dz: l[2] };
}
const STEP = 0.005, F = T.bowl.flush, rest = profileAt(T.bowl.waterDy);
const poolSamples = Array.from({ length: Math.round(F.drop / STEP) + 1 }, (_, i) => {
  const drop = i * STEP, p = profileAt(T.bowl.waterDy - drop);
  return { drop: r6(drop), scale: r6(p.s / rest.s), dz: r6(p.dz - rest.dz) };
});

// The holder (toiletpaper.js Holder): the plate on the tiles, the post out of the wall, the rod along it with its
// knuckle and flat tip, and the roll on the rod; `cylinder` axes are the web's local axis of the cylinder.
const R = C.roll, s = C.side, out = C.wall, ax = s + C.dir * (C.rod / 2 + 0.01), az = out + C.arm;
const holder = [
  { part: 'plate', shape: 'cylinder', axis: 'z', radius: C.plate, length: 0.007, at: v3(s, C.y, out + 0.0035), material: 'steel' },
  { part: 'post', shape: 'cylinder', axis: 'z', radius: 0.006, length: C.arm, at: v3(s, C.y, out + C.arm / 2), material: 'steel' },
  { part: 'rod', shape: 'cylinder', axis: 'x', radius: 0.0055, length: C.rod, at: v3(s + C.dir * C.rod / 2, C.y, az), material: 'steel' },
  { part: 'knuckle', shape: 'sphere', radius: 0.0075, at: v3(s, C.y, az), material: 'steel' },
  { part: 'tip', shape: 'cylinder', axis: 'x', radius: 0.0075, length: 0.006, at: v3(s + C.dir * (C.rod - 0.003), C.y, az), material: 'steel' },
];

const hex = n => n.toString(16).padStart(6, '0');
const contract = {
  formatVersion: 1, sources,
  toilet: {
    width: T.width, depth: T.depth, seatHeight: T.seatHeight, tankHeight: T.tankHeight, tankDepth: T.tankDepth,
    refill: T.refill, // s until the tank can flush again (Flush.toggle / ready)
    lid: { degrees: 93, rate: 2.5 }, // Toilet.update: towards the target at 2.5 per s, smoothstep, hinge.rotation.x = -e * 93°
    button: { dip: 0.004, seconds: 0.35 }, // Flush.update: the button stays down 4 mm for 0.35 s
    // Flush.update: the water drains for the first `drainUntil` of the refill and comes back over the rest
    flush: { drop: F.drop, drainUntil: 0.15, sampleStep: STEP, pool: poolSamples },
    // E boxes: the flush button's invisible box over the tank (`pick`) and, for the lid, the whole toilet (the web picks
    // the whole group; here a box round it below the button's box)
    flushBox: { centre: v3(0, T.tankHeight + 0.03, T.tankDepth / 2), size: v3(T.width * 0.8, 0.06, T.tankDepth + 0.02) },
    bodyBox: { centre: v3(0, T.tankHeight / 2, T.depth / 2), size: v3(T.width, T.tankHeight, T.depth) },
  },
  paper: {
    sheets: C.sheets, sheet: C.sheet, tail: C.tail, hang: C.hang, pullTime: C.pullTime, swirl: C.swirl,
    roll: { width: R.w, radius: R.r, core: R.core, hole: R.core - 0.003, axis: v3(ax, C.y, az) },
    holder,
    // the strip from the roll's front down `len` (shape()): width, and its gap off the paper
    strip: { width: r6(R.w - 0.002), gap: 0.0015 },
    rollBox: { centre: v3(ax, C.y, az + 0.01), size: v3(R.w + 0.03, 2 * R.r + 0.03, 2 * R.r + 0.04) },
    stripBox: { width: r6(R.w + 0.01), depth: 0.04 },
    // the wad: radius by the sheets crumpled (Wad.take), held at `held` in the camera's frame (x right, y up, -z ahead),
    // floating `float` x its radius over the water, then swirling away (Wad.update)
    wad: { radius: [...C.wad], held: [...C.held], float: 0.4, spin: 9, swirlRadius: 0.04, sink: 0.06, shrink: 1.2 },
    colours: { steel: hex(TOWEL_HOOKS.hook.color), steelMetalness: TOWEL_HOOKS.hook.metalness, steelRoughness: TOWEL_HOOKS.hook.roughness,
      paper: 'fbfaf6', paperRoughness: 0.95, card: 'b38b5d', cardRoughness: 0.9, hole: '2a2520', holeRoughness: 1 },
  },
  texts: { wadFirst: 'Släng pappret i toaletten först', empty: 'Rullen är slut', tearFirst: 'Riv av pappret först' },
  // main.js: `lids` when E opens a lid, `flushes` per flush (E on the button, or the paper thrown in), `toiletPaper` when
  // the thrown paper has swirled away
  stats: { lid: 'lids', flush: 'flushes', paper: 'toiletPaper' },
};

const output = new URL('./toilet-contract.json', import.meta.url);
let stored = '';
try { stored = fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n'); } catch {}
const bytes = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/toilet-contract.mjs'), null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== bytes) throw new Error('Toilet contract is out of date: run node tools/unreal-engine/toilet-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`toilet-contract: refill ${T.refill} s, ${poolSamples.length} water samples, ${C.sheets} sheets of ${C.sheet} m, ${holder.length} holder parts`);
