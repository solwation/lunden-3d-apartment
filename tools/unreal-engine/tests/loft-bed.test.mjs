// #3452. node --test tools/unreal-engine/tests/loft-bed.test.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { Vector3 } from 'three';
import { create } from '../../../src/loftmodel.js';

const spec = JSON.parse(fs.readFileSync(new URL('../loft-bed.json', import.meta.url), 'utf8'));

test('local bed, rest and texture data match the source export', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../loft-bed.mjs', import.meta.url)), '--check']);
});

test('one shared set of meshes reproduces all 24 actual web configurations', () => {
  assert.deepEqual(spec.choices[0], { key: 'original', label: 'Våningssäng', parts: [], surfaces: [] });
  assert.equal(new Set(spec.choices.map(c => c.key)).size, 25);
  const materials = new Map(), p = new Vector3();
  for (const { material } of spec.parts) {
    if (materials.has(material.name)) assert.deepEqual(material, materials.get(material.name));
    materials.set(material.name, material);
    for (const map of [material.texture, material.emissiveTexture]) if (map) assert.ok(spec.textures[map]);
  }
  assert.equal(new Set(spec.parts.map(p => p.name)).size, spec.parts.length, 'one asset per name');
  for (const choice of spec.choices.slice(1)) {
    const active = spec.parts.filter(m => choice.parts.includes(m.key));
    const root = create(choice.key, 'high');
    root.updateMatrixWorld(true);
    const names = [];
    root.traverse(m => {
      if (!m.isMesh) return;
      const own = name => choice.key.startsWith('loft-laptop') ? { Display: 'LaptopDisplay', Cable: 'LaptopCable' }[name] ?? name : name;
      names.push(own(m.name));
      const part = active.find(x => x.name === own(m.name));
      assert.equal(part.material.name, own(m.material.name), choice.key);
      const pos = part.geometry.position;
      assert.equal(pos.length, m.geometry.attributes.position.count * 3);
      for (let i = 0; i < pos.length; i += 3) {
        m.getVertexPosition(i / 3, p).applyMatrix4(m.matrixWorld).multiplyScalar(100);
        assert.ok(Math.max(Math.abs(p.x-pos[i]), Math.abs(p.z-pos[i+1]), Math.abs(p.y-pos[i+2])) < .001,
          choice.key + ' ' + m.name);
      }
    });
    assert.deepEqual(active.map(p => p.name).sort(), names.sort());
    for (const s of choice.surfaces) {
      assert.equal(s.z, 73);
      assert.ok(s.x0 < s.x1 && s.y0 < s.y1);
    }
  }
});

test('the quilt switches once and preserves its patterned side', () => {
  const shape = key => spec.parts.find(part => part.key === key).geometry;
  const made = shape('duvet'), loose = shape('loft-rumpled');
  assert.deepEqual(made.triangles, loose.triangles);
  assert.deepEqual(made.uv, loose.uv);
  const root = create('loft-none-0','high');
  root.updateMatrixWorld(true);
  const mesh = root.getObjectByName('Duvet');
  mesh.morphTargetInfluences[0] = 1;
  let changed = 0;
  for (let i = 0; i < loose.position.length; i += 3) {
    const p = mesh.getVertexPosition(i/3, new Vector3()).applyMatrix4(mesh.matrixWorld).multiplyScalar(100);
    const [x,y,z] = loose.position.slice(i,i+3);
    assert.ok(p.distanceTo(new Vector3(x,z,y)) < .001);
    if (z !== made.position[i+2]) changed++;
  }
  assert.ok(changed);
  assert.deepEqual(spec.spot.eye.unreal, [0, -50.7, 180.5]);
  assert.equal(spec.spot.yaw, 90);
});

test('free desktop beside the computer contains the cup and handle from #3451', () => {
  const desk = spec.choices.find(c => c.key === 'loft-desktop-7');
  function fits(x, y) {
    return desk.surfaces.some(s => s.x0 <= x-4 && s.x1 >= x+7.5 && s.y0 <= y-4 && s.y1 >= y+4);
  }
  assert.ok(fits(-25,-20));
  assert.ok(!fits(-25,20) && !fits(-26,-100) && !fits(2,-20));
});
