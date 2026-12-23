// #2965: the weekly shark's bite on swimmers and its catch with the rod, for the Windows game (the web's #1947 shared bite and
// #1769 catch). Writes shark-contract.json from src/config.js SHARK / FISHING / SCORE and checks that the web lines the Windows
// game follows are still there: river_shark_bite.py (BP_LundenRiverSwim) and river_fishing_shark.py (BP_LundenRiverFishing) read
// the JSON; `node tools/unreal-engine/shark-contract.mjs --check` fails when any of those sources changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SHARK, FISHING, SCORE } from '../../src/config.js';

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
  // The web's words (no emoji: the Windows UI font has none). `landed`: the web's fin goes into the hand; Unreal has no fin to carry
  // yet, so its line says only that the shark stays on the bank (a deviation, unreal.md).
  texts: {
    wake: 'Hajen tog dig – du lever igen', bite: 'Något stort nappar!', slip: 'Något stort slet sig loss!', gone: 'Fisken simmade iväg',
    landedWeb: 'En haj! Bara fenan går att bära – resten blir kvar på stranden.', landed: 'En haj! Den blir kvar på stranden.',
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
