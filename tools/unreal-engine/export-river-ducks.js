// The Höje å mallards for Unreal (#2345, #2662, #3554): Realism Foundry 3D's drake and hen at full detail, with every movement
// of src/duckfigure.js baked into clips, and a whole day of the web's local flock (DuckFlock with the seeded DuckActivity
// per bird and duckNight's dusk-to-dawn rest) baked from the drawn terrain. The game plays the day by the shared sky hour;
// the take-off from a rushing player runs live in river_ducks.py.
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { AnimationClip, QuaternionKeyframeTrack, VectorKeyframeTrack } from 'three';
import { duck, resting } from '../../src/foundry-duck.js';
import { figureTarget } from '../../src/duckfigure.js';
import { DUCKS, DUCK_MODEL } from '../../src/config.js';
import { DUCK_BAKES, duckDay } from './river-duck-day.mjs';

export const DUCK_ZONES = ['river-duck-female', 'river-duck-male'];
const CLIP_HZ = 30, SEAM = .6; // s: a clip that goes round eases into its own start
const PHASES = ['travel', 'paddle', 'side'];

/** The pose of a bake at `t`. Steps and strokes are whole turns of the clip, so they go round by themselves. */
function poseAt(spec, female, t) {
  const b = { swimming: false, moving: false, sleeping: false, kissing: false, eating: 0, female, ...spec.brain };
  if (b.eating) b.eating = DUCKS.eat * (1 - t / spec.seconds);
  const a = spec.kind ? { kind: spec.kind, t, dur: spec.seconds, side: spec.side ?? 1 } : null;
  return { ...resting, stepping: 0, ...figureTarget(b, a, { t }), paddle: 2 * Math.PI * (spec.strokes ?? 0) * t / spec.seconds,
    travel: 1e-6 + (spec.walk ?? 0) * t / spec.seconds };
}

/** One clip: every bone's turn, and its place and size where the movement changes them. A bird in the water stands
 *  DUCKS.habitat.sink under it, as the baked day's places do. */
function bake(spec, female, figure) {
  const frames = Math.round(spec.seconds * CLIP_HZ), times = [], turns = {}, places = {}, sizes = {};
  for (const name in figure.joints) { turns[name] = []; places[name] = []; sizes[name] = []; }
  const first = spec.loop ? poseAt(spec, female, 0) : null;
  for (let f = 0; f <= frames; f++) {
    const t = f / frames * spec.seconds, pose = poseAt(spec, female, t);
    const w = spec.loop ? Math.max(0, 1 - (spec.seconds - t) / Math.min(SEAM, spec.seconds / 3)) : 0;
    if (w) for (const key in pose) if (!PHASES.includes(key)) pose[key] += (first[key] - pose[key]) * w * w * (3 - 2 * w);
    figure.setPose(pose);
    times.push(t);
    for (const [name, bone] of Object.entries(figure.joints)) {
      turns[name].push(...bone.quaternion); places[name].push(...bone.position); sizes[name].push(...bone.scale);
      if (name === 'Hips') places[name][places[name].length - 2] += DUCKS.habitat.sink * pose.afloat;
    }
  }
  const out = [], rest = (list, at) => list.every((v, i) => Math.abs(v - at[i % at.length]) < 1e-6);
  for (const name in figure.joints) {
    out.push(new QuaternionKeyframeTrack(`${name}.quaternion`, times, turns[name]));
    if (!rest(places[name], figure.rest[name].at)) out.push(new VectorKeyframeTrack(`${name}.position`, times, places[name]));
    if (!rest(sizes[name], figure.rest[name].size)) out.push(new VectorKeyframeTrack(`${name}.scale`, times, sizes[name]));
  }
  return new AnimationClip(spec.name, spec.seconds, out);
}

export async function exportDuckModel(female, formatVersion) {
  const zone = DUCK_ZONES[female ? 0 : 1], figure = duck({ bird: female ? 'hen' : 'drake', size: DUCK_MODEL.size, detail: 'full' });
  figure.rest = Object.fromEntries(Object.entries(figure.joints).map(([name, bone]) => [name, { at: bone.position.toArray(), size: bone.scale.toArray() }]));
  const animations = DUCK_BAKES.map((spec) => bake(spec, female, figure)), { root } = figure;
  figure.setPose({});
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  let nodes = 0, triangles = 0;
  root.traverse(node => {
    nodes++;
    if (node.isMesh) triangles += node.geometry.index.count / 3;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return { zone, model, nodes, triangles, clips: animations.map(({ name, duration }) => ({ name, seconds: duration })) };
}

export async function riverDuckExport(ground, formatVersion) {
  const models = [];
  for (const female of [true, false]) models.push(await exportDuckModel(female, formatVersion));
  const day = duckDay(ground);
  return { models, rows: { ...day, models: models.map(({ zone, clips }) => ({ zone, clips })) } };
}
