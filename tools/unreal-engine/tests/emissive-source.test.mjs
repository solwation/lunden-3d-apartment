import assert from 'node:assert/strict';
import { test } from 'node:test';
import { emissiveProblems } from '../emissive-source.mjs';

const source = { shade: { emissive: '#ffffff', emissiveIntensity: 0.04 },
  screen: { emissive: '#ffffff', emissiveIntensity: 2.2 } };
const glb = (...materials) => ({ materials });
test('source intensity survives either valid glTF factor/strength representation', () => {
  assert.deepEqual(emissiveProblems(glb({ name: 'shade', emissiveFactor: [0.04, 0.04, 0.04] },
    { name: 'screen', emissiveFactor: [1, 1, 1], extensions: { KHR_materials_emissive_strength: { emissiveStrength: 2.2 } } }), source), []);
});
test('the former raw-colour export and double-applied intensity both fail', () => {
  assert.match(emissiveProblems(glb({ name: 'shade', emissiveFactor: [1, 1, 1] }), source)[0], /radiance differs/);
  assert.match(emissiveProblems(glb({ name: 'shade', emissiveFactor: [0.0016, 0.0016, 0.0016] }), source)[0], /radiance differs/);
});
test('missing/nonfinite source data and malformed radiance fail; unrelated and custom unlit remain independent', () => {
  for (const emissiveIntensity of [undefined, NaN, -1, Infinity]) {
    assert.match(emissiveProblems(glb({ name: 'shade' }), { shade: { ...source.shade, emissiveIntensity } })[0], /invalid source/);
  }
  assert.match(emissiveProblems(glb({ name: 'shade', emissiveFactor: [NaN, 0, 0] }), source)[0], /radiance differs/);
  assert.deepEqual(emissiveProblems(glb({ name: 'plain' }, { name: 'label' }), { label: { unlit: true, emissive: '#ffffff' } }), []);
});
