import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Group, MeshStandardMaterial } from 'three';
import { DuckFlock, DUCKS } from '../../src/duckbrain.js';
import { duckHabitat } from '../../src/duckhabitat.js';
import { duckRigGeometry } from '../../src/duckmodel.js';
import { waterYAt } from '../../src/riverbridge.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

export const DUCK_ZONES = ['river-duck-female', 'river-duck-male'];
const DUCK_RIG = new URL('../../models/duck-rigged.glb', import.meta.url);
const CLIPS = ['idle', 'swim', 'waddle'];
const SAMPLE_HZ = 5;
const FORWARD_SECONDS = 120;
const TURN_SECONDS = 2;
const SIM_STEPS_PER_SAMPLE = 4;

/** Rebind the actual rig and clips exactly as Ducks.setupRigged does for each sex. */
export async function exportDuckModel(bytes, female, formatVersion) {
  const gltf = await new GLTFLoader().parseAsync(bytes, '');
  const zone = DUCK_ZONES[female ? 0 : 1];
  const rig = [];
  gltf.scene.traverse(mesh => { if (mesh.isSkinnedMesh) rig.push(mesh); });
  if (rig.length !== 1) throw Error(`Expected one ${zone} rigged mesh`);
  const [mesh] = rig;
  mesh.geometry = duckRigGeometry(female);
  mesh.material = new MeshStandardMaterial({ vertexColors: true, roughness: 1 });
  if (!mesh.geometry.index || mesh.geometry.attributes.skinIndex.count !== mesh.geometry.attributes.position.count ||
      mesh.geometry.attributes.skinWeight.count !== mesh.geometry.attributes.position.count) throw Error(`Incomplete skin for ${zone}`);
  const animations = CLIPS.map(name => {
    const clip = gltf.animations.find(item => item.name === name);
    if (!clip?.tracks.length || clip.duration <= 0) throw Error(`Web duck rig lacks ${name}`);
    return clip;
  });
  const root = new Group();
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  root.add(...gltf.scene.children.slice());
  let nodes = 0;
  root.traverse(node => {
    nodes++;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return {
    zone, model, nodes, triangles: mesh.geometry.index.count / 3,
    clips: animations.map(({ name, duration }) => ({ name, seconds: duration })),
  };
}

export async function riverDuckExport(ground, formatVersion) {
  const response = await fetch(DUCK_RIG);
  if (!response.ok) throw Error(`The source duck rig could not be loaded (HTTP ${response.status})`);
  const bytes = await response.arrayBuffer();
  const models = await Promise.all([true, false].map(female => exportDuckModel(bytes, female, formatVersion)));
  const patrol = duckPatrol(ground);
  return { models, rows: { ...patrol, models: models.map(({ zone, clips }) => ({ zone, clips })) } };
}

/** Sample the real local, unbaited daytime flock on the terrain already drawn by the web exporter. */
export function duckPatrol(ground) {
  const habitat = duckHabitat(ground);
  const flock = new DuckFlock(habitat);
  const birds = flock.brains.map(({ id, female, pair, mate }) => ({ id, female, pair, mate, frames: [] }));
  for (let i = 0; i <= FORWARD_SECONDS * SAMPLE_HZ; i++) {
    if (i) for (let tick = 0; tick < SIM_STEPS_PER_SAMPLE; tick++) flock.update(1 / (SAMPLE_HZ * SIM_STEPS_PER_SAMPLE));
    for (const [j, b] of flock.brains.entries()) {
      if (!habitat.contains(b.x, b.z)) throw Error(`Duck ${b.id} left its river habitat at frame ${i}`);
      const { water } = habitat.surface(b.x, b.z), level = waterYAt(b.x, b.z);
      const lift = water ? DUCKS.bob * Math.sin(b.phase) : 0;
      birds[j].frames.push({
        cm: webToUnrealRounded([b.x, b.y + lift, b.z]),
        yaw: roundCm(webRotationYToUnrealYaw(b.yaw)),
        waterCm: roundCm(100 * level),
        gait: !b.moving ? 'idle' : water ? 'swim' : 'waddle',
      });
    }
  }
  return { sampleHz: SAMPLE_HZ, turnFrames: TURN_SECONDS * SAMPLE_HZ, drawDistanceCm: DUCKS.draw * 100, birds };
}
