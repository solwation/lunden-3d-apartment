import { Group, Mesh, MeshStandardMaterial } from 'three';
import { FISHING, SITE } from '../../src/config.js';
import { caughtFishGeometry } from '../../src/caughtfish.js';
import { floatGeometry, rodGeometry, ROD_TIP } from '../../src/fishingmodel.js';
import { catchCm, riverPoint, riverProject, swimIntervals, waterAt } from '../../src/riverfishswim.js';
import { webYawToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

export const FISHING_ZONE = 'river-fishing-props';
const NODES = { rod: 'river_fishing_rod', float: 'river_fishing_float', catch: 'river_fishing_perch' };
const SPECIES = 'abborre';

export function fishingMeasurements(ground) {
  const { home, cast, wait, species, drawDist, reach, float } = FISHING;
  const projected = riverProject(home.x, home.z);
  let start, end, along = 0;
  for (let i = 1; i < SITE.river.path.length; i++) {
    const [ax, az] = SITE.river.path[i - 1], [bx, bz] = SITE.river.path[i];
    const length = Math.hypot(bx - ax, bz - az);
    if (projected.s < along + length) {
      start = riverPoint(along);
      end = riverPoint(along + length);
      break;
    }
    along += length;
  }
  if (!start || !end) throw Error('The fishing rod no longer overlooks a river segment');
  const water = ({ x, z, s }) => webToUnrealRounded([x, waterAt(s), z]);
  const nearbyWater = swimIntervals.filter(([a, b]) => a < end.s && b > start.s)
    .map(([a, b]) => Math.min(b - 1, Math.max(a + 1, projected.s)))
    .sort((a, b) => Math.abs(a - projected.s) - Math.abs(b - projected.s))[0];
  if (!Number.isFinite(nearbyWater)) throw Error('The bridge section has no swimming interval');
  return {
    version: 1,
    zone: FISHING_ZONE,
    nodes: NODES,
    homeCm: webToUnrealRounded([home.x, ground(home.x, home.z) + 0.018, home.z]),
    homeYaw: webYawToUnrealYaw(home.yaw * 180 / Math.PI),
    rodTipCm: -ROD_TIP.z * 100,
    channel: { startCm: water(start), endCm: water(end), halfWidthsCm: [start.hw * 100, end.hw * 100] },
    cast: { minCm: cast.min * 100, maxCm: cast.max * 100, edgeCm: cast.edge * 100,
      flightSeconds: cast.flight, arcCm: cast.arc * 100, reachCm: reach * 100 },
    bite: { minSeconds: wait.min, windowSeconds: wait.window, shySeconds: wait.shy,
      radiusCm: wait.radius * 100, spotCm: water(riverPoint(nearbyWater)),
      localRate: wait.rate * species[SPECIES].bite, bobCm: float.bob[0] * 100, bobHz: float.bob[1], dipCm: float.dip * 100 },
    catch: { species: SPECIES, lengthCm: catchCm(0, 0, undefined, species[SPECIES].cm) },
    drawDistanceCm: drawDist * 100,
    source: 'src/fishingmodel.js rodGeometry and floatGeometry; src/caughtfish.js caughtFishGeometry; src/riverfishswim.js riverPoint, waterAt and catchCm; src/config.js FISHING',
  };
}

export function fishingProps(rows, formatVersion, materialKey) {
  const root = new Group();
  root.name = rows.zone;
  root.userData = { id: rows.zone, zone: rows.zone, kind: 'zone', formatVersion };
  const size = rows.catch.lengthCm / 100;
  const models = {
    rod: rodGeometry().rotateY(-Math.PI / 2),
    float: floatGeometry(),
    catch: caughtFishGeometry(rows.catch.species).clone().scale(size, size, size).rotateZ(Math.PI / 2).rotateY(Math.PI / 2),
  };
  let triangles = 0;
  for (const [role, geometry] of Object.entries(models)) {
    triangles += (geometry.index?.count ?? geometry.attributes.position.count) / 3;
    const id = rows.nodes[role];
    const material = materialKey(new MeshStandardMaterial({ vertexColors: true, roughness: .6 }), `${id}_vc`);
    const model = new Mesh(geometry, material);
    model.name = id;
    model.userData = { id, zone: rows.zone, kind: 'interactive', name: id, materialKeys: [material.name], noCollision: true };
    root.add(model);
  }
  return { root, triangles };
}
