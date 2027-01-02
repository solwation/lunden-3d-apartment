import * as THREE from 'three';
import { COURTYARD, DIGGING, HEDGEHOGS } from '../../src/config.js';
import { Digging } from '../../src/digging.js';
import { dugTurf } from '../../src/foundry-sandpit.js';
import { restPose } from '../../src/holdable.js';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { Life } from '../../src/life.js';
import { handPose } from './export-hand.js';

// #3581: the sandboxes' toys, the worms and the dug turf of the web's digging (#3572: src/digging.js, src/sandpitmodels.js, Foundry's
// models) for BP_LundenDigging (python/digging.py): `diggingExport` gives the zone `digging-props` with one still mesh per model and
// measurements.interaction.digging: the toys where the web lays them, the carry rows (as export-scene.js carryData gives one), DIGGING in
// cm and the web's own sentences. A mesh has one vertex-coloured material: the models' textures (the shafts' wood) are read into the
// vertices. The worm moves by its material, so its mesh is the first moment of the web's Wriggle, lying and over a finger.

export const DIGGING_ZONE = 'digging-props';
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0, c100 = (v) => v.map((x) => r4(100 * x));
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));

/** Reads a texture's colour at uv (repeating), linear when it is sRGB; null without a picture. */
function reader(map) {
  if (!map?.image?.width) return null;
  const { width: w, height: h } = map.image, c = new THREE.Color(), wrap = (v) => v - Math.floor(v);
  let d = map.image.data; // (a DataTexture's own bytes: Foundry's drawn surfaces)
  if (!d) {
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const g = canvas.getContext('2d', { willReadFrequently: true });
    g.drawImage(map.image, 0, 0);
    d = g.getImageData(0, 0, w, h).data;
  } else if (d.length !== 4 * w * h || d.BYTES_PER_ELEMENT !== 1) throw Error(`Cannot read the texture ${map.name || map.uuid}: ${d.length} values for ${w} x ${h}`);
  return (u, v) => {
    const x = Math.min(w - 1, Math.floor(wrap(u) * w)), y = Math.min(h - 1, Math.floor(wrap(map.flipY ? 1 - v : v) * h)), i = 4 * (y * w + x);
    c.setRGB(d[i] / 255, d[i + 1] / 255, d[i + 2] / 255, map.colorSpace === THREE.SRGBColorSpace ? THREE.SRGBColorSpace : THREE.LinearSRGBColorSpace);
    return [c.r, c.g, c.b];
  };
}

/** Every visible mesh under `root` as one geometry in root's own space with the colour in its vertices, and its mean roughness and metalness. */
export function bake(root) {
  root.updateMatrixWorld(true);
  const P = [], N = [], C = [], index = [], back = root.matrixWorld.clone().invert(), v = new THREE.Vector3(), n = new THREE.Vector3(), tip = new THREE.Vector3();
  let rough = 0, metal = 0, area = 0;
  root.traverseVisible((m) => {
    if (!m.isMesh || m.material.visible === false) return;
    const g = m.geometry, base = P.length / 3, mat = m.material, { position, normal, color, uv } = g.attributes;
    const into = back.clone().multiply(m.matrixWorld), turn = new THREE.Matrix3().getNormalMatrix(into), map = uv && reader(mat.map), orm = uv && reader(mat.roughnessMap ?? mat.metalnessMap);
    if (m.isSkinnedMesh) m.skeleton.update();
    for (let i = 0; i < position.count; i++) {
      m.getVertexPosition(i, v); n.fromBufferAttribute(normal, i);
      if (m.isSkinnedMesh) { // (the bones turn the normal too)
        tip.fromBufferAttribute(position, i).addScaledVector(n, 1e-3); m.applyBoneTransform(i, tip); n.copy(tip.sub(v).normalize());
      }
      v.applyMatrix4(into); n.applyMatrix3(turn).normalize();
      P.push(v.x, v.y, v.z); N.push(n.x, n.y, n.z);
      const t = map?.(uv.getX(i), uv.getY(i)) ?? [1, 1, 1], k = color && mat.vertexColors ? [color.getX(i), color.getY(i), color.getZ(i)] : [1, 1, 1];
      C.push(t[0] * k[0] * mat.color.r, t[1] * k[1] * mat.color.g, t[2] * k[2] * mat.color.b);
      const s = orm?.(uv.getX(i), uv.getY(i)) ?? [1, 1, 1];
      rough += s[1] * mat.roughness; metal += s[2] * mat.metalness; area++;
    }
    const list = g.index ? Array.from(g.index.array) : Array.from({ length: position.count }, (_, i) => i);
    index.push(...list.map((i) => base + i));
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); geometry.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); geometry.setIndex(index);
  return { geometry, roughness: r4(rough / area), metalness: r4(metal / area) };
}

/** A view's carry row (every life thing that is not fixed goes in the inventory, src/holdable.js lifePocketable): the pose in the hand, how it lies put down, its grab box and the fingers round it. */
function carryRow(id, v) {
  const q = new THREE.Quaternion().setFromEuler(v.heldPose.rot), rest = v.rest ?? restPose(v.model), box = new THREE.Box3();
  const at = v.model.position.clone(), turn = v.model.quaternion.clone(), parent = v.model.parent;
  v.model.removeFromParent(); v.model.position.set(0, 0, 0); v.model.quaternion.identity(); v.model.updateMatrixWorld(true);
  v.model.traverse((m) => { if (m.userData.ghost) box.expandByObject(m); }); // the box the web aims at (src/sandpitmodels.js pick)
  const hand = handPose(v, v.heldPose.pos.clone(), q, v.model.scale);
  v.model.position.copy(at); v.model.quaternion.copy(turn); parent?.add(v.model); v.model.updateMatrixWorld(true);
  return { id, name: v.name, pocketable: true, icon: inventoryIcon(v), held: { location: c100(view(v.heldPose.pos)), axes: axes(q, view) },
    rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) },
    grab: { centre: c100(swap(box.getCenter(new THREE.Vector3()))), half: c100(swap(box.getSize(new THREE.Vector3()).multiplyScalar(0.5))) }, hand };
}

const SAY = { // src/digging.js: what it says (checked below: a changed sentence stops the export)
  sand: 'I sanden finns inga maskar – gräv i en gräsmatta', bed: 'Gräv inte i odlingslådan – prova gräsmattan', floor: 'Här går det inte att gräva – prova gräsmattan',
  road: 'Asfalten är för hård – prova gräsmattan', hard: 'Plattorna är för hårda – prova gräsmattan', gravel: 'I gruset finns inga maskar – prova gräsmattan',
  frozen: 'Marken är frusen', near: 'Här har du redan grävt – prova en bit bort', none: 'Ingen mask här. Prova en bit bort.',
  many: 'Ingen mask här. Mata igelkottarna med dem du har.', found: 'En mask! Ta den innan den gräver ner sig igen.',
};

export async function diggingExport(world, ground, formatVersion, materialKey) {
  const source = await (await fetch(new URL('../../src/digging.js', import.meta.url))).text();
  for (const text of Object.values(SAY)) if (!source.includes(text)) throw Error(`src/digging.js no longer says: ${text}`);
  const scene = new THREE.Group(), life = new Life({ scene, camera: new THREE.PerspectiveCamera() });
  new Digging({ scene, camera: life.camera, life, world, ground });
  const meshes = new Map(), toys = [];
  const node = (id, root) => { if (!meshes.has(id)) meshes.set(id, bake(root)); return id; };
  for (const i of COURTYARD.sandboxes.keys()) for (const item of life.restock(`sandbox${i}`)) {
    const v = life.views.get(item.id), kind = item.type.replace(/^sand/, '').toLowerCase();
    await v.view.ready;
    v.model.updateWorldMatrix(true, true);
    const home = v.model.getWorldPosition(new THREE.Vector3()), turn = v.model.getWorldQuaternion(new THREE.Quaternion());
    v.view.lift?.(1); const held = node(`digging_${kind}`, v.model);
    v.view.lift?.(0); const lying = kind === 'bucket' ? node(`digging_${kind}_down`, v.model) : held; // (its handle falls down)
    toys.push({ ...carryRow(`sand_${kind}_${i}`, v), spade: life.items.has(item, 'spade'), node: lying, heldNode: held, homeCm: c100(swap(home)), home: axes(turn, swap) });
  }
  const worm = life.create('earthworm', { at: 'world', pos: [0, 0, 0], yaw: 0 }), v = life.views.get(worm.id);
  await v.view.ready;
  v.view.tick(1e-3);
  const wormNode = node('digging_worm', v.model), row = carryRow('earthworm', v);
  v.view.show({ place: { at: 'hand' } }); v.view.tick(1e-3);
  const wormHeld = node('digging_worm_held', v.model);
  const turf = node('digging_turf', dugTurf({ size: DIGGING.hole, grass: 'summer', detail: 'full' }).root);

  const root = new THREE.Group(); let triangles = 0;
  root.name = DIGGING_ZONE;
  root.userData = { id: DIGGING_ZONE, zone: DIGGING_ZONE, kind: 'zone', formatVersion };
  for (const [id, { geometry, roughness, metalness }] of meshes) {
    const material = materialKey(new THREE.MeshStandardMaterial({ vertexColors: true, roughness, metalness }), `${id}_vc`), mesh = new THREE.Mesh(geometry, material);
    mesh.name = id;
    mesh.userData = { id, zone: DIGGING_ZONE, kind: 'interactive', name: id, materialKeys: [material.name], noCollision: true };
    root.add(mesh);
    triangles += geometry.index.count / 3;
  }
  const D = DIGGING, rect = (s) => [r4(100 * s.x0), r4(100 * s.z0), r4(100 * s.x1), r4(100 * s.z1)], deg = (rad) => r4(rad * 180 / Math.PI);
  return { root, triangles, rows: {
    version: 1, zone: DIGGING_ZONE, nodes: { worm: wormNode, wormHeld, turf }, toys,
    worm: { ...row, ids: Array.from({ length: D.maxWorms }, (_, n) => `earthworm_${n}`) },
    epoch: HEDGEHOGS.epoch, seconds: D.seconds, stabs: D.stabs, liftCm: r4(100 * D.lift), dipDeg: deg(D.dip), aheadCm: 10, inward: 0.35, // Digging.stab
    spaceCm: r4(100 * D.space), besideCm: r4(100 * D.beside), maxHoles: D.maxHoles, regrow: D.regrow, fade: D.fade, chance: D.chance, wet: D.wet,
    rainMemory: D.rainMemory, stay: D.stay, spread: D.spread, burrow: D.burrow, wormTurn: deg(1.2), sandboxes: COURTYARD.sandboxes.map(rect), beds: COURTYARD.beds.map(rect),
    say: SAY, source: 'src/digging.js; src/sandpitmodels.js; src/sandbox.js; src/config.js DIGGING, ITEMS, COURTYARD; src/foundry-sandpit.js',
  } };
}
