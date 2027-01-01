// #3536/#3539: each bed names its own Foundry fabric. Without a name Foundry falls back to its peach bedding.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { HEMNES_DAYBED } from '../src/config.js';

test('Livia has the faded bedding and Walter the leaves', () => {
  assert.equal(HEMNES_DAYBED.fabric, 'duskFade');
  const loft = readFileSync(new URL('../src/loftmodel.js', import.meta.url), 'utf8');
  for (const piece of ['duvetCover', 'pillowcase']) assert.match(loft, new RegExp(`${piece}: 'cutLeaves'`));
  // both bundles carry the two prints (each build has its own copy of bedding.js)
  for (const [file, name] of [['foundry-bedding.js', 'duskFade'], ['foundry-loft-bed.js', 'cutLeaves']])
    assert.match(readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8'), new RegExp(name));
});
