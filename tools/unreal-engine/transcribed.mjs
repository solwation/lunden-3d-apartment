// #3466: does every web body that build_nerf.py's family transcribes still have the hash in nerf-params.json? The builders stop on a
// changed one, an hour into an import; this says so at once and without the editor.   node tools/unreal-engine/transcribed.mjs --check
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const dir = fileURLToPath(new URL('.', import.meta.url));
const known = new Set(fs.readFileSync(`${dir}nerf-params.json`, 'utf8').match(/\b[0-9a-f]{64}\b/g));
const stale = [];
let count = 0;
for (const file of ['build_nerf', 'nerf_audio', 'bow_archery', 'wand_magic']) {
  for (const [, name, hash] of fs.readFileSync(`${dir}python/${file}.py`, 'utf8').matchAll(/"([^"\n]+)":\s*"([0-9a-f]{64})"/g)) {
    count++;
    if (!known.has(hash)) stale.push(`${file}.py ${name}`);
  }
}
if (!count) { console.error('Error: no transcribed hashes found'); process.exit(1); }
if (stale.length) { console.error(`stale: the web changed ${stale.join(', ')}: carry the change over, then update the hash`); process.exit(1); }
console.log(`TRANSCRIBED_OK ${count} bodies`);
