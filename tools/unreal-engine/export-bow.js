// #3065 (part of #2714): the bow, its quiver and the cushion box they lie in at the foot of the NW stair by Hus C (src/bow.js,
// src/patio.js dynbox with `inside: 'bow'`, FURNITURE) for Unreal. The world's own box is furniture outside every zone that
// takes furniture, so this builds the same box with the same builder at the world box's pose, and the Bow on it as main.js
// does. The lid (an Openable 'flap', kind 'cabinet') becomes a storage row, the bow a carry thing (its row last, as the
// wands') and one arrow a still node (`furn_bow_arrow`, lying in the box beside the quiver): BP_LundenNerf hides it in the
// game and shows it on the string while the bow is drawn, and its mesh is the arrows' (bow_archery.py). The quiver lies in
// the box as the web's lid contents (drawn here always: the shut lid hides it). All are loose things of the l1007 zone (as
// the letterbox's hatch and binoculars), so the lid and the bow are kept like the other things without a copy of another zone.
import * as THREE from 'three';

export const BOW_BOX_ID = 'furn_bow_box';
export const BOW_ID = 'furn_bow';
export const BOW_ARROW_ID = 'furn_bow_arrow';

/** The box (with its lid and the quiver), the bow and the spare arrow, at the world's bow box; null when the world has none. */
export async function exportBow(world, camera) {
  const piece = world.furniture?.movable?.find((p) => p.item?.type === 'dynbox' && p.item.inside === 'bow');
  if (!piece) return null;
  const { dynbox } = await import('../../src/patio.js');
  const { Bow, arrowGeometry } = await import('../../src/bow.js');
  piece.object.updateWorldMatrix(true, false);
  const root = new THREE.Group(), box = dynbox(piece.item);
  piece.object.matrixWorld.decompose(box.position, box.quaternion, box.scale);
  root.add(box);
  box.updateWorldMatrix(true, true);
  const scratch = new THREE.Group(); // (the Bow's pick box and the unused arrow pool stay out of the export)
  const arrows = { fire() {} };
  const bow = new Bow(scratch, camera, box, arrows);
  bow.model.visible = true;
  bow.model.remove(bow.string, bow.nocked); // (a Line draws no mesh; the drawn string and the nocked arrow are bow_archery.py's)
  root.attach(bow.model); // (its home pose is in world coordinates, root at the origin)
  const info = box.userData.box;
  info.lid.contents.visible = true; // (the web draws the quiver while the lid is open; here the shut lid hides it)
  // the spare arrow: beside the quiver on the box's bottom, along the box (box frame: x along, y up, z front)
  const arrow = new THREE.Mesh(arrowGeometry(), bow.model.children[0].material);
  arrow.position.set(-info.L / 2 + info.t + 0.06, 0.06, 0.17);
  arrow.rotation.set(0, Math.PI / 2, 0);
  box.add(arrow);
  box.updateWorldMatrix(true, true);
  root.attach(arrow);
  return { root, box, lid: info.lid, seat: piece.object.userData.interact, bow, arrow, source: `src/bow.js#Bow; src/patio.js#dynbox; src/config.js#FURNITURE (inside: 'bow')` };
}
