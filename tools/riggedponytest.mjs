// The paddock's ponies (#1897; Realism Foundry 3D's since #3558): node --test tools/riggedponytest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { PADDOCK } from '../src/config.js';
import { ponyFigure, patchPonyMotion } from '../src/ponymodel.js';
import { applySeason } from '../src/seasons.js';

const [zoey, princess] = PADDOCK.pony.animals, tris = (g) => (g.index?.count ?? g.attributes.position.count) / 3;
const vertices = (f) => { f.object.updateMatrixWorld(true); f.skinnedMesh.skeleton.update(); const p = f.skinnedMesh.geometry.attributes.position; return Array.from({ length: p.count }, (_, i) => f.skinnedMesh.applyBoneTransform(i, new T.Vector3().fromBufferAttribute(p, i))); };
const play = (f, name, share) => { const mixer = new T.AnimationMixer(f.object), clip = f.animations.find((c) => c.name === name); mixer.clipAction(clip).play(); mixer.setTime(clip.duration * share); return () => { mixer.stopAllAction(); mixer.uncacheRoot(f.object); }; };

test('one skinned draw per pony at 1.32 m, a cheaper body on the same joints far away', () => {
  for (const a of PADDOCK.pony.animals) {
    const f = ponyFigure(a), at = f.skinnedMesh.geometry.attributes.position, was = vertices(f);
    assert.ok(was.every((v, i) => v.distanceTo(new T.Vector3().fromBufferAttribute(at, i)) < 1e-5), 'it stands as it is modelled');
    assert.ok(!Array.isArray(f.skinnedMesh.material) && !f.skinnedMesh.material.map);
    assert.ok(tris(f.light) <= 3300 && tris(f.full) <= 10000 && tris(f.full) > tris(f.light), `${tris(f.light)} / ${tris(f.full)}`);
    for (const g of [f.light, f.full]) { g.computeBoundingBox(); const b = g.boundingBox; assert.ok(b.max.y > 1.75 && b.max.y < 2 && Math.abs(b.min.y) < .03, `${b.min.y}..${b.max.y}`); assert.ok(g.attributes.skinIndex.array.every((j) => j < 22)); }
    assert.equal(f.full, f.full);
    for (const n of ['Head', 'Neck', 'Ear_L', 'Ear_R', 'Tail_Tip', 'Hoof_Front_L', 'Knee_Back_R']) assert.ok(f.bones['Joint_' + n]?.isBone, n);
  }
});

test('the coat, the mane and the rest are told apart for the wind and the flies, on both bodies', () => {
  for (const a of [zoey, princess]) for (const d of ['light', 'full']) {
    const g = ponyFigure(a)[d], h = g.attributes.aHair, p = g.attributes.position, n = [0, 0, 0]; let mane = 0;
    for (let i = 0; i < h.count; i++) { n[h.getX(i)]++; if (h.getX(i) === 1 && p.getY(i) > 1.35 && p.getZ(i) > .35) mane++; }
    assert.ok(n[0] > h.count * .3 && n[2] > 20 && mane > 100, `${a.name} ${d}: coat ${n[0]}, points ${n[1]}, rest ${n[2]}, mane ${mane}`);
    for (let i = 0; i < h.count; i++) if (h.getX(i) === 1 && p.getY(i) > .8 && p.getZ(i) > -.6) assert.ok(p.getY(i) > 1.1, 'hair on the barrel'); // mane on the neck, tail behind, points on the legs
  }
});

test('every movement keeps the hooves on the ground and the pony whole; grazing reaches the grass', () => {
  for (const name of ['idle', 'walk', 'graze', 'watch', 'pet']) {
    const f = ponyFigure(princess), rest = f.skinnedMesh.geometry.attributes.position;
    for (let k = 0; k < 12; k++) {
      const stop = play(f, name, k / 12), at = vertices(f), b = new T.Box3().setFromPoints(at), muzzle = Math.min(...at.filter((_, i) => rest.getZ(i) > 1.25).map((v) => v.y)); stop();
      assert.ok(b.min.y > -.055 && b.min.y < .03 && b.max.y < 2.12, `${name}: ${b.min.y}..${b.max.y}`); assert.ok(b.max.z - b.min.z < 2.7, name);
      if (name === 'graze') assert.ok(muzzle > 0 && muzzle < .2, `muzzle at ${muzzle}`);
    }
  }
});

test('the winter rugs are two colours, lie over the back and ride on the body', () => {
  const [a, b] = [zoey, princess].map((p) => ponyFigure(p)); assert.notEqual(a.rug.material.color.getHex(), b.rug.material.color.getHex());
  a.object.updateMatrixWorld(true); const box = new T.Box3().setFromObject(a.rug);
  assert.ok(box.min.y >= .69 && box.max.y < 1.4 && box.max.z <= .58 && box.min.z > -.8 && box.min.x < -.28 && box.max.x > .28, 'flanks and back; head, neck, tail and legs are free');
  const g = a.full, p = g.attributes.position, h = g.attributes.aHair; let checked = 0; a.rug.material.side = T.DoubleSide;
  for (let i = 0; i < p.count; i++) { const v = new T.Vector3().fromBufferAttribute(p, i); if (h.getX(i) || v.z < -.6 || v.z > .3 || v.y < 1) continue; const hit = new T.Raycaster(v, new T.Vector3(v.x, v.y - .96, 0).normalize(), 0, .4).intersectObject(a.rug)[0]; assert.ok(hit, `the back shows through the rug at ${v.toArray()}`); checked++; }
  assert.ok(checked > 50, `${checked}`);
  const before = box.clone(); a.bones.Joint_Body.position.y += .1; a.object.updateMatrixWorld(true); assert.ok(Math.abs(new T.Box3().setFromObject(a.rug).max.y - before.max.y - .1) < 1e-6);
});

test('in the paddock: clips follow what the pony does, full body close by only, rugs in winter', async () => {
  globalThis.addEventListener ??= () => {};
  const pen = new Proxy({}, { get: (_, k) => (k === 'getImageData' ? () => ({ data: new Uint8ClampedArray(512 * 512 * 4) }) : /Gradient/.test(k) ? () => ({ addColorStop() {} }) : () => {}), set: () => true });
  globalThis.document ??= { createElement: () => ({ getContext: () => pen }) };
  const { Paddock } = await import('../src/paddock.js'), { centre } = await import('../src/paddockgeo.js'), camera = new T.PerspectiveCamera(); camera.position.set(centre.x, 5, centre.z);
  const make = (lowMemory) => new Paddock({ scene: new T.Scene(), camera, ground: () => 0, lowMemory }), p = make(false), [r] = p.riggedPonies, [q] = p.ponies;
  p.update(.016); assert.ok(p.mesh.visible && p.riggedPonies.every((o) => o.object.visible)); assert.equal(p.riggedPonies.length, 2);
  for (const [state, clip] of [['idle', 'idle'], ['walk', 'walk'], ['graze', 'graze'], ['feed', 'graze'], ['watch', 'watch'], ['pet', 'pet']]) { q.state = state; p.write(.05); assert.equal(r.currentClip, clip); }
  const from = (m, pad = p) => { const s = pad.ponies[0]; camera.position.set(s.x + m, s.y + 1, s.z); pad.write(); return pad.riggedPonies[0]; };
  assert.equal(from(30).skinnedMesh.geometry, r.figure.light); assert.equal(from(4).skinnedMesh.geometry, r.figure.full); assert.equal(from(PADDOCK.pony.near * 1.1).skinnedMesh.geometry, r.figure.full, 'it does not flicker at the limit'); assert.equal(from(30).skinnedMesh.geometry, r.figure.light);
  const phone = make(true), low = from(4, phone); assert.equal(low.skinnedMesh.geometry, low.figure.light);
  applySeason(1); assert.ok(p.riggedPonies.every((o) => o.rug.visible)); applySeason(7); assert.ok(p.riggedPonies.every((o) => !o.rug.visible));
  q.state = 'idle'; q.headYaw = .6; for (let i = 0; i < 200; i++) p.write(.05); const e = new T.Euler().setFromQuaternion(r.headBone.quaternion); assert.ok(Math.abs(e.y) < .6, 'the look does not add up frame by frame');
});

test('the wind and the flies take hold of the coat before the joints do', () => {
  const m = new T.MeshStandardMaterial(), u = patchPonyMotion(m), sh = { uniforms: {}, vertexShader: '#include <common>\n#include <begin_vertex>\n#include <skinning_vertex>' };
  m.onBeforeCompile(sh); assert.equal(sh.uniforms.uPonyMane, u.uPonyMane); assert.ok(sh.vertexShader.indexOf('uPonyTwitch.w') < sh.vertexShader.indexOf('skinning_vertex') && /attribute float aHair/.test(sh.vertexShader));
});
