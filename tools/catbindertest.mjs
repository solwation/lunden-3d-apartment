// The cats' portraits in the animal binder (#1918), on Realism Foundry 3D's cat (#3552).  node --test tools/catbindertest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
if (process.env.THREE_DIR) register('data:text/javascript,' + encodeURIComponent(`const url=${JSON.stringify(pathToFileURL(process.env.THREE_DIR + '/build/three.module.js').href)};export const resolve=(s,c,n)=>s==='three'?{url,shortCircuit:true}:n(s,c);`));
const THREE = await import('three');
const { createBestiaryModel } = await import('../src/bestiarymodels.js');
const { BREEDS } = await import('../src/cat.js');

test('every breed and coat, grown and young, makes a portrait with tight bounds', async () => {
  for (const b of BREEDS) for (const kitten of b.superRare ? [false] : [false, true]) for (const c of kitten ? b.coats.slice(0, 1) : b.coats) {
    const model = await createBestiaryModel({ kind: 'cat', breed: b.name, coat: c.name, kitten }), size = new THREE.Box3().setFromObject(model.object).getSize(new THREE.Vector3());
    assert.ok(size.x < .45 && size.y > .1 && size.y < .6 && size.z > .1 && size.z < .75, `${b.name}/${c.name} ${size.toArray()}`);
    let meshes = 0; model.object.traverse((o) => { if (o.isMesh) meshes++; }); assert.ok(meshes >= 1 && meshes < 4);
    model.dispose();
  }
});
