// #3448. Compare the entire apartment tree with v0.18.0, allowing only random Three UUIDs.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { winter } from '../../../src/foundry-winter.js';
import { XMAS_TREE } from '../../../src/config.js';

const current = readFileSync(new URL('../../../src/foundry-winter.js', import.meta.url));
console.log('Winter bytes, gzip level 9:', current.length, gzipSync(current, { level: 9 }).length);

// Positive control. Only the two free ends of the wreath bow have attachment points.
const { root: wreath } = winter({ piece: 'wreath', detail: 'high', seed: 160 });
assert.equal(wreath.getObjectByName('Decoration').userData.cloth.length, 2);
assert.ok(wreath.getObjectByName('Velvet').geometry.attributes._cloth.count > 0);

function fingerprint(build) {
  const { size, seed, finish } = XMAS_TREE.tree;
  const { root } = build({ piece: 'tree', size, seed, finish, detail: 'high' });
  root.traverse(o => {
    assert.equal(o.userData.cloth, undefined);
    assert.equal(o.geometry?.attributes._cloth, undefined);
  });
  const ids = new Map();
  const data = JSON.stringify(root.toJSON()).replace(/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/gi, uuid => {
    if (!ids.has(uuid)) ids.set(uuid, ids.size);
    return 'id' + ids.get(uuid);
  });
  return createHash('sha256').update(data).digest('hex');
}
const next = fingerprint(winter);
// Three r170, same seed, size and finish. Calculated on the v0.18.0 winter bundle.
assert.equal(next, 'bf170c1cb17990b078b9cb489f90257f8a43466b7a283f6fba2ef86b36bfbe49');
console.log('Tree unchanged:', next);
