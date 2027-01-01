// #3514. Olof's desk as a triangle for a corner (#1569, src/tillydesk.js): the meshes the export does not have, since it shows the
// straight desk. Each is given in Unreal's axes and centimetres about the desk's own origin, with the exported material it
// shares with a part of the straight desk (`like`, the start of its name) and what it does when the computer is on (`light`).
// furniture-shapes.mjs writes them to desk-corner.json, which python/furniture_shape.py builds from, and where the desk then
// stops you, for the launcher, to furniture-shapes.json.
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { TILLY_DESK } from '../../src/config.js';
import { tillydesk } from '../../src/tillydesk.js';
import { webToUnrealRounded as point } from './coordinates.mjs';

const round = (x) => Math.round(x * 1e4) / 1e4 + 0;
/** Canvas pictures are not needed here: the parts wear the exported materials. */
const ink = new Proxy({}, { get: (_, name) => (name === 'measureText' ? () => ({ width: 10 }) : name === 'getImageData'
  ? (x, y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) : () => ink), set: () => true });
export const sheet = () => ({ width: 1, height: 1, style: {}, getContext: () => ink });

/** The start of export-scene.js's material name, without the picture's hash. */
function like(m) {
  return `${m.isMeshBasicMaterial ? 'bas' : 'std'}_${m.color.getHexString()}_r${Math.round((m.roughness ?? 1) * 100)}_m${Math.round((m.metalness ?? 0) * 100)}`
    + (m.transparent ? `_a${Math.round(m.opacity * 100)}` : '') + (m.side === THREE.DoubleSide ? '_ds' : '') + (m.map ? '_tex_' : '');
}

function part(mesh, desk, light) {
  const g = mesh.geometry, { position, normal, uv } = g.attributes, to = new THREE.Matrix4().copy(desk.matrixWorld).invert().multiply(mesh.matrixWorld);
  const turn = new THREE.Matrix3().getNormalMatrix(to), v = new THREE.Vector3(), out = { position: [], normal: [], uv: [], triangles: [] }, seen = new Map(), at = [];
  for (let i = 0; i < position.count; i++) {
    const p = point(v.fromBufferAttribute(position, i).applyMatrix4(to).toArray());
    v.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize();
    const n = [round(v.x), round(v.z), round(v.y)], t = uv ? [round(uv.getX(i)), round(uv.getY(i))] : [0, 0], key = [...p, ...n, ...t].join();
    if (!seen.has(key)) { seen.set(key, seen.size); out.position.push(...p); out.normal.push(...n); out.uv.push(...t); }
    at.push(seen.get(key));
  }
  const index = g.index ? [...g.index.array] : at.map((_, i) => i);
  for (let i = 0; i < index.length; i += 3) {
    const t = index.slice(i, i + 3).map((k) => at[k]);
    if (new Set(t).size === 3) out.triangles.push(...t);
  }
  return { like: like(mesh.material), light, shadow: mesh.castShadow, geometry: out };
}

export function corner() {
  const before = globalThis.document;
  globalThis.document = { createElement: sheet };
  try {
    const desk = tillydesk({ mediaId: 'pc-olof' });
    desk.updateMatrixWorld(true);
    const [straight, turned] = ['original', 'corner'].map((name) => desk.children.find((o) => o.name === `tillydesk-${name}`));
    const list = (group) => { const all = []; group.traverse((o) => { if (o.isMesh && o.material.opacity !== 0) all.push(o); }); return all; }; // (not the wall's wash)
    const off = new Map(list(turned).map((o) => [o, like(o.material)])), own = new Set(list(straight).map((o) => like(o.material)));
    for (const [o, name] of off) assert.ok(own.has(name), `no part of the straight desk has the material of ${name}: ${o.name}`);
    // what the power lights (deskPower): the same meshes again with the computer on
    const dark = [...off.keys()].map((o) => part(o, desk, '')), { blue, pink } = TILLY_DESK.colors;
    desk.userData.interact.media(true);
    [...off.keys()].forEach((o, i) => {
      if (like(o.material) !== dark[i].like) dark[i].light = { [blue]: 'blue', [pink]: 'pink', 0xffffff: 'screens' }[o.material.color.getHex()];
      assert.ok(dark[i].light !== undefined, 'a light of another colour');
    });
    desk.userData.interact.media(false);
    const box = new THREE.Box3(), to = new THREE.Matrix4().copy(desk.matrixWorld).invert();
    for (const o of off.keys()) box.union(new THREE.Box3().setFromBufferAttribute(o.geometry.attributes.position).applyMatrix4(to.clone().multiply(o.matrixWorld)));
    const [home, now] = [TILLY_DESK.monitors[0], TILLY_DESK.corner.monitors[0]];
    assert.ok(home.at[1] === now.at[1] && home.size.join() === now.size.join(), 'the computer\'s screen only slides along the floor');
    return { launcher: { parts: dark.length, box: [box.min.x, box.max.x, box.min.z, box.max.z].map(round), footprint: turned.userData.footprint.map((r) => [r.x0, r.x1, r.z0, r.z1]) },
      // how far the computer's screen stands from its place on the straight desk, in Unreal's axes
      build: { screen: [now.at[0] - home.at[0], now.at[2] - home.at[2]].map((v) => round(100 * v)), parts: dark } };
  } finally { if (before) globalThis.document = before; else delete globalThis.document; }
}
