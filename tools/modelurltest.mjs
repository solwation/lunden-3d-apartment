import assert from 'node:assert/strict';
import test from 'node:test';
import { modelURL } from '../src/modelurl.js';
test('HTTP(S) model URLs carry the module build even under a project subpath', () => {
  for (const protocol of ['http:', 'https:']) {
    const url = modelURL('../models/squirrel-rigged.glb', `${protocol}//example.test/lunden/src/squirrels.js?v=build123&r=1`);
    assert.equal(url.href, `${protocol}//example.test/lunden/models/squirrel-rigged.glb?v=build123`);
  }
  assert.equal(modelURL('../models/squirrel-rigged.glb', 'https://example.test/src/squirrels.js').search, '');
});
test('Node file URLs stay unversioned and usable by fileURLToPath', async () => {
  const { fileURLToPath } = await import('node:url');
  const url = modelURL('../models/squirrel-rigged.glb', 'file:///tmp/lunden/src/squirrels.js?v=build123');
  assert.equal(url.href, 'file:///tmp/lunden/models/squirrel-rigged.glb');
  assert.equal(fileURLToPath(url), '/tmp/lunden/models/squirrel-rigged.glb');
});
