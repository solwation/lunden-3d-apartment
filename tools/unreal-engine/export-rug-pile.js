// #2860: the long pile of the L1007 rugs (src/furniture.js longPileMesh, bindRugMaterials). Both of the web's long-pile
// looks replace the rug's flat mesh: the living-room rug's choice Blågrå långlugg (its own tinted plush) and every rug's
// separate surface Lugg = Lång lugg (a shag over the flat mesh's outline that wears the chosen textile). Each is built by the
// web's own surface, copied into one zone of its own and shown by Unreal in place of the flat mesh.
// #3525: so is a whole other rug in its place (`print` in src/config.js, #3528), a flat one with a picture.
import * as THREE from 'three';
import { LONG_PILE } from '../../src/config.js';
import { PILE_CHOICES, materialChoice, materialChoices } from '../../src/materialcatalog.js';
import { wateringRandom } from './export-watering.js';

export const RUG_PILE_ZONE = 'l1007-rug-pile';
export const TALL_CHOICE = 'rug-longpile-bluegrey';

/** The choice that lays another rug in this one's place, or undefined. */
export const printChoice = (webId) => materialChoices('matta', webId).find(choice => choice.image);

/** Starts loading the pictures of the rugs that have one and waits for them (`settle`: export-scene.js settleImages). */
export function loadPrints(rugs, settle) {
  for (const { webId, textile } of rugs) {
    const print = printChoice(webId), original = textile.choice;
    if (print) { textile.apply(print.id); textile.apply(original); }
  }
  return settle();
}

/** `rugs`: [{ webId, part (the exported atom), textile, pile (the web surfaces) }], their pictures loaded (loadPrints). Returns the zone root and, per rug, the
 * rows furnitureMaterials carries. `name` gives a copied material its export key (nameInteractionMaterial). */
export function rugPileZone(rugs, formatVersion, name) {
  const root = new THREE.Group();
  root.name = RUG_PILE_ZONE;
  root.userData = { id: RUG_PILE_ZONE, zone: RUG_PILE_ZONE, kind: 'zone', formatVersion };
  const rows = new Map();
  let triangles = 0;
  const emit = (mesh, id, key) => {
    mesh.updateWorldMatrix(true, false);
    const node = new THREE.Mesh(mesh.geometry, name(mesh.material.clone(), key));
    node.name = id;
    node.userData = { id, zone: RUG_PILE_ZONE, kind: 'interactive' };
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += mesh.geometry.index.count / 3;
    return id;
  };
  // The pile meshes allocate three.js ids from Math.random: keep the export's seeded sequence for what follows.
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2860);
  try {
    rugs.forEach(({ webId, part, textile, pile }, n) => {
      const group = part.object, original = { textile: textile.choice, pile: pile.choice };
      const piles = () => group.children.filter(child => child.isMesh && child.userData.longPile);
      try {
        const row = { surface: pile.id, name: pile.name, lift: Math.round(LONG_PILE.fiberHeight * 1e5) / 1e3,
          choices: PILE_CHOICES.map(({ id, name: label }) => ({ id, name: label })) };
        textile.apply('original');
        pile.apply('pile-long');
        const shag = piles().filter(mesh => mesh.visible && mesh.geometry.getAttribute('uv'));
        if (shag.length !== 1) throw Error('Expected one long-pile shag on ' + webId);
        row.shag = emit(shag[0], `rug-pile-${n}-shag`, `lunden_rug_shag_${n}_vc`);
        pile.apply('original');
        const tall = materialChoice(TALL_CHOICE);
        textile.apply(TALL_CHOICE);
        if (textile.choice === TALL_CHOICE) {
          const plush = piles().filter(mesh => mesh.visible && !mesh.geometry.getAttribute('uv'));
          if (plush.length !== 1) throw Error('Expected one Blågrå långlugg plush on ' + webId);
          row.tall = { choice: TALL_CHOICE, name: tall.name, node: emit(plush[0], `rug-pile-${n}-tall`, 'lunden_rug_longpile_vc'), lift: row.lift };
        }
        const print = printChoice(webId);
        if (print) {
          if (row.tall) throw Error('Two rugs of their own on ' + webId); // (Unreal keeps one mesh for it)
          textile.apply('original');
          const top = group.userData.rugTop;
          textile.apply(print.id);
          const shown = group.children.filter(child => child.isMesh && child.visible);
          if (textile.choice !== print.id || shown.length !== 1 || !shown[0].material.map?.image?.width) throw Error('Expected one loaded rug with a picture on ' + webId);
          row.tall = { choice: print.id, name: print.name, node: emit(shown[0], `rug-pile-${n}-print`, `lunden_rug_print_${n}`),
            lift: Math.round((group.userData.rugTop - top) * 1e5) / 1e3 };
        }
        rows.set(webId, row);
      } finally {
        textile.apply(original.textile);
        pile.apply(original.pile);
      }
    });
  } finally {
    Math.random = sceneRandom;
  }
  return { root, triangles, rows };
}
