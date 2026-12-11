import { Group, Mesh, MeshStandardMaterial } from 'three';
import { FISHING, RIVER_FISH, SITE } from '../../src/config.js';
import { caughtFishGeometry } from '../../src/caughtfish.js';
import { floatGeometry, rodGeometry, ROD_TIP } from '../../src/fishingmodel.js';
import { catchCm, fishSpec, riverPoint, riverProject, swimIntervals, waterAt } from '../../src/riverfishswim.js';
import { webToUnreal, webYawToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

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
    source: 'src/fishingmodel.js rodGeometry and floatGeometry; src/caughtfish.js caughtFishGeometry; src/riverfishswim.js riverPoint, waterAt, fishSpec and catchCm; src/fishing.js appetite; src/config.js FISHING, RIVER_FISH and SITE.river',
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
