import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { validate } from '../json-schema.mjs';

const schema = JSON.parse(await readFile(new URL('../../../shared/schema/release-manifest.schema.json', import.meta.url)));

test('Windows file mappings never contain a Unix executable flag, even when false', () => {
  const file = { path: 'Lunden/Content/Paks/global.ucas', url: 'https://example.org/a', size: 12, sha256: 'a'.repeat(64) };
  const check = value => validate(value, schema.$defs.file, schema);
  assert.deepEqual(check(file), []);
  for (const executable of [true, false, null]) {
    assert.match(check({ ...file, executable }).join(), /executable/);
  }
});
