// #2619: the visitor's arm and hand round a held thing (src/hand.js) for the Unreal export. The web's own Hand class is
// built once on a bare camera and posed for each carry item's held pose exactly as Hand.update does for a held thing
// (its `grip` or the right edge of its box, `handPose: 'palm'` on an open palm, the curl from `handCurl` / HAND.boxCurl /
// HAND.palmCurl). Unreal attaches three meshes to the camera at these poses (build_hand.py). Nothing here moves: a held
// thing keeps its pose in the view, so the arm does too. Not exported: the hug (both arms, Pingping and Miele are not in
// Unreal), the reach, petting, washing, the suit and the bicycle grips, the avatar's own skin and sleeve colours (#1215),
// rings and watches; the defaults HAND.skin / HAND.sleeve and a long sleeve are used.
import * as THREE from 'three';
import { Hand } from '../../src/hand.js';
import { HAND } from '../../src/config.js';

const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const view = (v) => [-v.z, v.x, v.y]; // camera space → Unreal camera space (X ahead, Y right, Z up), as carryData
const swap = (v) => [v.x, v.z, v.y]; // a mesh's own frame → Unreal's (as the glTF import), so axes() below applies
const E = [['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]];

let hand = null;
function theHand() {
  if (!hand) hand = new Hand(new THREE.PerspectiveCamera(), new THREE.Scene());
  return hand;
}

/** One mesh in Unreal centimetres, in its own (swapped) frame: positions and normals per vertex, the shade the web's
 *  vertex colour gives it (1 without colours) and triangles. `poses` (optional) are further position/normal sets with
 *  the same vertices (the hand's morph targets). */
function meshData(geometry, poses = []) {
  const g = geometry.index ? geometry : geometry.clone();
  const index = g.index ? Array.from(g.index.array) : [...Array(g.attributes.position.count).keys()];
  const sets = [{ position: g.attributes.position, normal: g.attributes.normal }, ...poses];
  const v = new THREE.Vector3();
  const pack = (attr, k) => {
    const out = [];
    for (let i = 0; i < attr.count; i++) out.push(...swap(v.fromBufferAttribute(attr, i)).map((x) => r4(k * x)));
    return out;
  };
  const colour = g.attributes.color;
  return {
    poses: sets.map((s) => ({ position: pack(s.position, 100), normal: pack(s.normal, 1) })),
    shade: colour ? Array.from({ length: colour.count }, (_, i) => r4(colour.getX(i))) : null,
    triangles: index, // (three's corner order: the swap mirrors the frame, so hand_arm.py lists each triangle the other way round)
  };
}

/** The meshes and colours, once per export (measurements interaction.carry.hand). */
export function handMeshes() {
  const h = theHand(), geo = h.hand.geometry;
  return {
    // the hand relaxed (pose 0) and closed round a handle (pose 1); a curl c is pose 0 + c x (pose 1 - pose 0)
    hand: meshData(geo, [{ position: geo.morphAttributes.position[0], normal: geo.morphAttributes.normal[0] }]),
    cuff: meshData(h.cuff.geometry),
    arm: meshData(h.arm.geometry), // length 1 along its own Y (web z), scaled to the shoulder-cuff distance
    colours: { skin: HAND.skin, skinGlow: HAND.skinGlow, sleeve: HAND.sleeve },
    roughness: { skin: 0.62, sleeve: 0.85 },
    source: 'src/hand.js Hand (buildHand, cuffGeometry, sleeveGeometry), src/config.js HAND, HAND_SURFACE',
  };
}

/** How the hand holds holdable `h` when the thing is at `pos` / `quat` (/ `scale`) in the camera's frame: null for a
 *  hug, else the curl and the three parts' poses in Unreal camera space (location cm, axes, scale in the mesh frame).
 *  Call while h.model is detached from its parent or not at all: Hand.gripOf takes the model out of its parent. */
export function handPose(h, pos, quat, scale = new THREE.Vector3(1, 1, 1)) {
  if (h.handPose === 'hug') return null;
  const hand = theHand(), palm = h.handPose === 'palm';
  const model = new THREE.Matrix4().compose(pos, quat, scale);
  hand.pose(hand.gripOf(h).clone().applyMatrix4(model), palm ? 'palm' : 'grip');
  const curl = h.handCurl ?? (palm ? HAND.palmCurl : h.grip ? 1 : HAND.boxCurl);
  const part = (m) => ({
    location: view(m.position).map((x) => r4(100 * x)),
    axes: Object.fromEntries(E.map(([k, e]) => [k, view(new THREE.Vector3(...e).applyQuaternion(m.quaternion)).map(r4)])),
    scale: swap(m.scale).map(r4),
  });
  return { curl: r4(curl), mode: palm ? 'palm' : 'grip', parts: { hand: part(hand.hand), cuff: part(hand.cuff), arm: part(hand.arm) } };
}
