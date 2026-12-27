// #2823: first-person hand motions (reach, pet, rub/wet, two-arm hug, bicycle grip) and avatar look (skin, sleeve
// colour & length, ring, bracelet, watch) for Unreal (hand_arm.py, build_hand.py, build_handwash.py,
// build_yard_bicycle.py), derived directly from src/hand.js and src/config.js.
//
//   node tools/unreal-engine/hand-contract.mjs [--check] [--meshes <path>]
//
// Writes tools/unreal-engine/hand-contract.json (constants, palettes, ring transforms per pose, SHA-256 of the extra
// meshes, and live Hand fixtures checked by tests/hand-contract.test.mjs). With --meshes <path>, writes the extra
// meshes (spread hand pose, bare arm, water drops, 5 ring meshes, 3 bracelets, 3 watches) in Unreal cm for build_hand.py.
// #3233: the Spider-Man suit's hands too (suitHands: red gloves, blue sleeves; suitArms: the wall climb, the web shooter's
// pose and the swing), with the web pose mesh and live fixtures.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../..');
const OUT_JSON = path.join(HERE, 'hand-contract.json');

// Resolve bare 'three' and 'three/addons/*' from node_modules, THREE_DIR, or ~/.cache/three-0.170.0.
function findThreeDir() {
  const candidates = [
    process.env.THREE_DIR,
    path.join(ROOT, 'node_modules/three'),
    path.join(os.homedir(), '.cache/three-0.170.0'),
  ].filter(Boolean);
  for (const dir of candidates) {
    if (fs.existsSync(path.join(dir, 'build/three.module.js'))) return dir;
  }
  return null;
}

const threeDir = findThreeDir();
if (threeDir) {
  const mainUrl = pathToFileURL(path.join(threeDir, 'build/three.module.js')).href;
  const addonsBase = pathToFileURL(path.join(threeDir, 'examples/jsm')).href + '/';
  const hook = `
    export async function resolve(spec, ctx, next) {
      if (spec === 'three') return { url: ${JSON.stringify(mainUrl)}, shortCircuit: true };
      if (spec.startsWith('three/addons/')) return { url: ${JSON.stringify(addonsBase)} + spec.slice('three/addons/'.length), shortCircuit: true };
      return next(spec, ctx);
    }
  `;
  register('data:text/javascript,' + encodeURIComponent(hook));
}

globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };

const THREE = await import('three');
const C = await import(pathToFileURL(path.join(ROOT, 'src/config.js')).href);
const { Hand, handLook } = await import(pathToFileURL(path.join(ROOT, 'src/hand.js')).href);

const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const r6 = (v) => Math.round(v * 1e6) / 1e6 + 0;
const hex = (c) => '#' + Number(c).toString(16).padStart(6, '0');
const view = (v) => [-v.z, v.x, v.y]; // web camera space -> Unreal camera space (X ahead, Y right, Z up)
const swap = (v) => [v.x, v.z, v.y];  // web mesh frame -> Unreal mesh frame (X palm, Y fingers/arm, Z thumb)
const E = [['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]];

function srgbToLinearChannel(c) {
  const s = c / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}
function linearRgb(rgb) {
  return [
    r6(srgbToLinearChannel((rgb >> 16) & 255)),
    r6(srgbToLinearChannel((rgb >> 8) & 255)),
    r6(srgbToLinearChannel(rgb & 255)),
  ];
}
function lumLinear(rgb) {
  const [r, g, b] = linearRgb(rgb);
  return 0.3 * r + 0.59 * g + 0.11 * b;
}

function packMesh(geometry, poses = []) {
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
    triangles: index,
  };
}

function partPose(mesh, mirrored = false) {
  const loc = view(mesh.position).map((x) => r4(100 * x));
  const axes = Object.fromEntries(
    E.map(([k, e]) => [k, view(new THREE.Vector3(...e).applyQuaternion(mesh.quaternion)).map(r4)]),
  );
  const scale = swap(mesh.scale).map(r4);
  if (!mirrored) return { location: loc, axes, scale };
  // Mirror across camera Y = 0 (web x -> -x): flip X axis and negate X scale to keep a proper rotation (det = +1).
  const mLoc = [loc[0], r4(-loc[1]), loc[2]];
  const mAxes = {
    x: [r4(-axes.x[0]), axes.x[1], r4(-axes.x[2])],
    y: [axes.y[0], r4(-axes.y[1]), axes.y[2]],
    z: [axes.z[0], r4(-axes.z[1]), axes.z[2]],
  };
  const mScale = [r4(-scale[0]), scale[1], scale[2]];
  return { location: mLoc, axes: mAxes, scale: mScale };
}

function sidePose(side, mirrored = false) {
  return {
    hand: partPose(side.hand, mirrored),
    cuff: partPose(side.cuff, mirrored),
    arm: partPose(side.arm, mirrored),
  };
}

// Build a live Hand instance on a bare camera so we capture its exact geometries and pose outputs.
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera();
const live = new Hand(cam, scene);

// 1. Extra meshes (spread hand pose, bare arm, water drops, 5 ring meshes, 3 bracelets, 3 watches).
const handGeo = live.hand.geometry;
const handSpread = packMesh({
  attributes: {
    position: handGeo.morphAttributes.position[1],
    normal: handGeo.morphAttributes.normal[1],
    color: handGeo.attributes.color,
  },
  index: handGeo.index,
  clone() { return this; },
});
// #3233: the web shooter's pose (the hand's third morph target, POSES.web)
const handWeb = packMesh({
  attributes: {
    position: handGeo.morphAttributes.position[2],
    normal: handGeo.morphAttributes.normal[2],
    color: handGeo.attributes.color,
  },
  index: handGeo.index,
  clone() { return this; },
});
const bareArm = packMesh(live.armGeometries.bare);
const drops = packMesh(live.drops[0].geometry);

// Rings: build 5 canonical origin-centred ring tori (one per finger k = 0..4, matching src/hand.js ringGeometry radii),
// and compute the exact per-pose local transform (location, axes) directly from src/hand.js's built ring vertices!
const FINGERS = [
  { y: 0.029, z: 0.097, r: 0.0094, l: 0.074 },
  { y: 0.0095, z: 0.1, r: 0.0097, l: 0.082 },
  { y: -0.0095, z: 0.097, r: 0.0092, l: 0.076 },
  { y: -0.028, z: 0.089, r: 0.0082, l: 0.06 },
];
const PHALANX = [0.45, 0.31, 0.24];
const RING_POSES = {
  relaxed: { fingers: [0.22, 0.28, 0.16], spread: [-0.05, -0.01, 0.03, 0.07], thumb: { up: 0.62, in: 0.42, bend: [0.18, 0.15] } },
  grip: { fingers: [1.15, 1.45, 0.9], spread: [0, 0, 0, 0], thumb: { up: 0.28, in: 0.95, bend: [0.4, 0.55] } },
  spread: { fingers: [0.04, 0.05, 0.02], spread: [-0.17, -0.05, 0.07, 0.19], thumb: { up: 0.85, in: 0.12, bend: [0.02, 0.0] } },
};
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);

function ringFrameWeb(pose, k) {
  let start, q, len, r;
  if (k === 0) {
    const t = pose.thumb;
    const q0 = new THREE.Quaternion().setFromAxisAngle(X, -t.up).multiply(new THREE.Quaternion().setFromAxisAngle(Y, t.in));
    start = new THREE.Vector3(...C.HAND_SURFACE.thumbStart).add(Z.clone().applyQuaternion(q0).multiplyScalar(0.045 - 0.0125 * 0.35));
    q = q0.multiply(new THREE.Quaternion().setFromAxisAngle(Y, t.bend[0]));
    len = 0.034; r = 0.0108;
  } else {
    const f = FINGERS[k - 1];
    q = new THREE.Quaternion().setFromAxisAngle(X, pose.spread[k - 1]).multiply(new THREE.Quaternion().setFromAxisAngle(Y, pose.fingers[0]));
    start = new THREE.Vector3(0.002, f.y, f.z - 0.006);
    len = PHALANX[0] * f.l; r = f.r;
  }
  const at = start.add(Z.clone().applyQuaternion(q).multiplyScalar(len * 0.6));
  return { at, q, r };
}

function ringFrameToUnreal(at, q) {
  const s = C.HAND.size * 100;
  const loc = swap(at).map((x) => r4(x * s));
  // Web mesh frame -> Unreal mesh frame via swap(v) = [v.x, v.z, v.y]
  // Note swap reverses handedness (det = -1), so for a rigid frame transform inside mesh space:
  // mesh_ue = swap(q * p_web) = (X_m * px + Y_m * pz + Z_m * py) where:
  // X_m = swap(q * [1,0,0]), Y_m = swap(q * [0,0,1]), Z_m = swap(q * [0,1,0]) -> det = +1!
  const axes = Object.fromEntries(
    E.map(([k, e]) => [k, swap(new THREE.Vector3(...e).applyQuaternion(q)).map(r6)]),
  );
  return { location: loc, axes };
}

const ringMeshes = [];
for (let k = 0; k < 5; k++) {
  const r = k === 0 ? 0.0108 : FINGERS[k - 1].r;
  const g = new THREE.TorusGeometry(r - C.AVATAR_RING.sink, C.AVATAR_RING.tube, 4, 12);
  g.deleteAttribute('uv');
  ringMeshes.push(packMesh(g.toNonIndexed().scale(C.HAND.size, C.HAND.size, C.HAND.size)));
}

// Compute exact ring local transforms for canonical poses (relaxed, grip, spread) and verify against live Hand.applyRing!
const RING_POSE_CURLS = [0.0, 0.14, 0.15, 0.3, 0.45, 0.7, 0.75, 0.9, 1.0];
const ringTransforms = { byCurl: {}, spread: [] };
for (const curl of RING_POSE_CURLS) {
  const key = curl.toFixed(2);
  ringTransforms.byCurl[key] = [];
  for (let k = 0; k < 5; k++) {
    const a = ringFrameWeb(RING_POSES.relaxed, k);
    const b = ringFrameWeb(RING_POSES.grip, k);
    const at = a.at.clone().lerp(b.at, curl);
    const q = a.q.clone().slerp(b.q, curl);
    ringTransforms.byCurl[key].push(ringFrameToUnreal(at, q));
  }
}
for (let k = 0; k < 5; k++) {
  const sp = ringFrameWeb(RING_POSES.spread, k);
  ringTransforms.spread.push(ringFrameToUnreal(sp.at, sp.q));
}

// Extract exact bracelet and watch geometries directly from live Hand.applyWrist()!
function extractWristModel(kind, model) {
  const lk = C.decodeAvatarLook('012340100');
  lk.ring = 0;
  lk.bracelet = kind === 'bracelet' ? model + 3 : 0; // right hand
  lk.watch = kind === 'watch' ? model + 3 : 0;       // right hand
  handLook(lk);
  const parts = live.wrist.meshes.map((m, idx) => {
    // Identify material slot role: metal (ringMat), strap (index 0 of watch), dial, face
    const col = m.material.color.getHex();
    let role = 'metal';
    if (kind === 'watch' && idx === 0) role = `strap${model}`;
    else if (kind === 'watch' && idx === 2) role = col === C.AVATAR_WRIST.face ? 'face' : 'dial';
    return { role, mesh: packMesh(m.geometry) };
  });
  return parts;
}

const braceletMeshes = [1, 2, 3].map((m) => extractWristModel('bracelet', m));
const watchMeshes = [1, 2, 3].map((m) => extractWristModel('watch', m));
// Reset live hand to defaults before fixture capture
handLook({ skin: C.HAND.skin, top: C.HAND.sleeve, sleeves: 1, ring: 0, metal: 0, bracelet: 0, watch: 0 });

const meshesBundle = {
  formatVersion: 1,
  source: 'src/hand.js Hand (buildHand spread, sleeveGeometry bare, dropsGeometry, ringGeometry, wristParts)',
  handSpread,
  handWeb,
  bareArm,
  drops,
  rings: ringMeshes,
  bracelets: braceletMeshes,
  watches: watchMeshes,
};
const meshesText = JSON.stringify(meshesBundle);
const meshesSha256 = crypto.createHash('sha256').update(meshesText).digest('hex');

// 2. Constants & palettes in Unreal units.
const H = C.HAND;
const restWeb = new THREE.Vector3(...H.rest);
const lowWeb = restWeb.clone().add(new THREE.Vector3(0.05, -0.25, 0.12));
const shoulderWeb = new THREE.Vector3(...H.shoulder);
const baseSkinLum = lumLinear(H.skin);

// Cat hug grips in Unreal camera space (MIELE.held + MIELE.grips).
const catModelM = new THREE.Matrix4().compose(
  new THREE.Vector3(C.MIELE.held.x, C.MIELE.held.y, C.MIELE.held.z),
  new THREE.Quaternion().setFromEuler(new THREE.Euler(C.MIELE.held.tilt, 0, 0)),
  new THREE.Vector3(1, 1, 1),
);
const catRightWeb = new THREE.Vector3(...C.MIELE.grips[0]).applyMatrix4(catModelM);
const catLeftWeb = new THREE.Vector3(...C.MIELE.grips[1]).applyMatrix4(catModelM);
const catRightUe = view(catRightWeb).map((x) => r4(100 * x));
const catLeftUe = view(catLeftWeb).map((x) => r4(100 * x));
// #3348: Pingping's hug grips in Unreal camera space (PINGPING.held + PINGPING.grips, src/pingping.js hugGrips), the same way
const pingModelM = new THREE.Matrix4().compose(
  new THREE.Vector3(C.PINGPING.held.x, C.PINGPING.held.y, C.PINGPING.held.z),
  new THREE.Quaternion().setFromEuler(new THREE.Euler(C.PINGPING.held.tilt, 0, 0)),
  new THREE.Vector3(1, 1, 1),
);
const pingAt = (i) => view(new THREE.Vector3(...C.PINGPING.grips[i]).applyMatrix4(pingModelM)).map((x) => r4(100 * x));

const constants = {
  shoulder: view(shoulderWeb).map((x) => r4(100 * x)),
  rest: view(restWeb).map((x) => r4(100 * x)),
  low: view(lowWeb).map((x) => r4(100 * x)),
  reachCm: r4(H.reach * 100),
  reachTime: H.reachTime,
  size: H.size,
  cuffCm: r4(H.cuff * H.size * 100),
  armShorten: 0.012,
  armMinScale: 0.05,
  contacts: {
    grip: swap(new THREE.Vector3(0.03, 0.002, 0.07)).map((x) => r4(x * H.size * 100)),
    palm: swap(new THREE.Vector3(0.024, 0, 0.06)).map((x) => r4(x * H.size * 100)),
    reach: swap(new THREE.Vector3(0.01, 0, 0.06)).map((x) => r4(x * H.size * 100)),
  },
  curls: {
    relaxed: 0,
    palm: H.palmCurl,
    pet: H.petCurl,
    rub: 0.3,
    hug: H.hugCurl,
    box: H.boxCurl,
    bike: 1,
  },
  spreadThreshold: 0.35,
  bikeGrip: [r4(C.BICYCLE_GRIP.x * 100), r4(C.BICYCLE_GRIP.z * 100), r4(C.BICYCLE_GRIP.y * 100)],
  catHug: {
    rightAt: catRightUe,
    leftAt: catLeftUe,
    curl: H.hugCurl,
  },
  pingpingHug: { // #3348 (hand_motion.py: both arms round Pingping while he is held)
    rightAt: pingAt(0),
    leftAt: pingAt(1),
    curl: H.hugCurl,
  },
  catPet: {
    // src/cat.js line 1724: local (0.02 * rub, 0.42 - 0.07 * s, 0.07 - 0.17 * s) m; Unreal cat actor has +Y = web +z (forward), +X = web -x (right), +Z = web +y (up)
    rate: 2.6,
    sideAmpCm: 2.0,
    zBaseCm: 42.0,
    zStrokeCm: 7.0,
    yBaseCm: 7.0,
    yStrokeCm: 17.0,
    minPetT: 0.15,
    curl: H.petCurl,
  },
  rub: {
    ease: 0.3,
    reachCm: 46,
    aheadMinCm: 30,
    aboveMaxCm: -8,
    belowRatio: 0.42,
    sideRatio: 0.32,
    wobble: [[2.2, 15], [0.8, 11], [0.8, 7.5]], // web x (UE Y), web y (UE Z), web z (UE -X)
    rightOffset: [0, 2.5, 0],
    leftOffset: [0, -3.5, -1.2],
    curl: 0.3,
  },
  // #3233: hand.js suitArms (HAND.suit) in Unreal camera space. Left-hand points (swingLeftAt) are in the left arm's
  // mirrored frame, as on the web; wall* = pose(…, 'wall')'s fixed basis (palm X, thumb Z, fingers Y).
  suit: {
    webAt: view(new THREE.Vector3(...H.suit.webAt)).map((x) => r4(100 * x)),
    webHold: H.suit.webHold,
    webEase: H.suit.webEase,
    webKickCm: r4(100 * H.suit.webKick),
    swingAt: view(new THREE.Vector3(...H.suit.swingAt)).map((x) => r4(100 * x)),
    swingFollowCm: r4(100 * H.suit.swingFollow),
    swingLeftAt: view(new THREE.Vector3(...H.suit.swingLeftAt)).map((x) => r4(100 * x)),
    swingLeftFollowCm: r4(100 * H.suit.swingLeftFollow),
    swingLeftCurl: H.suit.swingLeftCurl,
    swingLeftSpread: H.suit.swingLeftSpread,
    climbAt: view(new THREE.Vector3(...H.suit.climbAt)).map((x) => r4(100 * x)),
    climbReachCm: r4(100 * H.suit.climbReach),
    climbStride: H.suit.climbStride,
    climbFade: H.suit.climbFade,
    climbPushCm: 5, // hold(): at.z + cAmp * 0.05 * max(0, cos)
    wallTilt: H.suit.wallTilt,
    wallX: [r6(Math.cos(H.suit.wallTilt)), 0, r6(-Math.sin(H.suit.wallTilt))],
    wallY: [r6(Math.sin(H.suit.wallTilt)), 0, r6(Math.cos(H.suit.wallTilt))],
    wallZ: [0, -1, 0],
    palmPitch: H.palmPitch,
    // *guess* (Unreal only): on a wall or a strand the web draws the arms over everything (depthTest off); Unreal draws
    // them scaled towards the eye by this much instead, the same picture in front of a façade closer than their reach
    near: 0.5,
    // the engine's near clip plane (BaseEngine.ini NearClipPlane): scaled by `near` too while the arms are, so the sleeves
    // the view cuts are cut where they were before (else the plane slices the raised arm's sleeve in view)
    nearClipCm: 10,
  },
  wet: {
    shade: 0.88,
    dryRough: 0.62,
    wetRough: 0.24,
    dropThreshold: 0.02,
    dropScaleMin: 0.4,
    dropScaleSpan: 0.6,
  },
};

const colours = {
  defaults: {
    skin: H.skin,
    skinHex: hex(H.skin),
    skinLinear: linearRgb(H.skin),
    skinGlow: H.skinGlow,
    skinGlowHex: hex(H.skinGlow),
    skinGlowLinear: linearRgb(H.skinGlow),
    skinLum: r6(baseSkinLum),
    glowCap: 1.4,
    sleeve: H.sleeve,
    sleeveHex: hex(H.sleeve),
    sleeveLinear: linearRgb(H.sleeve),
  },
  palettes: {
    skin: C.SKIN_TONES.map((t) => {
      const glowScale = r6(Math.min(1.4, lumLinear(t.c) / baseSkinLum));
      return { hex: hex(t.c), rgb: t.c, linear: linearRgb(t.c), glowScale };
    }),
    top: C.TOPS.map((c) => ({ hex: hex(c), rgb: c, linear: linearRgb(c) })),
    metal: C.AVATAR_RING.colours.map((c) => ({ hex: hex(c), rgb: c, linear: linearRgb(c) })),
    strap: C.AVATAR_WRIST.strap.map((c) => ({ hex: hex(c), rgb: c, linear: linearRgb(c) })),
    dial: { hex: hex(C.AVATAR_WRIST.dial), rgb: C.AVATAR_WRIST.dial, linear: linearRgb(C.AVATAR_WRIST.dial) },
    face: { hex: hex(C.AVATAR_WRIST.face), rgb: C.AVATAR_WRIST.face, linear: linearRgb(C.AVATAR_WRIST.face) },
    drop: { hex: hex(0xf2f8fc), rgb: 0xf2f8fc, linear: linearRgb(0xf2f8fc), opacity: 0.85 },
  },
  // #3233: spidersuit.js putOn -> suitHands(true, SPIDER.colors.red, SPIDER.colors.blue): uniform red gloves (no crease
  // shading, no glow), blue sleeves, no ring, bracelet or watch
  suit: {
    red: { hex: hex(C.SPIDER.colors.red), rgb: C.SPIDER.colors.red, linear: linearRgb(C.SPIDER.colors.red) },
    blue: { hex: hex(C.SPIDER.colors.blue), rgb: C.SPIDER.colors.blue, linear: linearRgb(C.SPIDER.colors.blue) },
  },
  roughness: {
    skin: 0.62,
    wetSkin: 0.24,
    sleeve: 0.85,
    metal: 0.4,
    metalness: 0.3,
    metalEmissive: 0.3,
    strap: 0.7,
    dial: 0.3,
    face: 0.5,
    faceEmissive: 0.25,
    drop: 0.03,
    dropMetalness: 0.1,
  },
};

// 3. Live Hand fixtures for verification (reach, pet, rub, hug, bike, looks).
function freshHand() {
  const c = new THREE.PerspectiveCamera();
  c.position.set(0, 0, 0);
  c.quaternion.identity();
  c.updateMatrixWorld(true);
  return { cam: c, hand: new Hand(c, new THREE.Scene()) };
}

// Reach fixtures (camera at origin facing -z / Unreal +X)
const reachFixtures = [];
for (const [name, ueLocal, t] of [
  ['door-ahead', [95, 10, -15], 0.2],
  ['switch-right', [65, 35, 12], 0.1],
  ['tap-low', [55, -8, -32], 0.3],
]) {
  const { cam: c, hand: h } = freshHand();
  // Inverse of view(v) = [-z, x, y] -> web = [ueY/100, ueZ/100, -ueX/100]
  const webTarget = new THREE.Vector3(ueLocal[1] / 100, ueLocal[2] / 100, -ueLocal[0] / 100);
  h.reach(webTarget);
  h.update(t, null, null, null);
  reachFixtures.push({
    name,
    targetCamCm: ueLocal,
    t,
    spread: r4(h.hand.morphTargetInfluences[1]),
    right: sidePose(h.right, false),
  });
}

// Pet fixtures
const petFixtures = [];
for (const [name, ueLocal] of [
  ['cat-floor', [62, 4, -36]],
  ['cat-sofa', [58, -10, -18]],
]) {
  const { hand: h } = freshHand();
  const webPt = new THREE.Vector3(ueLocal[1] / 100, ueLocal[2] / 100, -ueLocal[0] / 100);
  h.update(0.05, null, webPt, null);
  petFixtures.push({
    name,
    targetCamCm: ueLocal,
    curl: H.petCurl,
    right: sidePose(h.right, false),
  });
}

// Rub fixtures (wash & dry)
const rubFixtures = [];
for (const [name, ueLocal, dur, elapsed] of [
  ['wash-mid', [45, 0, -25], C.HANDWASH.wash, 1.0],
  ['wash-ease-in', [70, 15, -40], C.HANDWASH.wash, 0.15],
  ['dry-mid', [38, -12, -10], C.HANDWASH.dry, 0.8],
]) {
  const { hand: h } = freshHand();
  const webPt = new THREE.Vector3(ueLocal[1] / 100, ueLocal[2] / 100, -ueLocal[0] / 100);
  h.rub(webPt, dur, true);
  h.update(elapsed, null, null, null);
  rubFixtures.push({
    name,
    targetCamCm: ueLocal,
    duration: dur,
    elapsed,
    curl: 0.3,
    right: sidePose(h.right, false),
    left: sidePose(h.left, true),
  });
}

// Two-arm hug fixture (indoor cat)
const hugFixture = (() => {
  const { cam: c, hand: h } = freshHand();
  const model = new THREE.Group();
  model.position.set(C.MIELE.held.x, C.MIELE.held.y, C.MIELE.held.z);
  model.rotation.set(C.MIELE.held.tilt, 0, 0);
  c.add(model);
  h.update(0.1, { held: true, model, handPose: 'hug', hugGrips: C.MIELE.grips }, null, null);
  return {
    curl: H.hugCurl,
    rightAt: catRightUe,
    leftAt: catLeftUe,
    right: sidePose(h.right, false),
    left: sidePose(h.left, true),
  };
})();

// Bicycle handlebar grip fixtures (bike world pose -> camera space)
const bikeFixtures = [];
for (const [name, yawDeg, pitchDeg, camPitchDeg, eyeHeightCm] of [
  ['level-ride', 0, 0, -14.3, 165],
  ['uphill-turned', 35, 6, -10, 165],
]) {
  const { cam: c, hand: h } = freshHand();
  // Bike in web world: feet at origin, rotated by webYaw = -yawDeg, pitch around bike's local z (+z right -> pitch nose up = +pitchDeg around +z? Let's check!)
  // Wait: in Unreal, Rotator(Roll=0, Pitch=+p, Yaw=yaw): +X forward pitches UP toward +Z!
  // In web bike frame: +x forward, +y up, +z right -> pitching +x toward +y is rotation around -z (i.e. rotZ = +pitchRad)!
  const yawRad = (-yawDeg * Math.PI) / 180;
  const pitchRad = (pitchDeg * Math.PI) / 180;
  const camPitchRad = (camPitchDeg * Math.PI) / 180;
  const bike = new THREE.Object3D();
  // Web bike: +x is forward; yaw around +y rotates +x toward -z; pitch around +z rotates +x toward +y!
  bike.rotation.order = 'YXZ';
  bike.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), yawRad)
    .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), pitchRad));
  bike.position.set(0, 0, 0);
  bike.updateMatrix();

  // Camera in web world: positioned at (0, eyeHeight, 0), facing bike's forward (+x rotated by yawRad) with pitch camPitchRad.
  // A Three.js camera looks down -z; facing +x when yaw=0 means camY = yawRad - pi/2!
  c.position.set(0, eyeHeightCm / 100, 0);
  c.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), yawRad - Math.PI / 2)
    .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), camPitchRad));
  c.updateMatrixWorld(true);

  h.update(0.1, null, null, bike);
  bikeFixtures.push({
    name,
    bikeLocationCm: [0, 0, 0],
    bikeRotationDeg: { roll: 0, pitch: pitchDeg, yaw: yawDeg },
    camLocationCm: [0, 0, eyeHeightCm],
    camRotationDeg: { roll: 0, pitch: camPitchDeg, yaw: yawDeg },
    curl: 1,
    right: sidePose(h.right, false),
    left: sidePose(h.left, true),
  });
}

// Look fixtures: exact avatar codes -> resolved hand appearance
const lookCodes = [
  ['default-empty', ''],
  ['plain-look', '012340100'],
  ['dark-red-long-ring-watch', '410231100u10i9z16'], // skin 4, top 10 (red, via u), long sleeves, ring 9 (right ring finger), metal 0 (gold), watch 4 (right classic? let's compute via encode!)
];
const encodedLookSamples = [
  ['default-empty', ''],
  ['plain-look', '012340100'],
  ['dark-red-long-gold-right-ring-left-watch', C.encodeAvatarLook(Object.assign(C.decodeAvatarLook('012340100'), {
    skin: C.SKIN_TONES[9].c, top: C.TOPS[10], sleeves: 1, ring: 9, metal: 0, bracelet: 0, watch: 1,
  }))],
  ['light-short-silver-left-ring-right-bracelet-watch', C.encodeAvatarLook(Object.assign(C.decodeAvatarLook('012340100'), {
    skin: C.SKIN_TONES[0].c, top: C.TOPS[3], sleeves: 0, ring: 4, metal: 1, bracelet: 5, watch: 6,
  }))],
  ['olive-green-long-copper-right-ring-watch2', C.encodeAvatarLook(Object.assign(C.decodeAvatarLook('012340100'), {
    skin: C.SKIN_TONES[6].c, top: C.TOPS[4], sleeves: 1, ring: 7, metal: 2, bracelet: 2, watch: 5,
  }))],
  ['warm-black-short-titanium-thumb-ring', C.encodeAvatarLook(Object.assign(C.decodeAvatarLook('012340100'), {
    skin: C.SKIN_TONES[2].c, top: C.TOPS[8], sleeves: 0, ring: 6, metal: 3, bracelet: 6, watch: 3,
  }))],
];

const lookFixtures = encodedLookSamples.map(([name, code]) => {
  if (!code) {
    return {
      name,
      code,
      skinIndex: -1,
      topIndex: -1,
      skinHex: hex(H.skin),
      sleeveHex: hex(H.sleeve),
      glowScale: 1,
      sleeved: true,
      ring: 0,
      metal: 0,
      bracelet: 0,
      watch: 0,
    };
  }
  const lk = C.decodeAvatarLook(code, 'hand-contract');
  const skinIndex = C.skinToneIndex(lk);
  const topIndex = C.TOPS.indexOf(lk.top);
  const glowScale = r6(Math.min(1.4, lumLinear(lk.skin) / baseSkinLum));
  return {
    name,
    code,
    skinIndex,
    topIndex,
    skinHex: hex(lk.skin),
    sleeveHex: hex(lk.top),
    glowScale,
    sleeved: Number(lk.sleeves) > 0,
    ring: lk.ring,
    metal: lk.metal,
    bracelet: lk.bracelet,
    watch: lk.watch,
  };
});

// #3233: the suit's arms (hand.js suitArms) on a camera at the origin; `steps` = the update() dts, in order
const suitFixtures = [];
for (const [name, state, steps, shot] of [
  ['web-shot', {}, [0.2], true],
  ['web-kick', {}, [0.05], true],
  ['climb-still', { climb: true }, [0.3], false],
  ['climb-moving', { climb: true, up: 0.8, side: 0.3 }, Array(12).fill(0.05), false],
  ['climb-sideways-left', { climb: true, up: 0, side: -1.2 }, Array(7).fill(0.04), false],
  ['swing', { swingWeb: [2, 5, -6] }, [0.3], false],
]) {
  const { hand: h } = freshHand();
  h.suit.on = true;
  h.suit.climb = !!state.climb;
  h.suit.up = state.up ?? 0;
  h.suit.side = state.side ?? 0;
  h.suit.swing = state.swingWeb ? new THREE.Vector3(...state.swingWeb) : null;
  if (shot) h.webShot();
  let r = null;
  for (const dt of steps) { h.update(dt, null, null, null); r = h.suit; }
  const L = h.left.hand.visible;
  suitFixtures.push({
    name,
    steps,
    shot,
    climb: !!state.climb,
    upMs: state.up ?? 0,
    sideMs: state.side ?? 0,
    swingCm: state.swingWeb ? view(new THREE.Vector3(...state.swingWeb)).map((x) => r4(100 * x)) : null,
    webT: r4(h.webT),
    mix: r4(h.sMix),
    phase: r4(h.cPhase),
    amp: r4(h.cAmp),
    right: sidePose(h.right, false),
    left: L ? sidePose(h.left, true) : null,
    depth: h.hand.material.depthTest,
  });
  void r;
}

const contract = {
  formatVersion: 1,
  what: '#2823: first-person hand motions and avatar look contract for Unreal (hand_arm.py, build_hand.py, build_handwash.py, build_yard_bicycle.py). Generated by tools/unreal-engine/hand-contract.mjs.',
  source: 'src/hand.js, src/config.js (HAND, HAND_SURFACE, BICYCLE_GRIP, MIELE, PINGPING, HANDWASH, SKIN_TONES, TOPS, AVATAR_RING, AVATAR_WRIST), src/cat.js (petHand)',
  notPorted: {},
  meshesSha256,
  constants,
  colours,
  ringTransforms,
  fixtures: {
    reach: reachFixtures,
    pet: petFixtures,
    rub: rubFixtures,
    hug: hugFixture,
    bike: bikeFixtures,
    looks: lookFixtures,
    suit: suitFixtures,
  },
};

const text = JSON.stringify(contract, null, 1) + '\n';
const args = process.argv.slice(2);
const meshIdx = args.indexOf('--meshes');
if (meshIdx >= 0) {
  const dest = path.resolve(args[meshIdx + 1]);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, meshesText);
  console.log(`hand-contract: wrote meshes to ${dest} (${(meshesText.length / 1024).toFixed(1)} KB, sha256 ${meshesSha256.slice(0, 16)})`);
}
if (args.includes('--check')) {
  const old = fs.existsSync(OUT_JSON) ? fs.readFileSync(OUT_JSON, 'utf8') : '';
  if (old !== text) {
    console.error(`hand-contract: ${path.relative(ROOT, OUT_JSON)} is stale; run node tools/unreal-engine/hand-contract.mjs`);
    process.exit(1);
  }
  console.log(`hand-contract: ${path.relative(ROOT, OUT_JSON)} matches src/hand.js and src/config.js (meshes ${meshesSha256.slice(0, 16)})`);
} else if (meshIdx < 0 || args.includes('--write')) {
  fs.writeFileSync(OUT_JSON, text);
  console.log(`hand-contract: wrote ${path.relative(ROOT, OUT_JSON)} (${(text.length / 1024).toFixed(1)} KB, meshes sha256 ${meshesSha256.slice(0, 16)})`);
}
