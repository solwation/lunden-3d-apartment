import { topColour } from './avatarwear.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { HAND as H, HAND_SURFACE as SURFACE, BICYCLE_GRIP as BIKE_GRIP, AVATAR_RING as RING, AVATAR_WRIST as WRIST, wristValue } from './config.js';

// The visitor's right arm and hand (#195, #238), children of the camera, in the lower right of the view. Hidden
// while the hand is empty. Holding something (holdable.js, a cup), the hand closes round the held thing's grip
// point — `grip` ([x, y, z] in the thing's own frame) if it has one, else round the right edge of its box — or, for a
// thing with `handPose: 'palm'` (the basketball), carries it on an open palm turned up; `handPose: 'hug'` (Pingping, #269):
// both arms round it, the hands on its sides at its `hugGrips` (right, left; the left arm is the right one mirrored); it follows the thing as it
// swings, tips or is drunk from. Petting the cat with an empty hand, the palm strokes its head and back (#242). E on a door, a cabinet, a tap, a switch …: the arm reaches out towards it (~0.35 s)
// with the fingers opening, and back.
// #636: with the Spider-Man suit on (`suit`, fed by spidersuit.js) both arms show what it does: climbing a wall (both
// hands flat on it, alternating along the way you move at the pace you move, gripping on the pull), shooting a web (the
// right hand in the classic pose: palm up, index and little finger out, middle and ring finger folded in, kept up for
// `HAND.suit.webHold` s after the shot) and swinging (that hand points at the anchor, the other open beside it). The left
// arm is the mirrored frame of the hug (#269). No new meshes: one more morph target (`web`).
// The hand is one mesh: a shaped palm/wrist surface and five continuous fingers with soft knuckles and nails, and the bare
// wrist, built in four poses that are its morph targets (relaxed | closed round a handle | spread for a reach | the web pose).
// The sleeve is a tapering tube from the shoulder with a cuff at the wrist. Three meshes, no shadows.

const skin = new THREE.MeshStandardMaterial({ color: H.skin, roughness: 0.62, emissive: H.skinGlow, emissiveIntensity: 1, vertexColors: true });
const SKIN = { color: new THREE.Color(H.skin), wet: new THREE.Color(H.skin).multiplyScalar(0.88), rough: 0.62, wetRough: 0.24 };
// #1215: the arm follows the player's avatar (look.skin, look.top, look.sleeves); HAND.skin / HAND.sleeve are the defaults
const OWN = { skin: H.skin, sleeve: H.sleeve, long: true, suit: false, ring: 0, metal: 0, bracelet: 0, watch: 0, glow: new THREE.Color(H.skinGlow) };
// #1324: the avatar's ring (look.ring 1-5 the left hand, 6-10 the right; look.metal) on the first-person hand: a thin band on its own morphing mesh (the same four poses), metal colour from config.js AVATAR_RING
const ringMat = new THREE.MeshStandardMaterial({ color: RING.colours[0], roughness: 0.4, metalness: 0.3 });
// #1334: bracelet / watch parts: the metal (ringMat), a strap per watch model, the dial and the face mark
const wristMat = { strap: WRIST.strap.map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.7 })), dial: new THREE.MeshStandardMaterial({ color: WRIST.dial, roughness: 0.3 }),
  face: new THREE.MeshStandardMaterial({ color: WRIST.face, roughness: 0.5, emissive: WRIST.face, emissiveIntensity: 0.25 }) };
const lum = (c) => { const k = new THREE.Color(c); return 0.3 * k.r + 0.59 * k.g + 0.11 * k.b; };
// water drops on wet hands (#437): little flattened beads on the back of the hand and the fingers
const dropMat = new THREE.MeshStandardMaterial({ color: 0xf2f8fc, roughness: 0.03, metalness: 0.1, transparent: true, opacity: 0.85, depthWrite: false });
function dropsGeometry() {
  const parts = [], rnd = (k) => ((Math.sin(k * 91.7) * 43758.5) % 1 + 1) % 1;
  for (let i = 0; i < 14; i++) {
    const r = 0.0028 + rnd(i + 1) * 0.0022, onFinger = i >= 7, f = FINGERS[i % 4];
    const y = onFinger ? f.y : -0.03 + rnd(i + 7) * 0.06, z = onFinger ? f.z + 0.012 + rnd(i + 3) * 0.035 : 0.025 + rnd(i + 5) * 0.065;
    for (const side of [-1, 1]) { // the back of the hand and the palm
      const g = new THREE.SphereGeometry(r, 8, 5).scale(0.55, 1, 1).translate(side * (onFinger ? 0.0085 : 0.0155), y + side * 0.004, z - side * 0.006);
      g.deleteAttribute('uv');
      parts.push(g);
    }
  }
  return mergeGeometries(parts).scale(H.size, H.size, H.size);
}
const sleeve = new THREE.MeshStandardMaterial({ color: H.sleeve, roughness: 0.85 });
/** The Spider-Man suit on (#597): red gloves and a blue sleeve; off: skin and the usual sleeve again. */
export function suitHands(on, red = 0xc8202a, blue = 0x1d3f9a) {
  if (OWN.suit !== on) { skin.vertexColors = !on; skin.needsUpdate = true; } // gloves retain their uniform red finish
  OWN.suit = on;
  SKIN.color.set(on ? red : OWN.skin); SKIN.wet.copy(SKIN.color).multiplyScalar(0.88);
  skin.color.copy(SKIN.color); skin.emissive.copy(on ? new THREE.Color(0) : OWN.glow);
  sleeve.color.set(on ? blue : OWN.sleeve);
  armsChanged?.();
}
let armsChanged = null;
/** The player's own look (#1215): skin tone, top colour and sleeve length (0 = short: the bare arm, no cuff). Works at once. */
export function handLook(look) {
  OWN.skin = Number.isFinite(look?.skin) ? look.skin : H.skin;
  OWN.sleeve = Number.isFinite(look?.top) ? topColour(look) : H.sleeve; // #3574
  OWN.long = !!(Number(look?.sleeves) > 0);
  OWN.ring = Number.isInteger(look?.ring) && look.ring >= 1 && look.ring <= 10 ? look.ring : 0; // #1324
  OWN.metal = Number.isInteger(look?.metal) && look.metal >= 0 && look.metal < RING.colours.length ? look.metal : 0;
  OWN.bracelet = wristValue(look?.bracelet); OWN.watch = wristValue(look?.watch); // #1334
  ringMat.color.set(RING.colours[OWN.metal]); ringMat.emissive.set(RING.colours[OWN.metal]).multiplyScalar(0.3); // (no environment map: a little glow instead of a metal sheen)
  OWN.glow.set(H.skinGlow).multiplyScalar(Math.min(1.4, lum(OWN.skin) / lum(H.skin)));
  if (!OWN.suit) { SKIN.color.set(OWN.skin); SKIN.wet.copy(SKIN.color).multiplyScalar(0.88); skin.color.copy(SKIN.color); skin.emissive.copy(OWN.glow); sleeve.color.set(OWN.sleeve); }
  armsChanged?.();
}

// The hand's frame: the wrist at the origin, the fingers towards +z, the palm facing +x, the thumb on top (+y) —
// a right hand with its palm to the left, as it comes from the shoulder in the lower right of the view.
const FINGERS = [ // knuckle (y, z), radius, length — index to little finger
  { y: 0.029, z: 0.097, r: 0.0094, l: 0.074 },
  { y: 0.0095, z: 0.1, r: 0.0097, l: 0.082 },
  { y: -0.0095, z: 0.097, r: 0.0092, l: 0.076 },
  { y: -0.028, z: 0.089, r: 0.0082, l: 0.06 },
];
const PHALANX = [0.45, 0.31, 0.24]; // share of a finger's length per joint
const POSES = {
  // fingers: bend at the three joints (rad, towards the palm); spread: fan (rad about x, + = towards the little finger)
  // thumb: base turn up / towards the palm, then its two joints
  relaxed: { fingers: [0.22, 0.28, 0.16], spread: [-0.05, -0.01, 0.03, 0.07], thumb: { up: 0.62, in: 0.42, bend: [0.18, 0.15] } },
  grip: { fingers: [1.15, 1.45, 0.9], spread: [0, 0, 0, 0], thumb: { up: 0.28, in: 0.95, bend: [0.4, 0.55] } },
  spread: { fingers: [0.04, 0.05, 0.02], spread: [-0.17, -0.05, 0.07, 0.19], thumb: { up: 0.85, in: 0.12, bend: [0.02, 0.0] } },
  // the web shooter's hand (#636): `fingers` per finger (index … little): index and little finger out, middle and ring finger
  // folded into the palm, the thumb over them
  web: { fingers: [[0.04, 0.05, 0.02], [1.2, 1.5, 0.95], [1.2, 1.5, 0.95], [0.05, 0.06, 0.02]], spread: [-0.22, 0, 0, 0.34], thumb: { up: 0.2, in: 1.0, bend: [0.5, 0.6] } },
};

const Y = new THREE.Vector3(0, 1, 0), X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1);

function profile(table, t, column = 1) {
  for (let i = 1; i < table.length; i++) if (t <= table[i][0]) {
    const [a, b] = [table[i - 1], table[i]], k = (t - a[0]) / (b[0] - a[0]);
    return THREE.MathUtils.lerp(a[column], b[column], k);
  }
  return table.at(-1)[column];
}

/** Indexed grids keep shared normals at rings; all poses use exactly the same topology. */
function surface(rows, columns, point, closed = true) {
  const positions = [], indices = [];
  const count = closed ? columns : columns + 1;
  for (let j = 0; j <= rows; j++) for (let i = 0; i < count; i++) positions.push(...point(j / rows, i * Math.PI * 2 / columns));
  for (let j = 0; j < rows; j++) for (let i = 0; i < columns; i++) {
    const a = j * count + i, b = j * count + (i + 1) % count;
    indices.push(a, b, a + count, b, b + count, a + count);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);geometry.computeVertexNormals();
  return geometry;
}

/** Skin follows the existing phalanx frames through each knuckle, instead of overlapping capsules. */
function chain(parts, start, q0, lens, radii, bends) {
  const p = start.clone(), q = q0.clone(), points = [p.clone()];
  lens.forEach((len, k) => {
    q.multiply(new THREE.Quaternion().setFromAxisAngle(Y, bends[k]));
    const direction = Z.clone().applyQuaternion(q);
    points.push(p.clone().addScaledVector(direction, len / 2));
    p.add(Z.clone().applyQuaternion(q).multiplyScalar(len - radii[k] * 0.35)); // the next joint overlaps a little
    points.push(p.clone());
  });
  const curve = new THREE.CatmullRomCurve3(points), axisY = Y.clone().applyQuaternion(q0);
  const finger = surface(SURFACE.fingerSteps, SURFACE.radial, (t, angle) => {
    const at = curve.getPoint(t), tangent = curve.getTangent(t), axisX = axisY.clone().cross(tangent).normalize();
    const r = radii[0] * profile(SURFACE.fingerShape, t);
    return at.addScaledVector(axisX, Math.cos(angle) * r * SURFACE.fingerDepth).addScaledVector(axisY, Math.sin(angle) * r).toArray();
  });
  parts.push(finger);
  // A shallow dorsal nail shares the hand's draw/material/morphs; no extra texture or per-frame update.
  const n = SURFACE.nail;
  const nail = surface(n.steps, n.radial, (v, angle) => {
    const t = THREE.MathUtils.lerp(n.from, n.to, v), u = angle / (Math.PI * 2), phi = (1 - 2 * u) * n.arc;
    const at = curve.getPoint(t), tangent = curve.getTangent(t), axisX = axisY.clone().cross(tangent).normalize();
    const r = radii[0] * profile(SURFACE.fingerShape, t);
    return at.addScaledVector(axisX, -Math.cos(phi) * r * SURFACE.fingerDepth - n.depth * Math.sin(Math.PI * u) * Math.sin(Math.PI * v))
      .addScaledVector(axisY, Math.sin(phi) * r).toArray();
  }, false);
  nail.userData.shade = n.shade;parts.push(nail);
}

// Only the palm's back changes with finger flex. Its three front creases are immutable,
// so project them once rather than repeating the same triangle intersections for every morph/instance.
let palmCreases = null;

/** The hand in one pose: every pose has the same vertices in the same order (they are morph targets). */
function handGeometry(pose) {
  const parts = [];
  const table = SURFACE.palm, min = table[0][0], max = table.at(-1)[0];
  const palmPoint = (z, angle) => {
    const t = (z - min) / (max - min), y = Math.sin(angle) * profile(table, z);
    const front = Math.max(0, Math.cos(angle)), back = Math.max(0, -Math.cos(angle));
    const mound = SURFACE.thenar, tendons = SURFACE.tendons;
    const thumb = mound.depth * Math.exp(-(((y - mound.y) / mound.width) ** 2) - ((z - mound.z) / mound.length) ** 2);
    const fade = Math.max(0, Math.sin(Math.PI * THREE.MathUtils.clamp((z - tendons.from) / (tendons.to - tendons.from), 0, 1)));
    const ridges = FINGERS.reduce((sum, f) => sum + Math.exp(-(((y - f.y * t) / tendons.width) ** 2)), 0) * fade * tendons.depth;
    const k = SURFACE.knuckle;
    const knuckles = FINGERS.reduce((sum, f, i) => {
      const flex = Array.isArray(pose.fingers[0]) ? pose.fingers[i][0] : pose.fingers[0];
      const amount = THREE.MathUtils.lerp(k.relaxed, 1, THREE.MathUtils.clamp(flex, 0, 1));
      return sum + amount * k.depth * Math.exp(-(((y - f.y) / k.width) ** 2) - ((z - f.z + k.offset) / k.length) ** 2);
    }, 0);
    const x = front * profile(table, z, 3) - back * profile(table, z, 2) + front ** 3 * thumb - back ** 3 * ridges - back * knuckles;
    return [x, y, z + t ** SURFACE.knuckleEdgePower * (profile(SURFACE.knuckles, y) - max)];
  };
  const palm = surface(SURFACE.palmSteps, SURFACE.palmRadial, (t, angle) => palmPoint(THREE.MathUtils.lerp(min, max, t), angle));
  parts.push(palm);
  parts.push(surface(1, SURFACE.palmRadial, (t, angle) => {
    const edge = palmPoint(max, angle);
    return [edge[0] * (1 - t), edge[1] * (1 - t), THREE.MathUtils.lerp(edge[2], max, t)];
  }));
  if (!palmCreases) {
    const palmMesh = new THREE.Mesh(palm, skin), ray = new THREE.Raycaster(), hits = [];
    ray.ray.direction.set(-1, 0, 0);
    palmCreases = SURFACE.creases.paths.map(path => {
      const curve = new THREE.CatmullRomCurve3(path.map(([y, z]) => new THREE.Vector3(0, y, z)));
      const crease = surface(SURFACE.creases.steps, 1, (t, angle) => {
        const at = curve.getPoint(t), tangent = curve.getTangent(t), offset = (angle / Math.PI - 1) * SURFACE.creases.width;
        const y = at.y + tangent.z * offset, z = at.z - tangent.y * offset;
        ray.ray.origin.set(1, y, z);hits.length = 0;ray.intersectObject(palmMesh, false, hits);
        return [hits[0].point.x + SURFACE.creases.lift, y, z];
      }, false);
      crease.userData.shade = SURFACE.creases.shade;return crease;
    });
  }
  parts.push(...palmCreases);
  FINGERS.forEach((f, i) => {
    const q = new THREE.Quaternion().setFromAxisAngle(X, pose.spread[i]);
    chain(parts, new THREE.Vector3(0.002, f.y, f.z - 0.006), q, PHALANX.map((s) => s * f.l), [f.r, f.r * 0.93, f.r * 0.86], Array.isArray(pose.fingers[0]) ? pose.fingers[i] : pose.fingers);
  });
  // the thumb: from the wrist end of the palm, turned up (+y) and in towards the palm (+x), its metacarpal included
  const t = pose.thumb;
  const q = new THREE.Quaternion().setFromAxisAngle(X, -t.up).multiply(new THREE.Quaternion().setFromAxisAngle(Y, t.in));
  chain(parts, new THREE.Vector3(...SURFACE.thumbStart), q, [0.045, 0.034, 0.028], [0.0125, 0.0108, 0.0098], [0, ...t.bend]);
  const geo = mergeGeometries(parts.map((g) => {
    g.deleteAttribute('uv');const shade = g.userData.shade ?? 1;
    const colors = new Float32Array(g.attributes.position.count * 3).fill(shade);
    g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return g; // every authored surface is indexed; retain sharing through all four morphs
  }));
  return geo.scale(H.size, H.size, H.size);
}

/** #1324: the ring on finger `k` (0 thumb, 1 index … 4 little) in one pose: a thin torus round the first free joint (the proximal phalanx), same vertex order in every pose. */
function ringGeometry(pose, k) {
  const m = new THREE.Matrix4(), one = new THREE.Vector3(1, 1, 1);
  let start, q, len, r;
  if (k === 0) { // the thumb: the metacarpal (no bend) first, the ring on the second joint
    const t = pose.thumb, q0 = new THREE.Quaternion().setFromAxisAngle(X, -t.up).multiply(new THREE.Quaternion().setFromAxisAngle(Y, t.in));
    start = new THREE.Vector3(...SURFACE.thumbStart).add(Z.clone().applyQuaternion(q0).multiplyScalar(0.045 - 0.0125 * 0.35));
    q = q0.multiply(new THREE.Quaternion().setFromAxisAngle(Y, t.bend[0])); len = 0.034; r = 0.0108;
  } else {
    const f = FINGERS[k - 1], b = Array.isArray(pose.fingers[0]) ? pose.fingers[k - 1] : pose.fingers;
    q = new THREE.Quaternion().setFromAxisAngle(X, pose.spread[k - 1]).multiply(new THREE.Quaternion().setFromAxisAngle(Y, b[0]));
    start = new THREE.Vector3(0.002, f.y, f.z - 0.006); len = PHALANX[0] * f.l; r = f.r;
  }
  const at = start.add(Z.clone().applyQuaternion(q).multiplyScalar(len * 0.6));
  const g = new THREE.TorusGeometry(r - RING.sink, RING.tube, 4, 12).applyMatrix4(m.compose(at, q, one)); // (the torus' axis is z, the finger's)
  g.deleteAttribute('uv');
  return g.toNonIndexed().scale(H.size, H.size, H.size);
}
/** #1334: a bracelet (`kind` 'bracelet', model 1-3) or a watch ('watch') on the wrist of the right hand's frame (the palm faces +x, so the back of the hand and the watch's face are −x; the left
 * hand is this mirrored): an ellipse round the wrist at z, as the avatar's (AVATAR_WRIST). Returns [geometry, material] parts, unscaled by the hand's size until the end. */
function wristParts(kind, model) {
  const [hx, hy] = WRIST.fp.half, z = kind === 'watch' ? WRIST.fp.watchZ : WRIST.fp.braceletZ;
  const solid = (g) => { g.deleteAttribute('uv'); return (g.index ? g.toNonIndexed() : g).scale(H.size, H.size, H.size); };
  const out = [];
  if (kind === 'bracelet') {
    if (model === 1) out.push([solid(new THREE.TorusGeometry(1, 0.0016, 4, 22).scale(hx + 0.0015, hy + 0.0015, 1).translate(0, -0.002, z)), ringMat]);
    else if (model === 2) for (const k of [-1, 1]) out.push([solid(new THREE.TorusGeometry(1, 0.0019, 4, 22).scale(hx + 0.0018, hy + 0.0018, 1).rotateX(k * 0.2).translate(0, -0.002, z)), ringMat]);
    else out.push([solid(new THREE.CylinderGeometry(1, 1, 0.011, 22, 1, true).rotateX(Math.PI / 2).scale(hx + 0.002, hy + 0.002, 1).translate(0, -0.002, z)), ringMat]);
  } else {
    const h = model === 3 ? 0.015 : 0.011, caseX = -(hx + 0.0042);
    out.push([solid(new THREE.CylinderGeometry(1, 1, h, 22, 1, true).rotateX(Math.PI / 2).scale(hx + 0.0016, hy + 0.0016, 1).translate(0, -0.002, z)), wristMat.strap[model - 1]]);
    if (model === 1) {
      out.push([solid(new THREE.CylinderGeometry(0.0155, 0.0155, 0.006, 14).rotateZ(Math.PI / 2).translate(caseX, -0.002, z)), ringMat]);
      out.push([solid(new THREE.CylinderGeometry(0.0125, 0.0125, 0.0012, 14).rotateZ(Math.PI / 2).translate(caseX - 0.0034, -0.002, z)), wristMat.face]);
    } else if (model === 2) {
      out.push([solid(new THREE.BoxGeometry(0.0055, 0.02, 0.025).translate(caseX, -0.002, z)), ringMat]);
      out.push([solid(new THREE.BoxGeometry(0.0012, 0.016, 0.02).translate(caseX - 0.003, -0.002, z)), wristMat.dial]);
    } else {
      out.push([solid(new THREE.CylinderGeometry(0.0195, 0.0195, 0.0085, 16).rotateZ(Math.PI / 2).translate(caseX, -0.002, z)), ringMat]);
      out.push([solid(new THREE.CylinderGeometry(0.0155, 0.0155, 0.0012, 16).rotateZ(Math.PI / 2).translate(caseX - 0.0045, -0.002, z)), wristMat.dial]);
    }
  }
  return out;
}
function buildRing(k) {
  const base = ringGeometry(POSES.relaxed, k), targets = [POSES.grip, POSES.spread, POSES.web].map((p) => ringGeometry(p, k));
  base.morphAttributes.position = targets.map((g) => g.getAttribute('position'));
  base.morphAttributes.normal = targets.map((g) => g.getAttribute('normal'));
  base.computeBoundingSphere();
  return base;
}

function buildHand() {
  const base = handGeometry(POSES.relaxed), targets = [POSES.grip, POSES.spread, POSES.web].map(handGeometry);
  base.morphAttributes.position = targets.map((g) => g.getAttribute('position'));
  base.morphAttributes.normal = targets.map((g) => g.getAttribute('normal'));
  base.computeBoundingSphere();
  return base;
}

/** The sleeve, length 1 along +z (scaled to the shoulder–cuff distance), wider at the shoulder. */
function sleeveGeometry(bare = false) {
  const table = bare ? SURFACE.bareArm : SURFACE.arm;
  const g = surface(table.length - 1, SURFACE.radial, (t, angle) => {
    const z = t * table.at(-1)[0];
    return [Math.cos(angle) * profile(table, z, 2), Math.sin(angle) * profile(table, z), z];
  });
  // The bare arm shares the vertex-coloured skin material; white preserves its chosen skin tone.
  g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(1), 3));
  return g;
}
/** The cuff: a rolled edge round the end of the sleeve (at z 0, the sleeve goes on towards −z). */
function cuffGeometry() {
  const parts = [
    new THREE.TorusGeometry(0.035, 0.0055, 6, 18).scale(0.85, 1, 1),
    new THREE.CylinderGeometry(0.036, 0.038, 0.035, 18, 1, true).rotateX(Math.PI / 2).scale(0.85, 1, 1).translate(0, 0, -0.017),
  ];
  return mergeGeometries(parts.map((g) => { g.deleteAttribute('uv'); return g.index ? g.toNonIndexed() : g; }));
}

const tmpBox = new THREE.Box3(), tmpM = new THREE.Matrix4(), up = new THREE.Vector3(0, 1, 0), rollQ = new THREE.Quaternion();
// where the held thing touches the hand, in the hand's frame (before its size): inside the closed fingers, or on the palm
const CONTACT = { grip: new THREE.Vector3(0.03, 0.002, 0.07), palm: new THREE.Vector3(0.024, 0, 0.06) };

export class Hand {
  constructor(camera, scene) {
    this.camera = camera;
    if (!camera.parent) scene.add(camera); // children of the camera only render in the scene
    this.hand = new THREE.Mesh(buildHand(), skin);
    this.hand.morphTargetInfluences = [0, 0, 0];
    this.cuff = new THREE.Mesh(cuffGeometry(), sleeve);
    this.arm = new THREE.Mesh(sleeveGeometry(), sleeve); // length 1 along +z
    this.armGeometries = { sleeve: this.arm.geometry, bare: sleeveGeometry(true) };
    for (const m of [this.hand, this.arm, this.cuff]) { m.visible = false; m.castShadow = false; m.renderOrder = 1; m.raycast = () => {}; m.frustumCulled = false; camera.add(m); }
    this.right = { hand: this.hand, arm: this.arm, cuff: this.cuff };
    armsChanged = () => this.applySleeves();
    // the left arm (#269, only for a hug): the same meshes in a mirrored frame (x → −x), posed like the right one
    this.mirror = new THREE.Group();
    this.mirror.scale.x = -1;
    camera.add(this.mirror);
    this.left = { hand: new THREE.Mesh(this.hand.geometry, skin), arm: new THREE.Mesh(this.arm.geometry, sleeve), cuff: new THREE.Mesh(this.cuff.geometry, sleeve) };
    this.left.hand.morphTargetInfluences = [0, 0, 0];
    for (const m of Object.values(this.left)) { m.visible = false; m.castShadow = false; m.renderOrder = 1; m.raycast = () => {}; m.frustumCulled = false; this.mirror.add(m); }
    // #1324: the ring meshes, created for the chosen finger (applyRing), children of the hand meshes (morph influences copied every frame)
    this.rings = { r: null, l: null, k: 0 };
    this.wrist = { meshes: [], key: '' }; // #1334: bracelets / watches on the wrists (applyWrist)
    this.sleeved = true;
    this.shoulder = new THREE.Vector3(...H.shoulder);
    this.rest = new THREE.Vector3(...H.rest);
    this.low = this.rest.clone().add(new THREE.Vector3(0.05, -0.25, 0.12)); // below the view
    this.reachT = 1;
    this.reachTo = new THREE.Vector3();
    this.grips = new WeakMap();
    // washing / drying the hands (#437): both hands rub at a world point for a while; wet ones glisten with drops
    this.rubT = 0; this.rubDur = 0; this.rubAt = new THREE.Vector3(); this.rubBoth = false;
    const dropsGeo = dropsGeometry();
    this.drops = [this.hand, this.left.hand].map((h) => {
      const d = new THREE.Mesh(dropsGeo, dropMat);
      Object.assign(d, { visible: false, castShadow: false, renderOrder: 2, frustumCulled: false });
      d.raycast = () => {};
      h.add(d);
      return d;
    });
    this.wet = 0;
    // the suit's arms (#636): `suit` is fed every frame by spidersuit.js (`feedHand`), `webT` = s left of the web pose
    this.suit = { on: false, climb: false, up: 0, side: 0, swing: null };
    this.webT = 0; this.sMix = 0; this.cPhase = 0; this.cAmp = 0; this.cDir = new THREE.Vector2(0, 1);
    this.applyRing(); // (the look may have been set before this hand existed)
    this.applyWrist();
  }

  /** Short sleeves (#1215): reuse the arm meshes with cached bare/sleeved geometry and material; hide the bare cuff. */
  applySleeves() {
    this.sleeved = OWN.long || OWN.suit;
    for (const side of [this.right, this.left]) {
      side.arm.material = this.sleeved ? sleeve : skin;
      side.arm.geometry = this.sleeved ? this.armGeometries.sleeve : this.armGeometries.bare;
    }
    this.cuff.visible = this.cuff.visible && this.sleeved;
    this.left.cuff.visible = this.left.cuff.visible && this.sleeved;
    this.applyRing();
    this.applyWrist();
  }

  /** #1324: the avatar's ring on its finger of the right or left hand (none under the suit's gloves). */
  applyRing() {
    const want = OWN.suit ? 0 : OWN.ring, k = want ? (want > 5 ? want - 6 : want - 1) : -1;
    if (want !== this.rings.k) {
      for (const key of ['r', 'l']) { const m = this.rings[key]; if (m) { m.parent?.remove(m); m.geometry.dispose(); this.rings[key] = null; } }
      if (k >= 0) {
        const geometry = buildRing(k), host = want > 5 ? this.hand : this.left.hand;
        const m = new THREE.Mesh(geometry, ringMat);
        m.morphTargetInfluences = [0, 0, 0];
        Object.assign(m, { castShadow: false, renderOrder: 1, frustumCulled: false }); m.raycast = () => {};
        host.add(m);
        this.rings[want > 5 ? 'r' : 'l'] = m;
      }
      this.rings.k = want;
    }
  }

  /** #1334: the avatar's bracelets and watches (value 1-3 the left wrist, 4-6 the right; none under the suit's gloves): static parts on the hand meshes, built when the look changes. */
  applyWrist() {
    const b = OWN.suit ? 0 : OWN.bracelet, w = OWN.suit ? 0 : OWN.watch, key = `${b}.${w}`;
    if (key === this.wrist.key) return;
    for (const m of this.wrist.meshes) { m.parent?.remove(m); m.geometry.dispose(); }
    this.wrist.meshes = [];
    for (const [kind, v] of [['bracelet', b], ['watch', w]]) {
      if (!v) continue;
      const host = v > 3 ? this.hand : this.left.hand;
      for (const [geometry, material] of wristParts(kind, ((v - 1) % 3) + 1)) {
        const m = new THREE.Mesh(geometry, material);
        Object.assign(m, { castShadow: false, renderOrder: 1, frustumCulled: false }); m.raycast = () => {};
        host.add(m); this.wrist.meshes.push(m);
      }
    }
    this.wrist.key = key;
  }

  /** A web was shot (#636): the right hand takes the pose for HAND.suit.webHold s. */
  webShot() { if (this.suit.on) this.webT = H.suit.webHold; }

  /** Rub the hands at world point `p` for `secs` s (#437): under a tap (`both` hands) or against a towel. */
  rub(p, secs, both = true) {
    this.rubAt.copy(p);
    this.rubT = this.rubDur = secs;
    this.rubBoth = both;
    this.reachT = 1;
  }

  /** How wet the hands look, 0…1 (#437): a glossier, a little darker skin and drops. */
  setWet(k) {
    if (k === this.wet) return;
    this.wet = k;
    skin.color.copy(SKIN.color).lerp(SKIN.wet, k);
    skin.roughness = SKIN.rough + (SKIN.wetRough - SKIN.rough) * k;
    for (const d of this.drops) { d.visible = k > 0.02; d.scale.setScalar(0.4 + 0.6 * k); }
  }

  get visible() { return this.hand.visible; }

  /** The grip of a held thing, in its model's frame: its own `grip`, or round the right edge of its box, low. */
  gripOf(item) {
    if (this.grips.has(item)) return this.grips.get(item);
    let g;
    if (item.grip) g = new THREE.Vector3(...item.grip);
    else {
      const m = item.model, parent = m.parent, pos = m.position.clone(), q = m.quaternion.clone();
      m.removeFromParent(); m.position.set(0, 0, 0); m.quaternion.identity(); m.updateMatrixWorld(true);
      tmpBox.setFromObject(m);
      const c = tmpBox.getCenter(new THREE.Vector3()), s = tmpBox.getSize(new THREE.Vector3());
      g = new THREE.Vector3(c.x + Math.min(Math.max(0, s.x / 2 - 0.02), 0.05), tmpBox.min.y + Math.min(s.y * 0.35, 0.08), c.z + 0.01); // the fingers round its right edge, low
      m.position.copy(pos); m.quaternion.copy(q); parent?.add(m); m.updateMatrixWorld(true);
    }
    this.grips.set(item, g);
    return g;
  }

  /** E on something out there (world point `p`): reach towards it and back. */
  reach(p) {
    if (!p) return;
    this.camera.updateMatrixWorld();
    const local = this.camera.worldToLocal(p.clone());
    const d = local.clone().sub(this.rest);
    if (d.length() > H.reach) d.setLength(H.reach);
    this.reachTo.copy(this.rest).add(d);
    this.reachT = 0;
  }

  /** Place the hand so that its contact point (`mode` 'grip' / 'palm' / 'reach' / 'pet' / 'hug') is at `at` (camera space,
   * or the mirrored frame for the left side), the arm coming from the shoulder. 'palm' turns the palm up. */
  pose(at, mode = 'grip', side = this.right) {
    const { hand, cuff: cuffM, arm: armM } = side;
    const dir = at.clone().sub(this.shoulder).normalize();
    tmpM.lookAt(at.clone().add(dir), at, up); // its z axis = eye − target = along the arm
    hand.quaternion.setFromRotationMatrix(tmpM);
    if (mode === 'palm') {
      hand.quaternion.multiply(rollQ.setFromAxisAngle(Z, Math.PI / 2)); // the palm up, the thumb out
      if (H.palmPitch) hand.quaternion.multiply(rollQ.setFromAxisAngle(Y, H.palmPitch)); // level palm under carried ball (*guess*, #914)
    } else if (mode === 'pet') hand.quaternion.multiply(rollQ.setFromAxisAngle(Z, -Math.PI / 2)); // the palm down on the cat
    else if (mode === 'wall') { // the palm flat on a wall (#636): the fingers up (tipped `wallTilt` rad back), the palm forward, the thumb in
      const c = Math.cos(H.suit.wallTilt), s = Math.sin(H.suit.wallTilt);
      hand.quaternion.setFromRotationMatrix(tmpM.makeBasis(new THREE.Vector3(0, -s, -c), new THREE.Vector3(-1, 0, 0), new THREE.Vector3(0, c, -s)));
    }
    const contact = (mode === 'palm' || mode === 'pet' || mode === 'hug' || mode === 'wall' ? CONTACT.palm : mode === 'grip' ? CONTACT.grip : new THREE.Vector3(0.01, 0, 0.06)).clone().multiplyScalar(H.size);
    hand.position.copy(at).sub(contact.applyQuaternion(hand.quaternion)); // the wrist
    const cuff = new THREE.Vector3(0, 0, -H.cuff * H.size).applyQuaternion(hand.quaternion).add(hand.position);
    cuffM.position.copy(cuff);
    cuffM.quaternion.copy(hand.quaternion);
    const arm = cuff.clone().sub(this.shoulder), len = arm.length();
    tmpM.lookAt(cuff.clone().add(arm), cuff, up);
    armM.position.copy(this.shoulder);
    armM.quaternion.setFromRotationMatrix(tmpM);
    armM.scale.set(1, 1, Math.max(0.05, len - 0.012));
  }

  /** #984: grip the real model's rubber cylinders. Model matrix includes its yaw and supported pitch.
   * The mirrored left frame uses the same right-hand geometry; no extra arm meshes or world anchors. */
  bikeArms(bike) {
    this.camera.updateWorldMatrix(true, false);
    const modelToCamera = new THREE.Matrix4().copy(this.camera.matrixWorld).invert().multiply(bike.matrix);
    for (const [side, sign] of [[this.right, 1], [this.left, -1]]) {
      const at = new THREE.Vector3(BIKE_GRIP.x, BIKE_GRIP.y, sign * BIKE_GRIP.z).applyMatrix4(modelToCamera);
      const forward = new THREE.Vector3(1, 0, 0).transformDirection(modelToCamera);
      // Thumb points inward along the grip cylinder; fingers curl around its axis.
      const y = new THREE.Vector3(0, 0, -sign).transformDirection(modelToCamera);
      if (sign < 0) { at.x = -at.x; forward.x = -forward.x; y.x = -y.x; }
      const z = forward.addScaledVector(y, -forward.dot(y)).normalize();
      const x = y.clone().cross(z).normalize();
      const { hand, arm, cuff } = side;
      hand.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z));
      hand.position.copy(at).sub(CONTACT.grip.clone().multiplyScalar(H.size).applyQuaternion(hand.quaternion));
      cuff.position.set(0, 0, -H.cuff * H.size).applyQuaternion(hand.quaternion).add(hand.position);
      cuff.quaternion.copy(hand.quaternion);
      const direction = cuff.position.clone().sub(this.shoulder);
      arm.position.copy(this.shoulder);
      arm.quaternion.setFromRotationMatrix(new THREE.Matrix4().lookAt(cuff.position.clone().add(direction), cuff.position, up));
      arm.scale.set(1, 1, Math.max(.05, direction.length() - .012));
    }
  }

  /** `item`: the held thing (or null); `pet`: a world point on the cat being petted with the empty hand (#242), or null. */
  update(dt, item, pet = null, bike = null) {
    const held = item?.held && item.model?.parent === this.camera;
    let show = false, grip = 0, spread = 0, web = 0, hug = false, suitLeft = null;
    if (bike && !held) {
      this.bikeArms(bike);
      show = hug = true; grip = 1; this.reachT = 1;
    } else if (held && item.handPose === 'hug') { // both arms round it, a hand on each side (#269)
      item.model.updateMatrix();
      const [r, l] = item.hugGrips;
      this.pose(new THREE.Vector3(...r).applyMatrix4(item.model.matrix), 'hug');
      const pl = new THREE.Vector3(...l).applyMatrix4(item.model.matrix);
      pl.x = -pl.x; // into the mirrored frame
      this.pose(pl, 'hug', this.left);
      grip = H.hugCurl;
      show = hug = true;
      this.reachT = 1;
    } else if (held) {
      item.model.updateMatrix();
      const palm = item.handPose === 'palm';
      this.pose(this.gripOf(item).clone().applyMatrix4(item.model.matrix), palm ? 'palm' : 'grip');
      grip = item.handCurl ?? (palm ? H.palmCurl : item.grip ? 1 : H.boxCurl); // round a handle; a little cupped under a ball
      show = true;
      this.reachT = 1;
    } else if (pet) { // stroking the cat: the palm down on its head and back, the fingers relaxed
      this.camera.updateMatrixWorld();
      this.pose(this.camera.worldToLocal(pet.clone()), 'pet');
      grip = H.petCurl;
      show = true;
      this.reachT = 1;
    } else if ((suitLeft = this.suitArms(dt))) { // the Spider-Man suit (#636): climbing, shooting a web, swinging
      ({ grip, spread, web } = suitLeft.r);
      show = true;
      this.reachT = 1;
    } else if (this.rubT > 0) { // washing / drying (#437): out from below, a quick circling rub at the point, back
      this.rubT = Math.max(0, this.rubT - dt);
      const t = this.rubDur - this.rubT, ease = Math.min(1, t / 0.3, this.rubT / 0.3);
      this.camera.updateMatrixWorld();
      // towards the point, but kept in the lower part of the view (the stream is often further off and lower down)
      const at = this.camera.worldToLocal(this.rubAt.clone());
      at.setLength(Math.min(at.length(), 0.46));
      const fz = Math.max(0.3, -at.z);
      at.z = -fz;
      at.y = Math.min(-0.08, Math.max(at.y, -0.42 * fz));
      at.x = Math.min(0.32 * fz, Math.max(at.x, -0.32 * fz));
      const wob = new THREE.Vector3(Math.sin(t * 15) * 0.022, Math.cos(t * 11) * 0.008, Math.sin(t * 7.5) * 0.008);
      const right = at.clone().add(new THREE.Vector3(this.rubBoth ? 0.025 : 0, 0, 0)).add(wob);
      this.pose(this.low.clone().lerp(right, ease), 'pet');
      if (this.rubBoth) { // the left hand mirrored, rubbing against the right one
        const l = at.clone().add(new THREE.Vector3(-0.035, -0.012, 0)).sub(wob);
        l.x = -l.x;
        this.pose(this.low.clone().lerp(l, ease), 'reach', this.left);
        hug = true;
      }
      grip = 0.3;
      show = true;
    } else if (this.reachT < 1) {
      this.reachT = Math.min(1, this.reachT + dt / H.reachTime);
      const k = Math.sin(Math.PI * this.reachT);
      this.pose(this.low.clone().lerp(this.reachTo, k), 'reach'); // up from out of view, out to it and back
      spread = Math.min(1, k * 1.6); // the fingers open on the way out
      show = this.reachT < 1;
    }
    // the fingers ease towards the pose (closing round a thing just taken, opening for a reach)
    const inf = this.hand.morphTargetInfluences, a = Math.min(1, dt * 14);
    inf[0] += ((show ? grip : 0) - inf[0]) * a;
    inf[1] = spread;
    inf[2] += ((show ? web : 0) - inf[2]) * a;
    this.hand.visible = this.arm.visible = show; this.cuff.visible = show && this.sleeved;
    const lInf = this.left.hand.morphTargetInfluences, L = suitLeft?.l;
    if (L) { lInf[0] += (L.grip - lInf[0]) * a; lInf[1] = L.spread; lInf[2] += (L.web - lInf[2]) * a; }
    else { lInf[0] = inf[0]; lInf[1] = inf[1]; lInf[2] = inf[2]; }
    for (const m of Object.values(this.left)) m.visible = hug || !!L;
    const { r: ringR, l: ringL } = this.rings; // #1324: the ring follows its hand's fingers
    if (ringR) for (let i = 0; i < 3; i++) ringR.morphTargetInfluences[i] = inf[i];
    if (ringL) for (let i = 0; i < 3; i++) ringL.morphTargetInfluences[i] = lInf[i];
    this.left.cuff.visible = this.left.cuff.visible && this.sleeved;
    // on a wall / a strand the hands are drawn over it: the eyes are closer to the façade than the hands' reach (#636)
    skin.depthTest = sleeve.depthTest = !suitLeft || suitLeft.depth;
  }

  /** The suit's arms this frame (#636): { r, l } = the right / left hand's morph influences (`l` null = no left hand), the
   * arms posed; null when the suit does nothing now (the blend has run out). */
  suitArms(dt) {
    const S = H.suit, st = this.suit;
    if (!st.on) { this.webT = 0; this.sMix = 0; return null; }
    const webOn = this.webT > 0, swing = !!st.swing, climb = st.climb;
    if (webOn) this.webT = Math.max(0, this.webT - dt);
    const want = webOn || swing || climb;
    this.sMix = Math.min(1, Math.max(0, this.sMix + (want ? 1 : -1) * dt / (!webOn && !swing ? S.climbFade : S.webEase)));
    if (!want && this.sMix <= 0) return null;
    const k = this.sMix * this.sMix * (3 - 2 * this.sMix); // eased, hands come up from below the view
    // the climb's rhythm: one cycle per `climbStride` m, along the way you move (the hands alternate)
    const speed = Math.hypot(st.up, st.side);
    if (climb && speed > 0.05) {
      this.cDir.set(st.side / speed, st.up / speed);
      this.cPhase += speed / S.climbStride * Math.PI * 2 * dt;
    }
    this.cAmp += ((climb ? Math.min(1, speed / 0.8) : 0) - this.cAmp) * Math.min(1, dt * 10);
    const hold = (ph, mirror) => { // (in the hand's own frame: the left one mirrored) a hand on the wall at phase `ph`: reaches along the way (loose), grips on the pull
      const sn = Math.sin(ph), cs = Math.cos(ph), a = this.cAmp * S.climbReach;
      const at = new THREE.Vector3(S.climbAt[0] + this.cDir.x * a * sn * (mirror ? -1 : 1), S.climbAt[1] + this.cDir.y * a * sn,
        S.climbAt[2] + this.cAmp * 0.05 * Math.max(0, cs));
      const grip = 1 - this.cAmp * (0.5 + 0.5 * cs);
      return { at, grip, spread: (1 - grip) * 0.8, web: 0, mode: 'wall' };
    };
    let R, Lh = null;
    if (webOn || swing) { // the web hand: at the palm spot after a shot, towards the anchor on a strand
      let at, swingDirection;
      if (swing) { // follow the anchor within a comfortable camera-space pose, not all the way up/offscreen
        this.camera.updateMatrixWorld();
        swingDirection = this.camera.worldToLocal(st.swing.clone()).normalize();
        at = new THREE.Vector3(...S.swingAt).addScaledVector(swingDirection, S.swingFollow);
      } else {
        const kick = Math.max(0, 1 - (S.webHold - this.webT) / 0.12); // a small recoil when it leaves the hand
        at = new THREE.Vector3(...S.webAt); at.z += S.webKick * kick; at.y += S.webKick * 0.5 * kick;
      }
      R = { at, grip: 0, spread: 0, web: 1, mode: swing ? 'reach' : 'palm' };
      if (swing) {
        // The free left hand stays on its own side, lower and softly curled (left's mirrored frame).
        const direction = swingDirection.clone(); direction.x = -direction.x;
        Lh = { at: new THREE.Vector3(...S.swingLeftAt).addScaledVector(direction, S.swingLeftFollow),
          grip: S.swingLeftCurl, spread: S.swingLeftSpread, web: 0, mode: 'reach' };
      }
      else if (climb) Lh = hold(this.cPhase + Math.PI, true);
    } else { R = hold(this.cPhase, false); Lh = hold(this.cPhase + Math.PI, true); }
    this.pose(this.low.clone().lerp(R.at, k), R.mode);
    if (Lh) this.pose(this.low.clone().lerp(Lh.at, k), Lh.mode, this.left);
    return { r: R, l: Lh, depth: !(climb || swing) };
  }
}
