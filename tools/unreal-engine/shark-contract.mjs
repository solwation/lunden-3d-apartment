// #2965: the weekly shark's bite on swimmers and its catch with the rod, for the Windows game (the web's #1947 shared bite and
// #1769 catch). Writes shark-contract.json from src/config.js SHARK / FISHING / SCORE and checks that the web lines the Windows
// game follows are still there: river_shark_bite.py (BP_LundenRiverSwim) and river_fishing_shark.py (BP_LundenRiverFishing) read
// the JSON; `node tools/unreal-engine/shark-contract.mjs --check` fails when any of those sources changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
process.chdir(fileURLToPath(new URL('../../', import.meta.url))); // (src/shark.js loadSharkModel reads models/shark.glb from here)
const THREE = await import('three');
const { SHARK, FISHING, SCORE } = await import('../../src/config.js');
const { SharkFin, loadSharkModel } = await import('../../src/shark.js');
const { pocketable, restPose } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');

// What the Windows game does after the web; each line must still be in its file.
const LINES = [
  // the bite: in the water (not climbing out), the weekly shark's fin up more than half and within SHARK.attack.shared m
  ['src/sharkhunt.js', 'if (swimming && shared && !this.bitten && this.shark.near(p.pos.x, p.pos.z, A.shared).length) return this.bite(true);'],
  ['src/sharkhunt.js', 'this.bitten = true; // (one bite per swim: the death moves the swimmer out of the water)'],
  ['src/shark.js', 'return o.show > 0.5 && Math.hypot(o.x - x, o.z - z) <= r ?'],
  ['src/main.js', 'sfx.splash(new THREE.Vector3(at.x, at.y, at.z));'],
  ['src/main.js', "fall.hurt(0, true, { html: 'Hajen bet dig …<small>du vaknar på en säker plats utomhus</small>', sound: () => sfx.chew(null, 1.6),"],
  ['src/main.js', "onWake: () => badge('🦈 Hajen tog dig – du lever igen', false) });"],
  // the catch: the shark in the appetite, the short strike, the slip, the room's verdict, the landing
  ['src/fishing.js', 'k = (f.shark ? SHARK.bite : F.species[f.species]?.bite ?? 1) * Math.max(0, 1 - d / F.wait.radius)'],
  ['src/fishing.js', "this.onMessage(`${pick.shark ? 'Något stort nappar!' : 'Napp!'}"],
  ['src/fishing.js', 'if (this.t > (this.bite.shark ? SHARK.strike.window : F.wait.window)) {'],
  ['src/fishing.js', 'if (b.shark && this.rnd() < SHARK.strike.slip) {'],
  ['src/fishing.js', "this.onMessage('Något stort slet sig loss!'); return;"],
  ['src/fishing.js', "if (!ok) { this.misses++; this.onMessage(b.shark ? 'Något stort slet sig loss!' : 'Fisken slet sig loss'); this.state = 'wait'; this.waitT = 0; return; }"],
  ['src/fishing.js', 'const x = p.x + c.nx * side * SHARK.landOff, z = p.z + c.nz * side * SHARK.landOff, y = this.player.groundAt(x, z, p.y + 0.5);'],
  ['src/fishing.js', 'return { at: new THREE.Vector3(x, Number.isFinite(y) && Math.abs(y - p.y) < 1.5 ? y : p.y, z), yaw: Math.round(Math.atan2(c.nz, -c.nx) * 100) / 100 };'],
  ['src/fishing.js', "this.onMessage('En haj! Bara fenan går att bära – resten blir kvar på stranden.');"],
  ['src/fishing.js', '} else if (this.t > F.wait.answer && this.pending) {'],
  ['src/main.js', "onSharkCatch: () => { discoverCreature('fish:shark','catch'); bump('sharkFin'); sfx.pling?.(null, 0.8); },"],
  // the fin (#2355): at most SHARK.keepFins in the world, the oldest one lying about goes; put back it lies at your feet
  ['src/fishing.js', 'if (alive.length > SHARK.keepFins) alive.find((f) => !f.held && f !== heldItem() && !isStowed(f))?.remove();'],
  ['src/fishing.js', 'const fin = this.addFin(this.dropSpot(0.5));'],
  // the harpoon's shark (#2355): the room asked with the spear spot, the fin laid there, the words
  ['src/harpoon.js', 'for (const s of rf.shark?.near(p.x, p.z, H.line + H.hit.shark) ?? []) list.push({ x: s.x, y: waterYAt(s.x, s.z) - 0.3, z: s.z, r: H.hit.shark, shark: true });'],
  ['src/harpoon.js', "else if (!c.ok) this.say(c.kind === 'shark' ? 'Hajen slet sig från harpunen!' : 'Fisken slet sig från harpunen');"],
  ['src/fishing.js', 'if (!sync.catchShark([spot.at.x, spot.at.y, spot.at.z], spot.yaw)) { this.speared = null; done(false, b); }'],
  ['src/fishing.js', "this.onMessage(`Du harpunerade hajen! Fenan ligger ${spot.ashore ? 'på stranden' : 'vid dina fötter'}.`);"],
  // the swimmer's own attacking shark (#1947, src/sharkattack.js, hashed below): its warning and its giving up, blocked while the weekly
  // shark is in the river; the same bite as the weekly shark's
  ['src/main.js', "onWarn: () => badge('🦈 En haj! Simma i land!', false),"],
  ['src/main.js', "onGone: () => badge('Hajen gav upp – du klarade dig', false),"],
  ['src/sharkhunt.js', 'w.dt = dt; w.swimming = swimming && !this.bitten; w.x = p.pos.x; w.z = p.pos.z; w.blocked = shared; w.test = this.test;'],
  ['src/sharkhunt.js', 'for (const k of [1, 0.75]) { const p = pathPoint(s + sign * A.speed * A.warn * k); if (p && swimWater(p.x, p.z)) return p; }'],
];
for (const [file, line] of LINES) if (!read(file).includes(line)) throw new Error(`${file} no longer has: ${line}`);
// (src/main.js, src/fishing.js and src/config.js change often: their lines and numbers are checked above and below, not hashed)
const files = ['src/sharkhunt.js', 'src/shark.js', 'src/sharkattack.js', 'tools/unreal-engine/shark-contract.mjs'];
const sources = Object.fromEntries(files.map((p) => [p, hash(read(p))]));

// #2355 (the web's #1769): the shark fin you carry (src/shark.js SharkFin, a Holdable): the carry row as export-scene.js carryData
// gives one (the pose in the view, how it lies put down, the hand round it), its pick (a sphere of 0.55 x the fin's height
// round 0.4 x its height up: a cube that size here) and SHARK.keepFins. Unreal draws it with the swimming fin's mesh (finGeometry at
// SHARK.fin x 1.15, export-river-shark.js) scaled back by `meshScale`.
if (!(await loadSharkModel())) throw new Error('models/shark.glb did not load: the fin comes from it');
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const fin = new SharkFin(new THREE.Scene(), new THREE.PerspectiveCamera(), { dropSpot: () => new THREE.Vector3() }, new THREE.Vector3());
fin.model.position.set(0, 0, 0); fin.model.quaternion.identity(); fin.model.updateMatrixWorld(true);
const finRest = restPose(fin.model), finView = new THREE.Quaternion().setFromEuler(fin.heldPose.rot);
const c100 = (v) => v.map((x) => r4(100 * x));
const pickR = SHARK.fin * 0.55, pickUp = SHARK.fin * 0.4; // SharkFin's mesh.raycast sphere
const finRow = {
  ids: Array.from({ length: SHARK.keepFins }, (_, n) => `river_fishing_fin_${n}`), name: fin.name, pocketable: pocketable(fin),
  icon: inventoryIcon(fin), held: { location: c100(view(fin.heldPose.pos)), axes: axes(finView, view) },
  rest: { lift: r4(100 * finRest.lift), axes: axes(finRest.q, swap) },
  grab: { centre: [0, 0, r4(100 * pickUp)], half: [r4(100 * pickR), r4(100 * pickR), r4(100 * pickR)] },
  hand: handPose(fin, fin.heldPose.pos.clone(), finView, fin.model.scale), meshScale: r4(1 / 1.15),
};

const contract = {
  version: 1,
  source: 'src/sharkhunt.js SharkHunt.update/bite, src/sharkattack.js attackStep, src/shark.js near, src/main.js onBite/onSharkCatch, src/fishing.js appetite/strike/caught/sharkSpot/landShark, src/config.js SHARK/FISHING/SCORE',
  sources,
  bite: { sharedCm: SHARK.attack.shared * 100, show: 0.5, chewK: 1.6 },
  // src/sharkattack.js attackStep (SHARK.attack; `test`: the debug rates of `&shark=attack`)
  attack: {
    perMinute: SHARK.attack.perMinute, calm: SHARK.attack.calm, again: SHARK.attack.again, warn: SHARK.attack.warn, speed: SHARK.attack.speed,
    bite: SHARK.attack.bite, rise: SHARK.attack.rise, sink: SHARK.attack.sink, linger: SHARK.attack.linger, leaveShare: 0.4, turn: 6,
    test: { ...SHARK.attack.test },
  },
  catch: {
    appetite: SHARK.bite, radiusCm: FISHING.wait.radius * 100, strikeS: SHARK.strike.window, slip: SHARK.strike.slip,
    shyS: FISHING.wait.shy, answerS: FISHING.wait.answer, landOffCm: SHARK.landOff * 100, groundUpCm: 50, groundKeepCm: 150,
  },
  score: { key: 'sharkFin', first: SCORE.first.sharkFin },
  fin: finRow,
  // The web's words (no emoji: the Windows UI font has none). `landed`: the fin goes into the hand (#2355).
  texts: {
    wake: 'Hajen tog dig – du lever igen', bite: 'Något stort nappar!', slip: 'Något stort slet sig loss!', gone: 'Fisken simmade iväg',
    landed: 'En haj! Bara fenan går att bära – resten blir kvar på stranden.',
    // #2355: the harpoon's shark (src/fishing.js landSpearedShark on land, src/harpoon.js landed)
    speared: 'Du harpunerade hajen! Fenan ligger vid dina fötter.', spearSlip: 'Hajen slet sig från harpunen!',
    warn: 'En haj! Simma i land!', given: 'Hajen gav upp – du klarade dig',
  },
};

const out = new URL('./shark-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('shark-contract.json is stale: run node tools/unreal-engine/shark-contract.mjs'); process.exit(1); }
  console.log('shark-contract.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log('wrote shark-contract.json');
}
