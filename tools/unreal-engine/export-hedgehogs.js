// The web's three hedgehogs for Unreal (#3581, the web's #3572): Realism Foundry 3D's hedgehog with its own clips, and for each
// animal what src/hedgehogs.js gives its HedgehogBrain: the night round's legs (nightRound), the trees it goes round and a grid of
// the drawn ground round its lawn with where it may walk. The game runs the brain itself (python/hedgehogs.py) on the
// same wall clock, so a hedgehog is at the same place of its round there as on the web.
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { HEDGEHOGS as C } from '../../src/config.js';
import { HedgehogBrain } from '../../src/hedgehogbrain.js';
import { hedgehog } from '../../src/foundry-hedgehog.js';
import { inSandbox } from '../../src/sandbox.js';
import { stepSurface } from '../../src/stepsurface.js';
import { roundCm, webRotationYToUnrealYaw } from './coordinates.mjs';

export const HEDGEHOG_ZONE = 'hedgehog';
export const HEDGEHOG_CLIPS = ['walk', 'run', 'sniff', 'listen', 'eat', 'freeze', 'curl', 'ball', 'uncurl']; // the acts of HedgehogBrain
export const ONCE = ['curl', 'uncurl', 'eat']; // src/hedgehogs.js
const CELL = 0.5; // m between the grid's points
const BEYOND = 7; // m round the lawn: a worm may lie C.smell outside it
const flat = (x, z) => [roundCm(x * 100), roundCm(z * 100)];

/** One mesh with two materials: Foundry's shiny nose, a mesh of its own on the head's bone, becomes part of the skin. */
function oneSkin(figure) {
  const skin = figure.mesh, nose = figure.root.getObjectByName('Nose');
  if (!nose) return skin;
  figure.root.updateMatrixWorld(true);
  const bone = skin.skeleton.bones.indexOf(nose.parent);
  if (bone < 0) throw Error("The hedgehog's nose is not on a bone of its skin");
  const own = nose.geometry.clone().applyMatrix4(skin.matrixWorld.clone().invert().multiply(nose.matrixWorld)), body = skin.geometry;
  const n = own.attributes.position.count, at = body.attributes.position.count, joined = new THREE.BufferGeometry();
  for (const [name, a] of Object.entries(body.attributes)) {
    const size = a.itemSize, out = new a.array.constructor(a.array.length + n * size); out.set(a.array);
    const from = own.attributes[name], full = a.normalized ? 255 : 1;
    for (let i = 0; i < n; i++) for (let k = 0; k < size; k++) {
      out[(at + i) * size + k] = name === 'skinIndex' ? (k ? 0 : bone) : name === 'skinWeight' ? (k ? 0 : full) : name === 'color' ? full : from.array[i * size + k];
    }
    joined.setAttribute(name, new THREE.BufferAttribute(out, size, a.normalized));
  }
  const a = body.index.array, b = own.index.array, index = new Uint32Array(a.length + b.length);
  index.set(a); for (let i = 0; i < b.length; i++) index[a.length + i] = b[i] + at;
  joined.setIndex(new THREE.BufferAttribute(index, 1));
  joined.addGroup(0, a.length, 0); joined.addGroup(a.length, b.length, 1);
  skin.geometry = joined; skin.material = [skin.material, nose.material];
  nose.removeFromParent();
  return skin;
}

/** The model as Foundry makes it, full detail, with the nine clips the brain shows. */
export async function hedgehogModel(formatVersion) {
  const zone = HEDGEHOG_ZONE, figure = hedgehog({ detail: 'full' });
  figure.seek('eat', 0.25); figure.root.updateMatrixWorld(true);
  const mouth = figure.mouth.getWorldPosition(new THREE.Vector3()).z; // (src/hedgehogs.js build: where it picks something up)
  figure.seek('walk', 0);
  const skin = oneSkin(figure), { root } = figure;
  const animations = HEDGEHOG_CLIPS.map((name) => {
    const clip = figure.clips.find((c) => c.name === name);
    if (!clip) throw Error(`Foundry's hedgehog lacks ${name}`);
    return clip.clone();
  });
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  let nodes = 0;
  root.traverse((node) => {
    nodes++;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return { zone, model, nodes, triangles: skin.geometry.index.count / 3, mouth, clips: animations.map(({ name, duration }) => ({ name, seconds: duration })) };
}

/** main.js `walkable`: a lawn. */
export const lawn = (world, ground) => (x, z) => !inSandbox(x, z) && stepSurface(world, { x, y: ground(x, z), z }) === 'grass';

/** The ground (cm) and where it may walk, every CELL m round its lawn: `z` and `open` row by row, x fastest. */
function grid(spec, ground, ok) {
  const A = spec.area, x0 = A.x0 - BEYOND, z0 = A.z0 - BEYOND, cols = Math.ceil((A.x1 - A.x0 + 2 * BEYOND) / CELL) + 1, rows = Math.ceil((A.z1 - A.z0 + 2 * BEYOND) / CELL) + 1;
  const z = []; let open = '';
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const px = x0 + c * CELL, pz = z0 + r * CELL, y = ground(px, pz);
    z.push(Number.isFinite(y) ? roundCm(y * 100) : 0);
    open += Number.isFinite(y) && ok(px, pz) ? '1' : '0';
  }
  return { fromCm: flat(x0, z0), cellCm: CELL * 100, cols, rows, z, open };
}

/** What each animal's brain needs on the export's site. */
export function hedgehogRows({ world, ground, trees, ok = lawn(world, ground) }, mouth) {
  const m = (v) => roundCm(v * 100), cm = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v * 100]));
  const { stillAfter, ...shy } = C.shy;
  return {
    version: 1, source: 'src/hedgehogs.js Hedgehogs; src/hedgehogbrain.js HedgehogBrain, nightRound; src/config.js HEDGEHOGS',
    zone: HEDGEHOG_ZONE, clipNames: HEDGEHOG_CLIPS, once: ONCE, drawDistanceCm: m(C.drawDist), months: C.months, dark: C.dark, light: C.light,
    epoch: C.epoch, idSeconds: 97, paceCm: m(C.pace), runCm: m(C.run), catchUpCm: m(C.catchUp), turn: C.turn, marginCm: m(C.margin),
    shyCm: cm(shy), stillAfter, curlAt: C.curlAt, freeze: C.freeze, calm: C.calm, ballCalm: C.ballCalm, flee: C.flee, smellCm: m(C.smell), wait: C.wait,
    chew: C.chew, stuck: C.stuck, unseenCm: m(C.unseen), snuffle: C.snuffle, hearCm: m(C.hear), heartScale: C.heartScale,
    gait: { runAboveCm: 24, run: 0.338, walk: 0.072 }, // HedgehogBrain.walk: m/s of the clips at rate 1
    animals: C.animals.map((spec, id) => {
      const b = new HedgehogBrain(spec, id, { trees, ok, mouth: mouth * spec.size }), A = spec.area;
      return { name: spec.name, id, where: spec.zone, size: spec.size, mouthCm: m(mouth * spec.size), home: flat(...spec.home), period: b.plan.period,
        legs: b.plan.legs.map((g) => ({ a: flat(g.ax, g.az), b: flat(g.bx, g.bz), yaw: roundCm(webRotationYToUnrealYaw(g.yaw)), t0: g.t0, walk: g.walk, rest: g.rest })),
        trees: b.trees.filter((t) => t.x > A.x0 - BEYOND - 1 && t.x < A.x1 + BEYOND + 1 && t.z > A.z0 - BEYOND - 1 && t.z < A.z1 + BEYOND + 1).map((t) => flat(t.x, t.z)),
        grid: grid(spec, ground, ok) };
    }),
  };
}

export async function hedgehogExport(site, formatVersion) {
  const { mouth, ...model } = await hedgehogModel(formatVersion);
  return { ...model, rows: { ...hedgehogRows(site, mouth), clips: model.clips } };
}
