// #3410: the packaged notices are current and name every third-party source of the figures. Run with
//   node --test tools/unreal-engine/tests/notices.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';

const root = new URL('../../../', import.meta.url);
const text = fs.readFileSync(new URL('unreal/Lunden/THIRD_PARTY_NOTICES.md', root), 'utf8').replaceAll('\r\n', '\n');

test('THIRD_PARTY_NOTICES.md is current', () => {
  const run = spawnSync(process.execPath, [new URL('../notices.mjs', import.meta.url).pathname, '--check'], { encoding: 'utf8' });
  assert.equal(run.status, 0, run.stdout + run.stderr);
});

test('every picture in textures/ is named, and the figures\' MakeHuman sources with their makers', () => {
  for (const file of fs.readdirSync(new URL('textures/', root)).filter((f) => /\.(jpe?g|png|webp)$/i.test(f))) assert.ok(text.includes(`\`textures/${file}\``), file);
  const rows = fs.readFileSync(new URL('models/ATTRIBUTION.md', root), 'utf8').split('\n').filter((l) => /^\| 0\d \| \d+ \|/.test(l));
  assert.equal(rows.length, 8);
  for (const row of rows) assert.ok(text.includes(row.trim()), row);
  assert.match(text, /hm08.*CC0 1\.0/);
  assert.doesNotMatch(text, /No third-party model/);
});

test('the shipped fonts and icon sets are named', () => {
  const dir = new URL('tools/unreal-engine/', root);
  for (const file of fs.readdirSync(new URL('ui-art/fonts/', dir)).filter((f) => f.endsWith('.ttf'))) {
    const family = file.replace(/-.*$/, '').replace(/^DejaVuSans$/, 'DejaVu Sans');
    assert.ok(text.includes(family), file);
  }
  assert.match(text, /Bitstream Vera/);
  assert.match(text, /Twemoji[\s\S]*CC BY 4\.0/);
});
