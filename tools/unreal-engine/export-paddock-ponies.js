// The paddock's two ponies (#2658): the web's rigged pony with each pony's coat palette, and a sampled stretch of the
// real Paddock simulation (src/paddock.js) on the paddock's own waypoints, like the mallards (export-river-ducks.js).
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HOLD, PADDOCK, PLAYER } from '../../src/config.js';
import { Paddock } from '../../src/paddock.js';
import { centre } from '../../src/paddockgeo.js';
import { parkGround, treeFeet } from '../../src/surroundings.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';
import { wateringRandom } from './export-watering.js';

const PONY_RIG = new URL('../../models/pony-rigged.glb', import.meta.url);
export const PONY_ZONE_PREFIX = 'paddock-pony-';
// The clips the sampled states play (src/paddock.js write(): walk → walk, graze/feed → graze, else idle), and #2659's
// pet, which the visitor's pat plays. watch belongs to the visitor's curiosity and is not ported yet.
const CLIPS = ['idle', 'walk', 'graze', 'pet'];
const SAMPLE_HZ = 5;
const STEPS_PER_SAMPLE = 4; // 20 Hz simulation, the web's frame step capped at 0.1 s
const FORWARD_SECONDS = 300;
const TURN_SECONDS = 3;
const zoneOf = (name) => PONY_ZONE_PREFIX + name.toLowerCase();

/** The palette atlas `createPonyTexture` paints (five 0.2-wide UV regions: coat, mane/points, eyes/hooves, star,
 *  muzzle) multiplied into the GLB's vertex colours, so Unreal's vertex-colour master shows the same coat. */
function palette({ coat, accent, star }) {
  const muzzle = new THREE.Color(coat).lerp(new THREE.Color(0x292421), 0.65);
  return [coat, accent, 0x151413, star ? 0xf3eee5 : coat, muzzle].map((value) => new THREE.Color(value));
}

async function ponyModel(bytes, animal, formatVersion) {
  const gltf = await new GLTFLoader().parseAsync(bytes, '');
  const zone = zoneOf(animal.name);
  const rig = [];
  gltf.scene.traverse((mesh) => { if (mesh.isSkinnedMesh) rig.push(mesh); });
  if (rig.length !== 1) throw Error(`Expected one rigged pony mesh, found ${rig.length}`);
  const [mesh] = rig, geometry = mesh.geometry = mesh.geometry.clone();
  const uv = geometry.getAttribute('uv'), count = geometry.getAttribute('position').count;
  if (!uv) throw Error('The pony rig has no palette UVs');
  const old = geometry.getAttribute('color'), colours = palette(animal), rgb = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const c = colours[Math.min(4, Math.max(0, Math.floor(uv.getX(i) * 5)))];
    rgb[i * 3] = c.r * (old ? old.getX(i) : 1); rgb[i * 3 + 1] = c.g * (old ? old.getY(i) : 1); rgb[i * 3 + 2] = c.b * (old ? old.getZ(i) : 1);
  }
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3));
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0 });
  const animations = CLIPS.map((name) => {
    const clip = gltf.animations.find((item) => item.name === name);
    if (!clip?.tracks.length || clip.duration <= 0) throw Error(`The web pony rig lacks ${name}`);
    return clip;
  });
  const root = new THREE.Group();
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  root.add(...gltf.scene.children.slice());
  let nodes = 0;
  root.traverse((node) => {
    nodes++;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return {
    zone, name: animal.name, model, nodes, triangles: geometry.index.count / 3,
    clips: animations.map(({ name, duration }) => ({ name, seconds: duration })),
  };
}

const gaitOf = (state) => state === 'walk' ? 'walk' : state === 'graze' || state === 'feed' ? 'graze' : 'idle';

/** Step the web's own Paddock (its decisions, waypoints, grass mask, slow grazing steps and, #2659, the walks to the
 *  shelter's hay boxes and their portions, src/paddockfeed.js) on the drawn park ground, in summer daylight without
 *  rain, with nobody within its curiosity range. */
export function ponyPatrol() {
  {
    const camera = new THREE.PerspectiveCamera();
    camera.position.set(centre.x, parkGround(centre.x, centre.z) + 1.6, centre.z - 150); // seen from afar: no `curious` walks
    const paddock = new Paddock({ scene: new THREE.Scene(), camera, ground: parkGround, trees: treeFeet });
    const ponies = paddock.ponies.map((p) => ({ name: p.name, frames: [] }));
    const dt = 1 / (SAMPLE_HZ * STEPS_PER_SAMPLE);
    const states = new Map();
    for (let frame = 0; frame <= FORWARD_SECONDS * SAMPLE_HZ; frame++) {
      if (frame) for (let k = 0; k < STEPS_PER_SAMPLE; k++) {
        paddock.time += dt;
        paddock.shelterTick(dt, 0, true);
        paddock.growGrass(dt);
        paddock.feed.update(dt, true);
        paddock.ponies.forEach((p, i) => paddock.stepPony(p, i, dt));
      }
      paddock.ponies.forEach((p, i) => {
        if (Math.hypot(camera.position.x - p.x, camera.position.z - p.z) < PADDOCK.curious) throw Error('A sampled pony came within the curiosity range');
        states.set(p.state, (states.get(p.state) ?? 0) + 1);
        ponies[i].frames.push({
          cm: webToUnrealRounded([p.x, p.y, p.z]),
          yaw: roundCm(webRotationYToUnrealYaw(p.yaw)),
          gait: gaitOf(p.state),
          state: p.state,
          feed: p.state === 'feed' ? p.feedGoal : -1,
        });
      });
    }
    return {
      sampleHz: SAMPLE_HZ, turnFrames: TURN_SECONDS * SAMPLE_HZ, forwardSeconds: FORWARD_SECONDS,
      drawDistanceCm: PADDOCK.viewDist * 100, waypoints: paddock.waypoints.length,
      states: Object.fromEntries([...states].sort()), ponies,
      feed: feedRows(paddock),
      pet: petRows(),
      source: 'src/paddock.js Paddock.stepPony (decide, hop, driftPony, PaddockFeed) on parkGround/treeFeet; models/pony-rigged.glb',
    };
  }
}

/** #2659: the hay boxes the sample's ponies eat from (src/paddockfeed.js: `slots` in the shelter's frame), and the
 *  rules the Unreal hay follows while a pony stands at it in its `feed` state: `rate` of a portion per second while it
 *  eats, empty at `empty`, refilled to 1 `refillSeconds` after it ran empty. */
function feedRows(paddock) {
  const F = PADDOCK.feed;
  if (paddock.feed.slots.length !== 2) throw Error(`Expected the web's two hay boxes, got ${paddock.feed.slots.length}`);
  return {
    slots: paddock.feed.slots.map(({ x, y, z, yaw }, i) => ({ id: `paddock-hay-${i}`, cm: webToUnrealRounded([x, y + F.base, z]),
      yaw: roundCm(webRotationYToUnrealYaw(yaw)) })),
    rate: F.rate, empty: F.empty, refillSeconds: F.refillSeconds, seconds: F.seconds, interval: F.interval,
    source: 'src/paddockfeed.js PaddockFeed (#1396)',
  };
}

/** #2659: a pat (src/paddock.js pet / petShow, PADDOCK.pony): the pony stops for `seconds`, turns its body to the
 *  visitor at `turnDegrees` a second and plays the pet clip; a fresh pat (not while it is already petted) whinnies
 *  (src/audio.js sfx.whinny at the pony's `pitch`) and sends `hearts` hearts (src/pingping.js Hearts at `heartScale`:
 *  `lifeSeconds`, one after another `staggerSeconds` apart) up from above its head. The web's pick box: `pickCm` (width,
 *  height, length) centred `pickLiftCm` up and `pickAheadCm` forward. The hearts are three.js points of `size` × scale
 *  with size attenuation: at a pixel ratio of 1 that is size × tan(fov / 2) m high in the world (`heartCm`). */
function petRows() {
  const P = PADDOCK.pony, n = P.neck, size = 0.045 * P.heartScale;
  return {
    seconds: P.pet, turnDegrees: roundCm(P.turn * 180 / Math.PI), hearts: P.hearts, heartScale: P.heartScale,
    lifeSeconds: 1.6, staggerSeconds: 0.03, heartCm: roundCm(size * Math.tan(PLAYER.fov * Math.PI / 360) * 100),
    pitch: PADDOCK.pony.animals.map((_, i) => (i ? 0.92 : 1.08)),
    headCm: { up: roundCm((n[1] + 0.25) * 100), ahead: roundCm(n[2] * 100) },
    pickCm: [75, 150, 210], pickLiftCm: 80, pickAheadCm: 15, reachCm: roundCm(HOLD.reach * 100),
    discovery: PADDOCK.pony.animals.map(({ name }) => `pony:${name}`),
    source: 'src/paddock.js pet/petShow/headPos; src/pingping.js Hearts; src/audio.js sfx.whinny; PADDOCK.pony',
  };
}

/** Built on its own seeded random (the grass mask's patches, three.js UUIDs), so the scene's sequence after the
 *  paddock stays as it was. */
export async function paddockPonyExport(formatVersion) {
  const response = await fetch(PONY_RIG);
  if (!response.ok) throw Error(`The source pony rig could not be loaded (HTTP ${response.status})`);
  const bytes = await response.arrayBuffer();
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2658);
  try {
    const models = [];
    for (const animal of PADDOCK.pony.animals) models.push(await ponyModel(bytes, animal, formatVersion));
    const patrol = ponyPatrol();
    return { models, rows: { ...patrol, models: models.map(({ zone, name, clips }) => ({ zone, name, clips })) } };
  } finally {
    Math.random = sceneRandom;
  }
}
