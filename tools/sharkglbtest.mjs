import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { loadSharkModel, finGeometry, skeletonGeometry } from '../src/shark.js';

test('shark.glb exists and contains valid glTF binary header', () => {
  const file = path.resolve(process.cwd(), 'models/shark.glb');
  assert.ok(fs.existsSync(file), 'models/shark.glb must exist');
  const buf = fs.readFileSync(file);
  assert.ok(buf.length > 5000, `Shark GLB file should be non-trivial, got ${buf.length} bytes`);
  const magic = buf.toString('ascii', 0, 4);
  assert.equal(magic, 'glTF', 'File magic must be glTF');
  const version = buf.readUInt32LE(4);
  assert.equal(version, 2, 'glTF version must be 2');
});

test('shark.glb contains fin, body, and skeleton meshes', async () => {
  const loader = new GLTFLoader();
  const file = path.resolve(process.cwd(), 'models/shark.glb');
  const buf = fs.readFileSync(file);
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);

  const gltf = await new Promise((resolve, reject) => {
    loader.parse(ab, '', resolve, reject);
  });

  assert.ok(gltf.scene, 'GLTF scene must be present');

  let fin = null;
  let body = null;
  let skeleton = null;

  gltf.scene.traverse((obj) => {
    if (obj.name === 'Shark_fin') fin = obj;
    if (obj.name === 'Shark_body') body = obj;
    if (obj.name === 'Shark_skeleton') skeleton = obj;
  });

  assert.ok(fin, 'Shark_fin mesh must exist');
  assert.ok(body, 'Shark_body mesh must exist');
  assert.ok(skeleton, 'Shark_skeleton mesh must exist');
});

test('shark fin height and detailed skeleton match the established production source',async()=>{
 const{SHARK}=await import('../src/config.js');await loadSharkModel();const fin=finGeometry(SHARK.fin,true);fin.computeBoundingBox();assert.ok(Math.abs(fin.boundingBox.max.y-SHARK.fin)<1e-6);
 const bone=skeletonGeometry(),reference=skeletonGeometry(false);assert.equal(bone.attributes.position.count,reference.attributes.position.count,'retain teeth/ribs/vertebrae/fin rays');
 for(let i=0;i<reference.attributes.position.array.length;i++)assert.ok(Math.abs(bone.attributes.position.array[i]-reference.attributes.position.array[i])<1e-6);
 const g=await loadSharkModel(),body=g.scene.getObjectByName('Shark_body');body.geometry.computeBoundingBox();const size=body.geometry.boundingBox.getSize(new THREE.Vector3());assert.ok(Math.abs(size.z-SHARK.len)<.02,'true carcass length');assert.ok(g.scene.getObjectByName('Shark_whole'),'separate intact inspection variant');
});
