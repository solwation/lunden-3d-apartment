// #2352: the popcorn cart's loose parts for Unreal (src/popcorn.js #1567, src/config.js POPCORN). The static cart and bin are
// boxes of the clubhouse rows; this zone holds what moves: the kernels in the glass case (in CASE_STEPS layers, lowest
// first), the nested tubs on the counter, the glass panes and the loose tubs (a shell and one kernel mesh per bite), waiting
// out of sight under the stack until BP_LundenPopcorn (build_popcorn.py) hands one out. Meshes and held pose are the web's.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { seeded } from '../../src/birdflock.js';
import { POPCORN as P } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const POPCORN_ZONE = 'klubbhus-popcorn';
const CASE_STEPS = 2 * P.fills; // half portions: the case fills smoothly enough while it pops
const DEPTH = 10; // m below the stack: where a tub in the pool waits unseen

export async function exportPopcorn(formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(1567);
  try {
    const { PopcornCart } = await import('../../src/popcorn.js');
    const group = new THREE.Group(), scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
    const surface = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.72 });
    const cart = new PopcornCart(group, surface);
    const tubs = cart.makeTubs(scene, camera);
    group.updateMatrixWorld(true);
    const root = new THREE.Group();
    root.name = POPCORN_ZONE;
    root.userData = { id: POPCORN_ZONE, zone: POPCORN_ZONE, kind: 'zone', formatVersion };
    let triangles = 0;
    function part(id, geometry, material, position = new THREE.Vector3(), quaternion = new THREE.Quaternion()) {
      const own = material.clone();
      nameMaterial(own, id + (own.vertexColors ? '-material_vc' : '-material'));
      const node = new THREE.Mesh(copyGeometry(geometry, !!material.vertexColors), own);
      node.name = id;
      node.userData = { id, zone: POPCORN_ZONE, kind: 'interactive' };
      node.position.copy(position); node.quaternion.copy(quaternion);
      root.add(node);
      triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
      return id;
    }
    /** Ranges [first, last) of a popcorn Batch as one geometry. */
    function slice(batch, first, last) {
      const start = batch.ranges[first][0], end = batch.ranges[last - 1][0] + batch.ranges[last - 1][1];
      const out = new THREE.BufferGeometry();
      for (const [name, a] of Object.entries(batch.geometry.attributes)) {
        const data = name === 'position' ? batch.orig : a.array;
        out.setAttribute(name, new THREE.BufferAttribute(data.slice(start * a.itemSize, end * a.itemSize), a.itemSize, a.normalized));
      }
      return out;
    }
    const caseParts = [...Array(CASE_STEPS)].map((_, i) => part(`popcorn-case-${i}`,
      slice(cart.batch, Math.round(P.kernels * i / CASE_STEPS), Math.round(P.kernels * (i + 1) / CASE_STEPS)), surface));
    const stack = [...Array(P.stack.count)].map((_, i) => part(`popcorn-stack-${i}`,
      slice(cart.batch, P.kernels + i, P.kernels + i + 1), surface));
    const glass = part('popcorn-glass', cart.glass.geometry, cart.glass.material, cart.glass.position, cart.glass.quaternion);
    const T = P.tub, swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
    const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
      .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
    const rows = tubs.map((tub, t) => {
      const home = tub.home.pos.clone().setY(tub.home.pos.y - DEPTH).add(new THREE.Vector3(t * 0.3, 0, 0));
      const shell = part(`popcorn-tub-${t}-shell`, slice(tub.batch, 0, 1), surface, home);
      // show(): ceil(kernels * bites / T.bites) kernels stay, the lowest first
      const kernels = [...Array(T.bites)].map((_, k) => part(`popcorn-tub-${t}-k${k}`,
        slice(tub.batch, 1 + Math.ceil(T.kernels * k / T.bites), 1 + Math.ceil(T.kernels * (k + 1) / T.bites)), surface, home));
      const at = tub.heldPose.pos.clone(), q = new THREE.Quaternion().setFromEuler(tub.heldPose.rot);
      const hand = handPose(tub, at.clone(), q.clone());
      const top = T.h + 0.04;
      return { id: `furn_popcorn_${t}`, shell, kernels, location: webToUnrealRounded(home.toArray()),
        held: { location: view(at).map((n) => roundCm(n * 100)), axes: axes(q, view), ...(hand && { hand }) },
        liftCm: 0, centreCm: [0, 0, roundCm(top * 50)], halfCm: [T.top, T.top, top / 2].map((n) => roundCm(n * 100)) };
    });
    const box = (mesh) => {
      const b = new THREE.Box3().setFromObject(mesh);
      return { centre: webToUnrealRounded(b.getCenter(new THREE.Vector3()).toArray()),
        halfCm: webToUnrealRounded(b.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) };
    };
    const picks = { button: box(cart.button.pickable), case: box(cart.case.pickable),
      stack: box(cart.stackTarget.pickable), bin: box(cart.bin.pickable) };
    return { root, triangles, rows: {
      zone: POPCORN_ZONE, caseParts, stack, glass, tubs: rows, picks, fills: P.fills, popSeconds: P.popSeconds,
      stackCount: P.stack.count, stackMin: P.stack.min, bites: T.bites, biteSeconds: 0.5,
      reachCm: [-10, -10, 14], // PopcornTub.tick: x -0.1 k, y +0.14 k, z +0.1 k (Unreal forward, right, up, cm)
      chewRate: 0.7,
      texts: { popping: 'Popkornen poppar …', full: 'Glaslådan är full – ta en bytta och fyll den', handFull: 'Lägg ifrån dig det du håller först',
        takeTub: 'Ta en bytta från stapeln och fyll den', empty: 'Glaslådan är tom – tryck på knappen och poppa',
        tubFull: 'Byttan är redan full', filled: 'Byttan är full med popkorn', thrown: 'Byttan ligger i soptunnan',
        binOnly: 'Soptunnan är till popkornsbyttorna' },
      name: 'popkornsbyttan', emptyName: 'den tomma popkornsbyttan',
      source: 'src/popcorn.js (PopcornCart, PopcornTub), src/config.js POPCORN',
    } };
  } finally {
    Math.random = previous;
  }
}
