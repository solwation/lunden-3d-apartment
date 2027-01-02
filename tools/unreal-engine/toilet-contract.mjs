// #3346: the toilet's lid, flush and paper (src/toilet.js #155/#321, src/toiletpaper.js #426) for the Windows game.
// Writes toilet-contract.json from src/config.js TOILET, TOILET_PAPER and TOWEL_HOOKS.hook (the holder's steel) and the
// lines of src/toilet.js, src/toiletpaper.js and src/main.js the port follows. All lengths are web metres in the toilet's
// own frame (x along its wall, y up from its floor, z out of the wall; toilet.js `Toilet`, toiletpaper.js `Holder`);
// build_toilet.py turns them into Unreal centimetres. The toilet itself (porcelain, button, water, the lid on its hinge)
// is the export's `int_toalettlocket_*` node with its parts. `node tools/unreal-engine/toilet-contract.mjs --check` fails
// when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { TOILET as T, TOILET_PAPER as C, TOWEL_HOOKS, HAVBACK, ITEMS } from '../../src/config.js';
import { settleSources } from './contract-sources.mjs';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const files = ['src/toilet.js', 'src/toiletpaper.js', 'src/config.js', 'src/interior.js', 'src/keep.js', 'tools/unreal-engine/toilet-contract.mjs'];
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
    'this.pool.scale.set(a * s * 1.02, 1, b * s * 1.02);',
    // #3382: the water seen while it flushes (#321): the swirl on the surface and the sheet running down the bowl
    'const sheet = at(new THREE.Mesh(bowlGeo(ha, hb, 0.003, T.bowl.waterDy - 0.02), run), 0, rimY, bowlZ);',
    'const run = secs < 0.25 ? secs / 0.25 : Math.max(0, 1 - (secs - F.run) / 1.2);',
    'rm.opacity = 0.85 * Math.min(1, run);',
    'rm.alphaMap.offset.y += dt * F.runSpeed * (0.4 + 0.6 * run);',
    'this.sheet.visible = run > 0 && this.t < 1;',
    'wm.emissiveMap.rotation -= dt * F.spin * (0.3 + 0.7 * sw);',
    'wm.emissiveIntensity = this.t < 1 ? 0.55 * Math.min(1, secs / 0.2) * sw : 0;',
    "const r = 8 + k * 2, th = arm * (Math.PI * 2 / 5) + k * 0.075;",
    'const x = rnd() * w, len = h * (0.4 + rnd() * 0.6), y = rnd() * h, lw = 2 + rnd() * 4;'],
  'src/toiletpaper.js': [
    // #3096: the strip's emboss and perforation (paperTexture)
    'const n = 64, c = document.createElement(\'canvas\'); c.width = c.height = n;',
    'for (let j = 4; j < n; j += 8) for (let i = 4 + ((j >> 3) & 1) * 4; i < n; i += 8) { // a quilted emboss',
    "g.fillStyle = 'rgba(0,0,0,0.05)'; g.beginPath(); g.arc(i, j, 2, 0, Math.PI * 2); g.fill();",
    "g.fillStyle = 'rgba(0,0,0,0.14)';",
    "for (let i = 0; i < n; i += 4) g.fillRect(i, 0, 2, 1); // the perforation at the sheet's edge",
    'this.stripMap.repeat.set(1, this.len / C.sheet);',
    'this.stripMap.offset.y = -this.len / C.sheet; // the perforations stay put on the paper as it grows',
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
    'this.model.scale.setScalar(C.wad[0] + (C.wad[1] - C.wad[0]) * Math.min(1, (sheets - 1) / (C.hang - 1)));',
    // #3382: the spare rolls in the HAVBÄCK and swapping a spent roll for one (#557)
    "const why=h=>{const spare=I.held();return spare?.type!=='toiletRoll'?'Hämta en reservrulle i högskåpet':spare.amount<=0?'Papphylsan är tom':h.left>0?'Använd upp rullen först':h.hang>0?'Riv av pappret först':h.anim>0?'Vänta tills pappret dragits ut':null;};"],
  'src/interior.js': [
    'const F = frame(B, r, \'n\'), yb = y0 + H.bottom, yt = yb + H.h, t = 0.016;',
    'const hw=H.w/2-t-.004,zb=-H.d+.012;',
    'door.toiletRolls={matrix:frameMatrix(F.dir,new THREE.Vector3(x,y0,z)),positions:[[-hw+.06,levels[0][0],zb+.07],[-hw+.06,levels[0][0],zb+.185],[-hw+.175,levels[0][0],zb+.07],[-hw+.06,levels[0][0]+.1,zb+.07],[-hw+.06,levels[0][0]+.1,zb+.185]]};'],
  'src/keep.js': [
    "const NOT_OPENABLE = new Set(['coffee', 'hob', 'hood', 'flush', 'grill', 'microwave']); // on/off things in world.lids: their own parts"],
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

// #3382: the flush's water (#321) in the toilet's frame. The sheet running down the bowl is toilet.js bowlGeo(ha, hb,
// 0.003, waterDy - 0.02) at (0, rimY, bowlZ): rings [dy, x half axis, z half axis, dz, v] (48 segments, uv u = j / 48);
// its alpha map is runlets(): 40 streaks drawn from the same seeded random numbers as the web's canvas (128 px square,
// repeated 4 x 1 and scrolled down), then a 0.12 film. The swirl is swirl()'s 256 px canvas on the water's unit disc.
const bowlZ = T.tankDepth + (T.depth - T.tankDepth) / 2 - 0.02, rimY = T.seatHeight - 0.06;
const ha = (T.width / 2) * 0.72, hb = ((T.depth - T.tankDepth) / 2 + 0.01) * 0.72 * 0.95, inset = 0.003;
const runRings = T.bowl.profile.filter(r => r[0] >= T.bowl.waterDy - 0.02 - 1e-6);
const rings = runRings.map(([dy, sc, dz], i) => [r6(dy), r6(Math.max(0, ha * sc - inset)), r6(Math.max(0, hb * sc - inset)), r6(dz),
  r6(1 - i / (runRings.length - 1))]);
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const streaks = Array.from({ length: 40 }, () => {
  const x = rnd() * 128, len = 128 * (0.4 + rnd() * 0.6), y = rnd() * 128, lw = 2 + rnd() * 4, a = 0.7 + rnd() * 0.3;
  return [r6(x), r6(y), r6(len), r6(lw), r6(a)];
});
// #3382: the spare rolls (#557): interior.js havback() puts five ITEMS.toiletRoll on the HAVBÄCK's bottom at
// door.toiletRolls.positions, in frameMatrix('n', (x, y0, z)): web = (x - lx, y0 + ly, z - lz). (x, z) is the middle of the
// front plane, which is where the door's hinge (measurements.json interaction.storage `högskåpet`, `closed`) stands
// H.w / 2 to the east, and y0 is H.bottom + H.h / 2 under the hinge.
const HT = 0.016, hw = HAVBACK.w / 2 - HT - 0.004, zb = -HAVBACK.d + 0.012, bottom = HAVBACK.bottom + HT;
const spareAt = [[-hw + 0.06, bottom, zb + 0.07], [-hw + 0.06, bottom, zb + 0.185], [-hw + 0.175, bottom, zb + 0.07],
  [-hw + 0.06, bottom + 0.1, zb + 0.07], [-hw + 0.06, bottom + 0.1, zb + 0.185]].map(p => v3(...p));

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
    // #3096: paperTexture(), one canvas a sheet: dots in every other square, a row of holes along the sheet's upper edge
    emboss: { canvas: 64, dot: { step: 8, radius: 2, shade: 0.05 }, perforation: { step: 4, width: 2, height: 1, shade: 0.14 } },
    rollBox: { centre: v3(ax, C.y, az + 0.01), size: v3(R.w + 0.03, 2 * R.r + 0.03, 2 * R.r + 0.04) },
    stripBox: { width: r6(R.w + 0.01), depth: 0.04 },
    // the wad: radius by the sheets crumpled (Wad.take), held at `held` in the camera's frame (x right, y up, -z ahead),
    // floating `float` x its radius over the water, then swirling away (Wad.update)
    wad: { radius: [...C.wad], held: [...C.held], float: 0.4, spin: 9, swirlRadius: 0.04, sink: 0.06, shrink: 1.2 },
    colours: { steel: hex(TOWEL_HOOKS.hook.color), steelMetalness: TOWEL_HOOKS.hook.metalness, steelRoughness: TOWEL_HOOKS.hook.roughness,
      paper: 'fbfaf6', paperRoughness: 0.95, card: 'b38b5d', cardRoughness: 0.9, hole: '2a2520', holeRoughness: 1 },
  },
  // #3382: the flush's water
  water: {
    run: { centre: v3(0, rimY, bowlZ), segments: 48, rings, repeat: 4, canvas: 128, streaks, film: 0.12,
      colour: '6fc0e4', emissive: '2a6f90', roughness: 0.03, opacity: 0.85, rise: 0.25, fade: 1.2, run: F.run, speed: F.runSpeed },
    swirl: { canvas: 256, arms: 5, strokes: 60, step: 2, first: 8, turn: 0.075, arc: 0.12, alpha: 0.75, width: [2, 0.12],
      glow: 0.55, rise: 0.2, swirl: F.swirl, spin: F.spin },
  },
  spares: { cabinet: 'högskåpet', fromHinge: v3(-HAVBACK.w / 2, -(HAVBACK.bottom + HAVBACK.h / 2), 0), at: spareAt,
    held: { at: [...ITEMS.toiletRoll.held.pos], rotation: [...ITEMS.toiletRoll.held.rot] } },
  // #3382: kept in the player's save, as keep.js keeps the lid (an openable world.lids entry) and Items the rolls
  save: { prefix: 'l1007.toilet.', lid: 'lid', used: 'used', hang: 'hang', spares: 'spares' },
  texts: { wadFirst: 'Släng pappret i toaletten först', empty: 'Rullen är slut', tearFirst: 'Riv av pappret först',
    useUp: 'Använd upp rullen först', waitPull: 'Vänta tills pappret dragits ut' },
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
console.log(`toilet-contract: refill ${T.refill} s, ${poolSamples.length} water samples, ${C.sheets} sheets of ${C.sheet} m, ${holder.length} holder parts, ${rings.length} run rings, ${spareAt.length} spares`);
