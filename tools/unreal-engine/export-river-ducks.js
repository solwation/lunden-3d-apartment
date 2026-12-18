// The Höje å mallards for Unreal (#2345, #2662): the web's rigged models with their gait clips plus the body language of
// src/duckmotion.js and src/ducklife.js baked into clips, and a whole day of the web's local flock (DuckFlock with the
// seeded DuckActivity per bird and duckNight's dusk-to-dawn rest) baked from the drawn terrain. The game plays the day by
// the shared sky hour; the take-off from a rushing player runs live in river_ducks.py.
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { AnimationClip, Euler, Group, MeshStandardMaterial, Quaternion, QuaternionKeyframeTrack, Vector3, VectorKeyframeTrack } from 'three';
import { duckRigGeometry } from '../../src/duckmodel.js';
import { DuckActivity, duckPose, blankPose } from '../../src/duckmotion.js';
import { duckSleepPose } from '../../src/ducklife.js';
import { DUCKS } from '../../src/config.js';
import { DUCK_GAITS, DUCK_POSES, duckDay } from './river-duck-day.mjs';

export const DUCK_ZONES = ['river-duck-female', 'river-duck-male'];
const DUCK_RIG = new URL('../../models/duck-rigged.glb', import.meta.url);
const GAITS = DUCK_GAITS, POSES = DUCK_POSES;
const CLIP_HZ = 30;

const turn = (q, x, y, z) => { if (x || y || z) q.multiply(new Quaternion().setFromEuler(new Euler(x, y, z))); };

/** One pose clip: the base rig clip sampled at CLIP_HZ with ducks.js's additive bone offsets, the body's pitch, roll,
 *  lift and forward shift (the web moves the whole mesh) on Joint_Root, whose rest is the model origin at the feet. */
function poseClip(spec, female, bones, base) {
  const frames = Math.round(spec.seconds * CLIP_HZ), times = [], values = {};
  const tracks = base.tracks.map((t) => ({ t, at: t.createInterpolant(), node: t.name.split('.')[0], path: t.name.split('.')[1] }));
  const names = ['Joint_Root', 'Joint_Neck', 'Joint_Head', 'Joint_Tail', 'Joint_Wing_L', 'Joint_Wing_R', ...tracks.map((t) => t.node)];
  const touched = [...new Set(names)];
  for (const n of touched) values[n] = { q: [], p: [] };
  const activity = spec.kind ? Object.assign(new DuckActivity(1), { kind: spec.kind, dur: spec.seconds, side: spec.side ?? 1 }) : null;
  const still = { swimming: false, moving: false, kissing: false };
  for (let f = 0; f <= frames; f++) {
    const t = (f / frames) * spec.seconds;
    times.push(t);
    const local = Object.fromEntries(touched.map((n) => [n, { q: bones[n].quaternion.clone(), p: bones[n].position.clone() }]));
    let o;
    if (spec.stroke) {
      // #2943: the swim stroke of a swimming, moving bird (duckPose) and ducks.js's bob, b.phase = 4 pi cycles t / seconds
      const phase = 4 * Math.PI * spec.cycles * t / spec.seconds;
      o = duckPose({ swimming: true, moving: true, kissing: false, phase }, null);
      o.ty += DUCKS.bob * Math.sin(phase);
    } else if (activity) { activity.t = t; o = duckPose(still, activity); } else o = duckSleepPose(blankPose(), 1, t * (2 * Math.PI / spec.seconds) / 1.8, female ? 1 : -1);
    // The take-off flaps until 85% (ducks.js: o.flap), then holds the idle clip.
    const clip = spec.kind === 'takeoff' && !o.flap ? null : base;
    if (clip) for (const tr of tracks) {
      const v = tr.at.evaluate(t % base.duration);
      if (tr.path === 'quaternion') local[tr.node].q.fromArray(v); else if (tr.path === 'position') local[tr.node].p.fromArray(v);
    }
    const neck = local.Joint_Neck;
    neck.p.add(new Vector3(o.neckSide, o.neckDown, o.neckBack));
    turn(neck.q, o.neckX, o.neckY, 0); turn(local.Joint_Head.q, o.headX, 0, 0); turn(local.Joint_Tail.q, 0, o.tailY, 0);
    turn(local.Joint_Wing_L.q, 0, 0, -o.wing); turn(local.Joint_Wing_R.q, 0, 0, o.wing);
    local.Joint_Root.p.set(0, o.lift + o.ty, o.surge + o.tz);
    local.Joint_Root.q.setFromEuler(new Euler(o.pitch, 0, o.roll, 'YXZ'));
    for (const n of touched) { values[n].q.push(...local[n].q.toArray()); values[n].p.push(...local[n].p.toArray()); }
  }
  const out = [];
  for (const n of touched) {
    out.push(new QuaternionKeyframeTrack(`${n}.quaternion`, times, values[n].q));
    if (n === 'Joint_Root' || n === 'Joint_Neck') out.push(new VectorKeyframeTrack(`${n}.position`, times, values[n].p));
  }
  return new AnimationClip(spec.name, spec.seconds, out);
}

/** Rebind the actual rig and clips exactly as Ducks.setupRigged does for each sex, plus the baked pose clips. */
export async function exportDuckModel(bytes, female, formatVersion) {
  const gltf = await new GLTFLoader().parseAsync(bytes, '');
  const zone = DUCK_ZONES[female ? 0 : 1];
  const rig = [], bones = {};
  gltf.scene.traverse(node => { if (node.isSkinnedMesh) rig.push(node); if (node.isBone) bones[node.name] = node; });
  if (rig.length !== 1) throw Error(`Expected one ${zone} rigged mesh`);
  const [mesh] = rig;
  mesh.geometry = duckRigGeometry(female);
  mesh.material = new MeshStandardMaterial({ vertexColors: true, roughness: 1 });
  if (!mesh.geometry.index || mesh.geometry.attributes.skinIndex.count !== mesh.geometry.attributes.position.count ||
      mesh.geometry.attributes.skinWeight.count !== mesh.geometry.attributes.position.count) throw Error(`Incomplete skin for ${zone}`);
  const gaits = GAITS.map(name => {
    const clip = gltf.animations.find(item => item.name === name);
    if (!clip?.tracks.length || clip.duration <= 0) throw Error(`Web duck rig lacks ${name}`);
    return clip;
  });
  const animations = [...gaits, ...POSES.map((spec) => poseClip(spec, female, bones, gaits[GAITS.indexOf(spec.base)]))];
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
  const day = duckDay(ground);
  return { models, rows: { ...day, models: models.map(({ zone, clips }) => ({ zone, clips })) } };
}

