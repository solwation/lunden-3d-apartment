import { Color, Group, Mesh, MeshStandardMaterial, PerspectiveCamera, Quaternion, Scene, Vector3 } from 'three';
import { FISHING, RIVER_FISH, SITE } from '../../src/config.js';
import { caughtFishGeometry } from '../../src/riverfishmodel.js';
import { floatGeometry, rodGeometry, ROD_TIP } from '../../src/fishingmodel.js';
import { catchCm, fishSpec, riverPoint, riverProject, swimIntervals, waterAt } from '../../src/riverfishswim.js';
import { roundCm, webToUnreal, webYawToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const FISHING_ZONE = 'river-fishing-props';
const NODES = { rod: 'river_fishing_rod', float: 'river_fishing_float' };
/** #2696: one caught-fish model per species (ASCII node names: the Interchange import keeps them as asset names). */
const ascii = (name) => name.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const catchNode = (name) => `river_fishing_catch_${ascii(name)}`;
const label = (name) => name[0].toUpperCase() + name.slice(1);
const r4 = (v) => Math.round(v * 1e4) / 1e4;

/** #2696: the river's centre line as the cast and the bite use it (riverProject / riverPoint / waterAt): each vertex in Unreal
 *  cm with the water line as Z, and half the open channel at it (the width riverPoint interpolates along a segment). */
function riverLine() {
  const path = SITE.river.path, pointsCm = [], halfCm = [];
  let s = 0;
  path.forEach(([x, z], i) => {
    if (i) s += Math.hypot(x - path[i - 1][0], z - path[i - 1][1]);
    pointsCm.push(webToUnreal([x, waterAt(s), z]).map(r4));
    halfCm.push(r4((SITE.river.widths ? SITE.river.widths[i] : SITE.river.width) * 50));
  });
  return { pointsCm, halfCm };
}

/** Open water beside the rod's home (the nearest point of a swimming interval on the bridge segment): where the tests cast. */
function castSpot(home) {
  const projected = riverProject(home.x, home.z);
  let start, end, along = 0;
  for (let i = 1; i < SITE.river.path.length; i++) {
    const [ax, az] = SITE.river.path[i - 1], [bx, bz] = SITE.river.path[i];
    const length = Math.hypot(bx - ax, bz - az);
    if (projected.s < along + length) { start = along; end = along + length; break; }
    along += length;
  }
  if (start === undefined) throw Error('The fishing rod no longer overlooks a river segment');
  const s = swimIntervals.filter(([a, b]) => a < end && b > start)
    .map(([a, b]) => Math.min(b - 1, Math.max(a + 1, projected.s)))
    .sort((a, b) => Math.abs(a - projected.s) - Math.abs(b - projected.s))[0];
  if (!Number.isFinite(s)) throw Error('The bridge section has no swimming interval');
  const p = riverPoint(s);
  return webToUnrealRounded([p.x, waterAt(s), p.z]);
}

export function fishingMeasurements(ground) {
  const { home, cast, wait, species, drawDist, reach, float, respawn } = FISHING;
  const names = Object.keys(species);
  return {
    version: 2,
    zone: FISHING_ZONE,
    nodes: NODES,
    homeCm: webToUnrealRounded([home.x, ground(home.x, home.z) + 0.018, home.z]),
    homeYaw: webYawToUnrealYaw(home.yaw * 180 / Math.PI),
    rodTipCm: -ROD_TIP.z * 100,
    river: riverLine(),
    castSpotCm: castSpot(home),
    cast: { minCm: cast.min * 100, maxCm: cast.max * 100, edgeCm: cast.edge * 100,
      flightSeconds: cast.flight, arcCm: cast.arc * 100, reachCm: reach * 100 },
    bite: { minSeconds: wait.min, windowSeconds: wait.window, shySeconds: wait.shy, radiusCm: wait.radius * 100,
      rate: wait.rate, idleHintSeconds: wait.idleHint, bobCm: float.bob[0] * 100, bobHz: float.bob[1], dipCm: float.dip * 100 },
    // #2696: the species a fish may be (appetite and caught length range) and every river fish's species and caught length
    // (fishSpec / catchCm at the room's first life, born 0: Unreal has no caught fish leaving the river yet, #2965)
    species: names.map((name) => ({ name, label: label(name), bite: species[name].bite, cm: species[name].cm, node: catchNode(name) })),
    fish: Array.from({ length: RIVER_FISH.count }, (_, id) => {
      const name = fishSpec(id).spec.name;
      return { id, species: names.indexOf(name), cm: catchCm(id, 0, RIVER_FISH.seed, species[name]?.cm ?? [15, 40]) };
    }),
    respawnSeconds: respawn,
    drawDistanceCm: drawDist * 100,
    source: 'src/fishingmodel.js rodGeometry and floatGeometry; src/riverfishmodel.js caughtFishGeometry; src/riverfishswim.js riverPoint, waterAt, fishSpec and catchCm; src/fishing.js appetite; src/config.js FISHING, RIVER_FISH and SITE.river',
  };
}

/** #2697: the caught fish the hand keeps (src/fishing.js CaughtFish, FISHING.keep of them): carry items with the web's held pose (at
 *  KEPT_LENGTH: Unreal holds every catch at one pose), the cooking in the pan (FISHING.cook, cookrules caughtFish) and each
 *  species' mean skin luminance for the golden / charred tint (CaughtFish.paint). Async: it builds a real CaughtFish. */
export const KEPT_LENGTH = 0.3; // m: the catch length the shared held pose is taken at (-0.42 - L * 0.15 m ahead)
export async function keptMeasurements() {
  const [{ CaughtFish }, { cookRate }] = await Promise.all([import('../../src/fishing.js'), import('../../src/cookrules.js')]);
  const scene = new Scene(), camera = new PerspectiveCamera(), host = { onMessage() {} };
  const view = (v) => [-v.z, v.x, v.y];
  const axes = (q) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
    .map(([k, e]) => [k, view(new Vector3(...e).applyQuaternion(q)).map(roundCm)]));
  const fish = new CaughtFish(scene, camera, host, { species: 'abborre', cm: Math.round(KEPT_LENGTH * 100) }, new Vector3());
  const q = new Quaternion().setFromEuler(fish.heldPose.rot);
  const held = { location: view(fish.heldPose.pos).map((n) => roundCm(n * 100)), axes: axes(q),
    hand: handPose(fish, fish.heldPose.pos.clone(), q, fish.model.scale) };
  const lum = (name) => r4(new CaughtFish(scene, camera, host, { species: name, cm: FISHING.species[name].cm[0] }, new Vector3())
    .mesh.geometry.userData.lum ?? FISHING.cook.skin);
  const { done, burn, bites, golden, char, skin } = FISHING.cook;
  const surface = (cook) => { fish.cook = cook; fish.paint(); return [r4(fish.mat.roughness), r4(fish.mat.metalness)]; };
  const [[roughRaw, metalRaw], [roughCooked, metalCooked]] = [surface(0), surface(1)];
  return {
    ids: Array.from({ length: FISHING.keep }, (_, n) => `river_fishing_kept_${n}`), held,
    grabHalfCm: [14, 14, 14], boxLocalCm: [60, 35, 35], // (the web's pick: a sphere of max(0.14, L / 2) m round the fish; the box scales with it)
    cook: { done, burn, bites, panRate: cookRate('caughtFish', 'pan'), skin, goldenLinear: new Color(golden).toArray().map(r4),
      charLinear: new Color(char).toArray().map(r4), lums: Object.keys(FISHING.species).map(lum),
      roughRaw, metalRaw, roughCooked, metalCooked }, // (CaughtFish.paint: the surface once any cooking has begun)
    words: { raw: 'Fisken är rå – grilla eller stek den först', busy: 'Stekpannan är upptagen', hobOff: 'Slå på plattan så steks fisken',
      cooked: 'stekt', burnt: 'bränd' },
  };
}

export function fishingProps(rows, formatVersion, materialKey) {
  const root = new Group();
  root.name = rows.zone;
  root.userData = { id: rows.zone, zone: rows.zone, kind: 'zone', formatVersion };
  const models = {
    [rows.nodes.rod]: rodGeometry().rotateY(-Math.PI / 2),
    [rows.nodes.float]: floatGeometry(),
  };
  // #2696: each species at 1 m (caughtFishGeometry is a unit body; the game scales it to the catch's length)
  for (const s of rows.species) models[s.node] = caughtFishGeometry(s.name).clone().rotateZ(Math.PI / 2).rotateY(Math.PI / 2);
  let triangles = 0;
  for (const [id, geometry] of Object.entries(models)) {
    triangles += (geometry.index?.count ?? geometry.attributes.position.count) / 3;
    const material = materialKey(new MeshStandardMaterial({ vertexColors: true, roughness: .6 }), `${id}_vc`);
    const model = new Mesh(geometry, material);
    model.name = id;
    model.userData = { id, zone: rows.zone, kind: 'interactive', name: id, materialKeys: [material.name], noCollision: true };
    root.add(model);
  }
  return { root, triangles };
}
