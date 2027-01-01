// #3498: are the committed contracts (the web's numbers and code the Unreal port follows) still what the web says? Runs every
// `<name>.mjs --check` in this folder at once and lists the stale ones. Needs three in node_modules, no browser, export or editor.
//   node tools/unreal-engine/check-contracts.mjs [name ...]    (names without .mjs; default all)
// A stale contract: look at what changed in the web, carry it over to the port or create its issue, then run the named generator.
import fs from 'node:fs';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const SKIP = {
  'avatar-parts': 'its own workflow (avatar-parts.yml)',
  'avatar-person-pieces': 'takes minutes: its own job in unreal-contracts.yml',
  'swim-pose': 'swim-pose-check.mjs, without the whole-file hashes',
  'check-contracts': 'this script',
  'check-import': 'needs an export', 'export-curtain-wind': 'needs an export',
  'export-backdrop-textures': 'needs a browser with the fonts', 'export-cinema-textures': 'needs a browser with the fonts',
  'export-clubhouse-textures': 'needs a browser with the fonts', 'export-screenwall-textures': 'needs a browser with the fonts',
  'export-laptop-clips': 'needs a browser', 'export-mirror-typing': 'needs a browser',
};
const dir = fileURLToPath(new URL('.', import.meta.url)), only = process.argv.slice(2);
const names = fs.readdirSync(dir).filter((f) => f.endsWith('.mjs')).map((f) => f.slice(0, -4))
  .filter((n) => !(n in SKIP) && (n === 'swim-pose-check' || fs.readFileSync(`${dir}${n}.mjs`, 'utf8').includes("'--check'")))
  .filter((n) => !only.length || only.includes(n));
for (const n of only) if (!names.includes(n)) { console.error(`${n}: ${SKIP[n] ?? 'no such check'}`); process.exit(2); }

const run = (n) => new Promise((done) => {
  const p = spawn(process.execPath, [`${dir}${n}.mjs`, '--check'], { cwd: `${dir}../..` });
  let text = '';
  for (const s of [p.stdout, p.stderr]) s.on('data', (d) => { text += d; });
  p.on('close', (code) => done({ n, code, text }));
});
const queue = [...names], failed = [];
await Promise.all(Array.from({ length: Math.max(2, os.availableParallelism()) }, async () => {
  while (queue.length) { const r = await run(queue.shift()); if (r.code) failed.push(r); }
}));
for (const { n, text } of failed.sort((a, b) => a.n.localeCompare(b.n))) {
  const lines = text.trim().split('\n');
  console.error(`${n}: ${lines.find((l) => /stale|out of date|no longer|Error:/.test(l)) ?? lines.at(-1)}`);
}
console.log(failed.length ? `${failed.length} of ${names.length} contracts are stale` : `CONTRACTS_OK ${names.length} checks`);
process.exit(failed.length ? 1 : 0);
