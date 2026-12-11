// #2672: pure web -> Unreal contract for greeting another player and the greeter's wave (src/ghosts.js greet / wave,
// src/avatar.js armTarget.up, src/config.js GHOSTS, HUG, KISS; cloudflare/players.js PLAYERS.greetPhrases).
//
//   node tools/unreal-engine/avatar-social.mjs [--check]
//
// Writes tools/unreal-engine/avatar-social.json: the greeting lines (an index on the wire, never text), the client's
// pause between greetings, the wave's length and arm target, and reference samples of the web's own right-hand target
// over the wave that the Unreal test compares with BPC_LundenLook.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'tools/unreal-engine/avatar-social.json');
const check = process.argv.includes('--check');

globalThis.self ??= globalThis;
const C = await import(pathToFileURL(path.join(ROOT, 'src/config.js')).href);
const { armTarget } = await import(pathToFileURL(path.join(ROOT, 'src/avatar.js')).href);
const { SH, HIP } = await import(pathToFileURL(path.join(ROOT, 'src/olof.js')).href);

// src/ghosts.js animate(): `hands.R = armTarget.up(-1, (G.wave - this.waveT) * 11)` (the rate is a literal there)
const ghosts = fs.readFileSync(path.join(ROOT, 'src/ghosts.js'), 'utf8');
const rateMatch = ghosts.match(/armTarget\.up\(-1, \(G\.wave - this\.waveT\) \* ([\d.]+)\)/);
if (!rateMatch) throw new Error('avatar-social: src/ghosts.js no longer waves with armTarget.up(-1, (G.wave - waveT) * rate)');
const phaseRate = Number(rateMatch[1]);
// cloudflare/players.js PLAYERS.greetPhrases: the room's bound on the phrase index (the embraces use reserved ones)
const players = fs.readFileSync(path.join(ROOT, 'cloudflare/players.js'), 'utf8');
const phrasesMatch = players.match(/greetPhrases:\s*(\d+)/);
if (!phrasesMatch) throw new Error('avatar-social: cloudflare/players.js has no PLAYERS.greetPhrases');

const round6 = (v) => Math.round(v * 1e6) / 1e6;
const r3 = (a) => a.map(round6);
const at0 = armTarget.up(1, 0), at90 = armTarget.up(1, Math.PI / 2);
const wave = C.GHOSTS.wave;
const samples = [0, 0.1, 0.4, 1, 1.7, wave - 0.05].map((t) => {
  const h = armTarget.up(-1, t * phaseRate);
  return { t: round6(t), at: r3(h.at), pole: r3(h.pole) };
});

const out = {
  formatVersion: 1,
  what: 'Greeting another player (#673) and the greeter\'s wave, for the Unreal port (#2672). Positions in metres in the web figure\'s frame: x its left, y up, z forward, floor at 0.',
  greet: {
    hello: C.GHOSTS.hello,
    every: C.GHOSTS.greetEvery,
    phrases: Number(phrasesMatch[1]),
    reserved: { hug: C.HUG.phrase, kiss: C.KISS.phrase },
  },
  wave: {
    seconds: wave,
    phaseRate,
    // armTarget.up(side, phase): at = [side * (x + amp * sin(phase)), y, z], pole = [side * px, py, pz]
    up: { x: round6(at0.at[0]), amp: round6(at90.at[0] - at0.at[0]), y: round6(at0.at[1]), z: round6(at0.at[2]), pole: r3(at0.pole) },
    // the right shoulder joint standing (src/olof.js BONES.shoulderR on the hips at HIP): the target is placed relative
    // to the figure's actual shoulder, so it follows the body down as the web's `held` hand does
    shoulder: r3([-SH[0], HIP + SH[1], 0]),
    samples,
  },
};

const text = JSON.stringify(out, null, 2) + '\n';
if (check) {
  const old = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (old !== text) {
    console.error('avatar-social: tools/unreal-engine/avatar-social.json is stale; run node tools/unreal-engine/avatar-social.mjs');
    process.exit(1);
  }
  console.log('avatar-social: avatar-social.json matches the web');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`avatar-social: wrote ${path.relative(ROOT, OUT)}`);
}
