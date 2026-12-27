// #2710: Christmas Eve's guest and his gifts (src/santa.js, src/santagifts.js, src/santaconfig.js, #1409/#1410/#1923/#2171)
// for the Unreal port. The web's own Santa is built on the real sofa (the furniture target `soffan`, its rest spot
// SANTA.seatIndex) and posed by its own update at a sitting and at a sleeping hour (the pick box and head of each pose).
// #3239: his parts are written in their own frames, as the web moves them every frame: the body (the torso's frame; the
// head and belly regions bend in the game's material, as livingBodyMaterial does), the legs (the figure's frame), each arm
// (its shoulder pivot's frame) and the glass (its own frame), as nodes `santa-part-<part>-<n>` in the zone `santa`, with
// the figure's place on the sofa for each pose, the pivots and the TV point he looks at. The gift is
// the web's own ChristmasGift: the wrapped parcel and each opened toy of SANTA_GIFTS.pool (TRINKETS), at the origin with
// its foot at y 0. The rows give the schedule, the pick box and head of each pose, the words, the gift's held pose and the
// living-room TV the programme takes over.
import * as THREE from 'three';
import { SANTA, santaState } from '../../src/santaconfig.js';
import { SANTA_GIFTS } from '../../src/santagiftconfig.js';
import { SANTA_TV } from '../../src/santatvconfig.js';
import { HOLD } from '../../src/config.js';
import { roundCm, webToUnrealRounded, webYawToUnrealYaw } from './coordinates.mjs';

export const SANTA_ZONE = 'santa';
const KEEP = ['position', 'normal', 'color', 'uv'];
const unreal = (v) => webToUnrealRounded([v.x, v.y, v.z]);
const deg = (r) => Math.round(r * 180 / Math.PI * 1e6) / 1e6;

function boxOf(object) {
  object.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(object);
  return { x0: b.min.x, y0: b.min.y, z0: b.min.z, x1: b.max.x, y1: b.max.y, z1: b.max.z };
}

/** The visible meshes under `object`, baked into the world frame, as nodes `<prefix>-<n>` of `root`. */
function bake(root, object, prefix, nameMaterial, named, ids) {
  object.updateWorldMatrix(true, true);
  let triangles = 0, n = 0;
  object.traverseVisible((mesh) => {
    if (!mesh.isMesh || mesh.isSprite) return;
    const source = mesh.geometry, geometry = new THREE.BufferGeometry();
    for (const key of KEEP) if (source.attributes[key]) geometry.setAttribute(key, source.attributes[key].clone());
    if (source.index) geometry.setIndex(source.index.clone());
    geometry.applyMatrix4(mesh.matrixWorld);
    if (!geometry.attributes.normal) geometry.computeVertexNormals();
    const id = `${prefix}-${n++}`;
    const materials = (Array.isArray(mesh.material) ? mesh.material : [mesh.material]).map((m) => {
      if (!named.has(m)) {
        const copy = new THREE.MeshStandardMaterial({ color: m.color?.clone() ?? new THREE.Color(1, 1, 1), vertexColors: !!m.vertexColors,
          roughness: m.roughness ?? 0.8, metalness: m.metalness ?? 0, transparent: !!m.transparent, opacity: m.opacity ?? 1,
          emissive: m.emissive?.clone() ?? new THREE.Color(0, 0, 0), emissiveIntensity: m.emissiveIntensity ?? 1, side: m.side });
        named.set(m, nameMaterial(copy, `${prefix}-m${named.size}${m.vertexColors ? '_vc' : ''}`));
      }
      return named.get(m);
    });
    const baked = new THREE.Mesh(geometry, Array.isArray(mesh.material) ? materials : materials[0]);
    if (Array.isArray(mesh.material)) for (const g of source.groups) geometry.addGroup(g.start, g.count, g.materialIndex);
    baked.name = id;
    baked.userData = { id, zone: SANTA_ZONE, kind: 'interactive', name: id, noCollision: true, materialKeys: materials.map((m) => m.name),
      source: 'src/santa.js#Santa', box: boxOf(baked) };
    root.add(baked);
    ids.push(id);
    triangles += (geometry.index ? geometry.index.count : geometry.attributes.position.count) / 3;
  });
  return triangles;
}

/** #3239: the visible meshes under `part`, in the frame of `frame` (its position and turn, without scale), as nodes. */
function bakeLocal(root, part, frame, prefix, nameMaterial, named, ids) {
  frame.updateWorldMatrix(true, true);
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  frame.matrixWorld.decompose(p, q, s);
  const inverse = new THREE.Matrix4().compose(p, q, new THREE.Vector3(1, 1, 1)).invert();
  const holder = new THREE.Group();
  part.traverseVisible((mesh) => {
    if (!mesh.isMesh || mesh.isSprite) return;
    const copy = new THREE.Mesh(mesh.geometry, mesh.material); // (bake() reads matrixWorld: the mesh relative to the frame)
    copy.matrixAutoUpdate = false;
    copy.matrix.multiplyMatrices(inverse, mesh.matrixWorld);
    holder.add(copy);
  });
  holder.updateMatrixWorld(true);
  return bake(root, holder, prefix, nameMaterial, named, ids);
}

/** #3239: Unreal yaw (degrees) of an object whose world turn is about the web's +y only (the sofa stands level). */
function unrealYawOf(object) {
  object.updateWorldMatrix(true, false);
  const q = new THREE.Quaternion();
  object.matrixWorld.decompose(new THREE.Vector3(), q, new THREE.Vector3());
  if (Math.abs(q.x) > 1e-6 || Math.abs(q.z) > 1e-6) throw new Error('export-santa: the sofa is not level; the figure needs more than a yaw');
  return roundCm(-deg(2 * Math.atan2(q.y, q.w))); // (a turn by a about the web's +y is a Unreal yaw of -a: the axis swap)
}

/** A pose of the web's Santa on the sofa at `hour` on Christmas Eve: its pick box, head and the figure's place. */
function pose(santa, day, hour) {
  day.hour = hour;
  santa.update(0);
  santa.update(1e-3); // (the first frame of a state places the figure; the second settles the head and arms)
  const object = santa.object;
  object.updateWorldMatrix(true, false);
  const place = { at: unreal(new THREE.Vector3().setFromMatrixPosition(object.matrixWorld)), yaw: unrealYawOf(object) };
  const pick = santa.pickable;
  pick.updateWorldMatrix(true, false);
  const centre = new THREE.Vector3().setFromMatrixPosition(pick.matrixWorld);
  const size = new THREE.Vector3(0.85, 1.5, 0.9);
  const forward = new THREE.Vector3(0, 0, 1).transformDirection(santa.object.matrixWorld);
  return { place, state: santaState(day), pick: { centre: unreal(centre), sizeCm: [roundCm(size.x * 100), roundCm(size.z * 100), roundCm(size.y * 100)],
    yaw: roundCm(webYawToUnrealYaw(deg(Math.atan2(forward.x, forward.z)))) }, head: unreal(santa.head) };
}

export async function exportSanta(formatVersion, nameMaterial, world, camera) {
  const { Santa, loadSantaModel } = await import('../../src/santa.js');
  const { ChristmasGifts } = await import('../../src/santagifts.js');
  const { TRINKETS } = await import('../../src/furniture.js');
  await loadSantaModel();
  const sofa = world.furnitureTargets.find((t) => t.kind === 'rest' && t.name === 'soffan');
  if (!sofa) throw new Error('export-santa: no sofa (soffan) among the furniture targets');
  const day = { year: 2026, month: SANTA.month, date: SANTA.date, hour: 12 };
  const scene = new THREE.Scene();
  const santa = new Santa({ scene, day, sofa });
  const root = new THREE.Group();
  root.name = SANTA_ZONE;
  root.userData = { id: SANTA_ZONE, zone: SANTA_ZONE, kind: 'zone', formatVersion };
  const named = new Map();
  const tvTarget = world.furnitureTargets.find((t) => t.mediaId === 'lounge');
  if (!tvTarget?.mesh) throw new Error('export-santa: no living-room TV (mediaId lounge)');
  const sitting = pose(santa, day, (SANTA.arrives + SANTA.sleeps) / 2);
  const sleeping = pose(santa, day, (SANTA.sleeps + SANTA.leaves) / 2);
  // #3239: the parts in their own frames, from the figure at rest (sitting, the arms down, the glass in the lap)
  day.hour = (SANTA.arrives + SANTA.sleeps) / 2; santa.update(0);
  const f = santa.fig, parts = {};
  let triangles = 0;
  for (const [name, part, frame] of [['body', f.body, f.torso], ['legs', f.legs, santa.object], ['left', f.left, f.left], ['right', f.right, f.right], ['glass', f.glass, f.glass]]) {
    const ids = [];
    triangles += bakeLocal(root, part, frame, `santa-part-${name}`, nameMaterial, named, ids);
    parts[name] = ids;
  }
  const v3 = (v) => [v.x, v.y, v.z].map((n) => Math.round(n * 1e6) / 1e6);
  const frames = { left: v3(f.left.position), right: v3(f.right.position), torso: v3(f.torso.position), glass: SANTA.sip.glassRest.slice() };
  const gaze = unreal(tvTarget.mesh.getWorldPosition(new THREE.Vector3())); // main.js santa.tv: the TV mesh's world position
  day.hour = 12; santa.update(0);
  sofa.pickable.remove(santa.object); // (the export's furniture stays as it was)
  // the gift: the web's own ChristmasGift, wrapped and opened as each toy of the pool
  const gifts = new ChristmasGifts(scene, camera ?? new THREE.PerspectiveCamera());
  const giftNodes = {};
  for (const [i, kind] of [null, ...SANTA_GIFTS.pool].entries()) {
    const item = gifts.create(i + 1, kind ?? SANTA_GIFTS.pool[0], !!kind, [0, 0, 0]);
    item.model.position.set(0, 0, 0); item.model.rotation.set(0, 0, 0);
    const ids = [];
    triangles += bake(root, item.model, `santa-gift-${kind ?? 'wrapped'}`, nameMaterial, named, ids);
    giftNodes[kind ?? 'wrapped'] = ids;
    scene.remove(item.holder);
  }
  const rows = {
    zone: SANTA_ZONE, source: 'src/santa.js, src/santaconfig.js, src/santagifts.js, src/santagiftconfig.js, src/santatv.js, src/santatvconfig.js',
    schedule: { month: SANTA.month, date: SANTA.date, arrives: SANTA.arrives, sleeps: SANTA.sleeps, leaves: SANTA.leaves },
    sitting: { place: sitting.place, pick: sitting.pick, head: sitting.head },
    sleeping: { place: sleeping.place, pick: sleeping.pick, head: sleeping.head },
    // #3239: web metres in each parent's frame (y up, z his front): the figure → torso → arm pivots and glass
    parts: { nodes: parts, frames, tvGaze: gaze, note: 'body in the torso frame, legs in the figure frame, arms in their pivot frames, glass in its own frame' },
    greeting: { seconds: SANTA.greetingSeconds, words: ['HO HO HO', 'God jul'], verb: 'hälsa på', name: 'tomten' },
    laugh: { ...SANTA.laugh },
    sleepText: { text: 'Zzzzz', sizeCm: SANTA.sleep.text.map((v) => roundCm(v * 100)), seconds: SANTA.sleep.textSeconds, riseCm: roundCm(SANTA.sleep.textRise * 100), overHeadCm: 25 },
    gift: { nodes: giftNodes, pool: SANTA_GIFTS.pool, names: Object.fromEntries(SANTA_GIFTS.pool.map((k) => [k, TRINKETS[k].name])),
      sizeCm: SANTA_GIFTS.size.map((v) => roundCm(v * 100)), handReachCm: roundCm(SANTA_GIFTS.handReach * 100), reachCm: roundCm(HOLD.reach * 100),
      held: { forwardCm: roundCm(-SANTA_GIFTS.held[2] * 100), rightCm: roundCm(SANTA_GIFTS.held[0] * 100), upCm: roundCm(SANTA_GIFTS.held[1] * 100) }, // (camera frame: three's -z ahead, x right, y up)
      heldRotationDeg: SANTA_GIFTS.heldRotation.map(deg),
      words: { wrapped: 'julklappen', open: 'Öppna julklappen', got: 'Du fick {name}!', busy: 'Lägg ifrån dig det du håller först', place: 'julklappens plats' } },
    tv: { mediaId: 'lounge', video: SANTA_TV.video, title: 'Kalle Anka – Toy Tinkers' },
  };
  return { root, triangles, rows };
}
