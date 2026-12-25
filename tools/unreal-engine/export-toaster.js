// #2341: the toaster (src/toaster.js, #401) for Unreal. The web's own Toaster is built at home in the bottom drawer of the
// drawer unit by the corner; its meshes (body, chrome ends, front label, lever, the slots' glow, the loose cord and plug)
// are the nodes, and the rows carry its held pose, its drawer, the pick boxes of the lever/front and the plug, the free
// wall sockets and the cord's numbers (src/sockets.js, TOASTER). BP_LundenToaster (build_toaster.py) runs it.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { KITCHEN, KITCHEN_SOCKETS, TOASTER as T } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const TOASTER_ZONE = 'l1007-toaster';
export const TOASTER_ID = 'kitchen-toaster';

/** world: the built world (its toasterDrawer); drawer: that drawer's exported node id. */
export async function exportToaster(world, drawer, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(401);
  try {
    const [{ Toaster }, { mouths }] = await Promise.all([import('../../src/toaster.js'), import('../../src/sockets.js')]);
    const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
    const toaster = new Toaster(scene, camera, world.toasterDrawer);
    try {
      return model(toaster, mouths, drawer, formatVersion, copyGeometry, nameMaterial);
    } finally {
      toaster.model.removeFromParent(); // (goHome hung it on the drawer, which is already written)
    }
  } finally {
    Math.random = previous;
  }
}

function model(toaster, mouths, drawer, formatVersion, copyGeometry, nameMaterial) {
  const root = new THREE.Group();
  root.name = TOASTER_ZONE;
  root.userData = { id: TOASTER_ZONE, zone: TOASTER_ZONE, kind: 'zone', formatVersion };
  const at = (v) => webToUnrealRounded(v.toArray());
  const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
  const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
    .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
  const m = toaster.model;
  m.updateWorldMatrix(true, true);
  const q = new THREE.Quaternion().setFromEuler(toaster.heldPose.rot);
  const held = { location: view(toaster.heldPose.pos).map((n) => roundCm(n * 100)), axes: axes(q, view),
    hand: handPose(toaster, toaster.heldPose.pos.clone(), q, m.scale) };
  let triangles = 0;
  function part(mesh, id, material = mesh.material.clone()) {
    nameMaterial(material, id + '-material');
    if (material.opacity >= 1) material.transparent = false;
    const node = new THREE.Mesh(copyGeometry(mesh.geometry, false), material);
    node.name = id;
    node.userData = { id, zone: TOASTER_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.updateWorldMatrix(true, false);
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
    return id;
  }
  const P = toaster.parts, id = (name) => `${TOASTER_ID}-${name}`;
  const parts = {
    body: part(P.body, id('body')), ends: part(P.ends, id('ends')), label: part(P.label, id('label')),
    lever: part(P.lever, id('lever')),
    glow: part(P.glow, id('glow'), new THREE.MeshBasicMaterial({ color: P.glowMat.color })), // (shown while it toasts)
    cord: part(toaster.cord, id('cord')), plug: part(toaster.plug, id('plug')),
  };
  // a box of the toaster's own frame as a world box (it stands square to the room)
  const box = (x, y, z, hx, hy, hz) => {
    const b = new THREE.Box3(new THREE.Vector3(x - hx, y - hy, z - hz), new THREE.Vector3(x + hx, y + hy, z + hz)).applyMatrix4(m.matrixWorld);
    return { centre: at(b.getCenter(new THREE.Vector3())),
      halfCm: webToUnrealRounded(b.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) };
  };
  const { up, down } = P, plug = toaster.plug.position;
  const anchor = { location: at(m.getWorldPosition(new THREE.Vector3())), axes: axes(m.getWorldQuaternion(new THREE.Quaternion()), swap) };
  const local = (x, y, z) => [x, z, y].map((n) => roundCm(n * 100)); // a toaster-local point, in the anchor's Unreal frame
  return {
    root, triangles, rows: {
      zone: TOASTER_ZONE, id: TOASTER_ID, drawer, ...anchor, parts, held,
      pick: box(0, T.h / 2, 0, T.w / 2, T.h / 2, T.d / 2),
      leverPick: box(-T.w / 2 - 0.022, (up + down) / 2, 0, 0.022, (up - down) / 2 + 0.012, 0.025),
      labelPick: box(0, 0.09, -T.d / 2 - 0.008, 0.062, 0.062, 0.008),
      plugPick: box(plug.x, plug.y + 0.01, plug.z, 0.035, 0.03, 0.045),
      leverTravelCm: roundCm((up - down) * 100),
      slots: [-0.027, 0.027].map((z) => local(0, 0, z - 0.006)), heightCm: roundCm(T.h * 100),
      cord: { start: local(T.w / 2 - 0.07, 0.022, T.d / 2), back: local(0, 0, 1).map((n) => n / 100), reachCm: roundCm(T.cord * 100),
        layZ: roundCm((KITCHEN.baseTop + KITCHEN.worktop) * 100 + 0.4), wallX: roundCm((KITCHEN_SOCKETS.wall - 0.006) * 100),
        radiusCm: 0.32, plugOut: 1.9 },
      sockets: mouths().filter((s) => !s.taken).map((s) => webToUnrealRounded([s.x, s.y, s.z])),
      seconds: T.seconds.base + T.seconds.step * T.dial,
      texts: { unplugged: 'Brödrosten är inte inkopplad', far: 'För långt från uttaget', topped: 'Mackan har pålägg – rosta bara bröd',
        busy: 'Brödrosten rostar redan', out: 'Ställ fram brödrosten först' },
      source: 'src/toaster.js, src/sockets.js, src/config.js#TOASTER, KITCHEN_SOCKETS, src/audio.js#toasterDown/Hum/Pop',
    },
  };
}
