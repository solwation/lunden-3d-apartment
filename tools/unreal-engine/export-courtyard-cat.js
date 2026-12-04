// Kanel's original courtyard model and motion, sampled from the production web puppet (#2344).
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { BREEDS, createCatPuppet } from '../../src/cat.js';
import { bendPoint, furState } from '../../src/catfur.js';
import { seedOf } from '../../src/catlife.js';
import { CAT_WALK, OUTDOOR_CATS } from '../../src/config.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { groundY, renderedTerrainY } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';

export const COURTYARD_CAT_ZONE = 'gard-kanel';
const RATE = 30;
const KEYS = [['position', THREE.VectorKeyframeTrack], ['quaternion', THREE.QuaternionKeyframeTrack], ['scale', THREE.VectorKeyframeTrack]];

function tag(object, id, kind) {
  object.name = id;
  object.userData = { id, kind, zone: COURTYARD_CAT_ZONE };
  return object;
}

function tailShape(mesh) {
  const { tubularSegments, radialSegments } = mesh.geometry.parameters;
  const stride = radialSegments + 1;
  const position = mesh.geometry.getAttribute('position');
  const bend = furState(mesh.material).uCatTail.value;
  const point = (ring, slot) => bendPoint(new THREE.Vector3().fromBufferAttribute(position, ring * stride + slot),
    bend.x, bend.y, ring / tubularSegments);
  return { stride, tubularSegments, bend, point };
}

// The web regenerates the tube and bends each ring in its shader. One rigid bone per
// ring transfers those same poses and deforms both the centreline and the cross-section.
function tailPoses(mesh) {
  const { tubularSegments, stride, point } = tailShape(mesh);
  const poses = [];
  for (let ring = 0; ring <= tubularSegments; ring++) {
    const centre = point(ring, 0).add(point(ring, (stride - 1) / 2)).multiplyScalar(0.5);
    const x = point(ring, 0).sub(centre).normalize();
    const y = point(ring, (stride - 1) / 4).sub(centre).normalize();
    const z = x.clone().cross(y).normalize();
    const local = new THREE.Matrix4().makeBasis(x, y, z).setPosition(centre);
    poses.push(mesh.matrixWorld.clone().multiply(local));
  }
  return poses;
}

function bindGeometry(mesh, firstBone, tail) {
  const shape = tail ? tailShape(mesh) : null;
  const geometry = mesh.geometry.clone();
  const position = geometry.getAttribute('position'), count = position.count;
  const normal = geometry.getAttribute('normal');
  const bones = new Uint16Array(count * 4), weights = new Float32Array(count * 4);
  if (!geometry.hasAttribute('color')) {
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(count * 3).fill(1), 3));
  }
  for (let i = 0; i < count; i++) {
    const ring = shape ? Math.floor(i / shape.stride) : 0;
    if (shape) {
      const p = shape.point(ring, i % shape.stride);
      const n = bendPoint(new THREE.Vector3().fromBufferAttribute(normal, i), shape.bend.x, shape.bend.y, ring / shape.tubularSegments);
      position.setXYZ(i, p.x, p.y, p.z);
      normal.setXYZ(i, n.x, n.y, n.z);
    }
    bones[i * 4] = firstBone + ring;
    weights[i * 4] = 1;
  }
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(bones, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weights, 4));
  return geometry.applyMatrix4(mesh.matrixWorld);
}

function preview(puppet, walk) {
  // Sample the live outdoor renderer looking about at an ordinary stop, or in a steady walk.
  const scene = { now: () => OUTDOOR_CATS.epoch, camera: { position: new THREE.Vector3() }, still: 1 };
  const cat = { puppet, t: 0, st: walk ? 'route' : 'look', h: 0, restLeft: 70, restDone: 0 };
  puppet.initLife(seedOf('Kanel'));
  puppet.stand = puppet.wantStand = Number(walk);
  puppet.gaitAmp = Number(walk);
  puppet.gaitPhase = 0;
  return dt => {
    OutdoorCats.prototype.animate.call(scene, cat, dt, walk, dt * OUTDOOR_CATS.speed, walk ? 'walk' : 'look');
    puppet.object.updateMatrixWorld(true);
  };
}

function clip(puppet, bones, matrices, walk) {
  const duration = walk ? 3 * CAT_WALK.stride * puppet.shape.size / OUTDOOR_CATS.speed : 2 * Math.PI / 2.3;
  const steps = Math.ceil(duration * RATE);
  const times = Array.from({ length: steps + 1 }, (_, frame) => duration * frame / steps);
  const data = bones.map(() => [[], [], []]);
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  const previous = bones.map(() => new THREE.Quaternion());
  const animate = preview(puppet, walk);
  for (let frame = 0; frame < steps; frame++) {
    animate(frame ? duration / steps : 0);
    matrices().forEach((value, i) => {
      value.decompose(p, q, s);
      if (frame && q.dot(previous[i]) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      previous[i].copy(q);
      data[i][0].push(...p.toArray()); data[i][1].push(...q.toArray()); data[i][2].push(...s.toArray());
    });
  }
  const tracks = bones.flatMap((bone, i) => KEYS.map(([name, Track], k) => {
    const dataSize = k === 1 ? 4 : 3;
    const values = data[i][k];
    values.push(...values.slice(0, dataSize));
    return new Track(`${bone.name}.${name}`, times, values);
  }));
  return new THREE.AnimationClip(walk ? 'Kanel_Walk' : 'Kanel_Rest', duration, tracks);
}

export function exportCourtyardCat(formatVersion, nameMaterial) {
  const catalogue = OUTDOOR_CATS.cats.find(cat => cat.name === 'Kanel');
  const breed = BREEDS.find(item => item.name === catalogue.breed);
  const coat = breed.coats.find(item => item.name === catalogue.coat);
  // The installed neutral GLB and this stock production fallback share the same validated primitive buffers.
  const puppet = createCatPuppet(breed, coat, false, { loadModel: false });
  puppet.parts.hand.removeFromParent();
  preview(puppet, false)(0);
  const parts = [];
  puppet.object.traverseVisible(mesh => { if (mesh.isMesh) parts.push(mesh); });
  const tail = puppet.parts.tail;
  const matrices = () => parts.flatMap(part => part === tail ? tailPoses(part) : [part.matrixWorld]);
  const root = tag(new THREE.Group(), COURTYARD_CAT_ZONE, 'zone');
  root.userData.formatVersion = formatVersion;
  const baseBone = tag(new THREE.Bone(), 'kanel-root', 'part');
  const references = matrices();
  const boneNames = parts.flatMap(part => part === tail
    ? Array(tailShape(part).tubularSegments + 1).fill(null)
    : [part.name === 'cat-nose' ? 'kanel-nose' : part === puppet.parts.body ? 'kanel-body' : null]);
  const bones = references.map((matrix, index) => {
    const bone = tag(new THREE.Bone(), boneNames[index] ?? `kanel-bone-${index + 1}`, 'part');
    matrix.decompose(bone.position, bone.quaternion, bone.scale);
    baseBone.add(bone);
    return bone;
  });
  const materials = [], materialSlots = new Map(), groups = [];
  let firstBone = 1; // the skeleton's common root is index zero
  const meshes = parts.map(part => {
    if (!materialSlots.has(part.material)) {
      const material = part.material.clone();
      material.transparent = false; material.opacity = 1; material.depthWrite = true;
      // Coat markings are the actual vertex colours on the body and head.
      material.vertexColors = true;
      const index = materials.length;
      materials.push(nameMaterial(material, `kanel-material-${index + 1}`));
      materialSlots.set(part.material, index);
    }
    groups.push(materialSlots.get(part.material));
    const geometry = bindGeometry(part, firstBone, part === tail);
    firstBone += part === tail ? tailShape(part).tubularSegments + 1 : 1;
    return geometry;
  });
  const geometry = mergeGeometries(meshes, true);
  if (!geometry) throw Error('Could not combine the production Kanel geometry for skinning');
  geometry.groups.forEach((group, i) => { group.materialIndex = groups[i]; });
  const mesh = tag(new THREE.SkinnedMesh(geometry, materials), 'kanel-skinned', 'interactive');
  mesh.userData.source = 'src/config.js OUTDOOR_CATS.cats (Kanel); src/cat.js createCatPuppet';
  mesh.userData.name = catalogue.name;
  mesh.add(baseBone);
  root.add(mesh);
  root.updateMatrixWorld(true);
  mesh.bind(new THREE.Skeleton([baseBone, ...bones]));
  const animations = [clip(puppet, bones, matrices, true), clip(puppet, bones, matrices, false)];
  const route = catalogue.route.map(([x, z], i) => {
    const world = [x, Math.max(groundY(x, z), renderedTerrainY(x, z)), z];
    return { world, unreal: webToUnrealRounded(world), restSeconds: catalogue.rest[i] };
  });
  return { root, animations, triangles: geometry.index.count / 3, rows: {
    version: 1, model: COURTYARD_CAT_ZONE, name: catalogue.name, breed: catalogue.breed, coat: catalogue.coat,
    area: catalogue.zone, speedCm: OUTDOOR_CATS.speed * 100, dryWeatherMax: OUTDOOR_CATS.rain, route,
    clips: animations.map(animation => ({ name: animation.name, seconds: animation.duration })), source: mesh.userData.source,
  } };
}
