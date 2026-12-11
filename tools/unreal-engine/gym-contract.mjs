// #2686: the outdoor gym's exercise rules from the real web code for the Unreal port (python/build_outdoor_gym.py,
// tests/test_outdoor_gym.py): GymEffort's constants and frame sequences played by src/gymeffort.js itself (F presses and
// 60 Hz frames: the level, the peak and the completed repetitions after every frame), and the HUD's Swedish lines from
// src/gymefforthud.js, src/main.js and src/gymapparatus.js (checked against the source text, so a changed line fails --check).
// The stations' places and the view along a cycle come with the export (export-outdoor-gym.js, measurements.json
// interaction.outdoorGym).   node tools/unreal-engine/gym-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { OUTDOOR_GYM as C } from '../../src/config.js';
import { GymEffort } from '../../src/gymeffort.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/gymeffort.js', 'src/gymefforthud.js', 'src/outdoorgym.js', 'src/gymapparatus.js', 'src/main.js',
  'tools/unreal-engine/gym-contract.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));

// src/gymefforthud.js update (keyboard, a station without a route), src/outdoorgym.js status, src/main.js the aim label,
// src/gymapparatus.js / src/outdoorgym.js blockedText
const texts = {
  ready: 'Gör dig redo…',
  top: 'Toppen nådd! Släpp ner helt för en repetition.',
  press: 'Tryck F snabbt flera gånger för att ta i. Släpp för att sänka.',
  exit: 'E / mellanslag / C: avsluta träningen',
  one: 'repetition', many: 'repetitioner', separator: ' · ',
  aim: 'Träna – ', blocked: 'Ställ dig på marken med tomma händer först',
};
const files = { ready: 'src/gymefforthud.js', top: 'src/gymefforthud.js', press: 'src/gymefforthud.js', exit: 'src/gymefforthud.js',
  one: 'src/outdoorgym.js', many: 'src/outdoorgym.js', separator: 'src/outdoorgym.js', aim: 'src/main.js', blocked: 'src/gymapparatus.js' };
for (const [key, file] of Object.entries(files)) if (!read(file).includes(texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(texts[key])}`);

/** Frames of `dt` s; `presses` are the frames that start with an F press (as main.js's keydown before the frame). */
function sequence(name, frames, presses, dt = 1 / 60) {
  const effort = new GymEffort(), rows = [];
  let reps = 0;
  for (let k = 0; k < frames; k++) {
    const pushed = presses.has(k) ? effort.push() : null;
    reps += effort.update(dt);
    rows.push({ k, pushed, level: Math.round(effort.level * 1e9) / 1e9, peaked: effort.peaked, reps });
  }
  return { name, dt, frames, presses: [...presses].sort((a, b) => a - b), rows };
}
const every = (from, to, step) => new Set(Array.from({ length: Math.floor((to - from) / step) + 1 }, (_, i) => from + i * step));
const sequences = [
  sequence('steady-presses', 600, every(0, 120, 6)), // a press every 0.1 s for 2 s, then let go: one repetition
  sequence('too-fast', 120, every(0, 60, 2)), // presses within pulseGap are refused
  sequence('two-reps', 900, new Set([...every(0, 60, 5), ...every(300, 360, 5)])),
  sequence('never-peaks', 400, every(0, 200, 20)), // too slow to reach the top: no repetition
  sequence('long-frame', 30, every(0, 10, 5), .3), // a frame over maxStep changes nothing
];
if (sequences[0].rows.at(-1).reps !== 1 || sequences[2].rows.at(-1).reps !== 2 || sequences[3].rows.at(-1).reps !== 0) throw new Error('the effort sequences changed meaning');

const contract = { formatVersion: 1, sources, effort: C.effort, texts, sequences };
const file = new URL('./gym-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== text) throw new Error('gym-contract.json is stale: run node tools/unreal-engine/gym-contract.mjs');
  console.log(`gym-contract: current, ${sequences.length} effort sequences from the real web game`);
} else { fs.writeFileSync(file, text); console.log(`gym-contract: ${sequences.length} effort sequences from the real web game`); }
