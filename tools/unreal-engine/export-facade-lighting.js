// #2324. Read the built desktop meshes before the export strips the web shader's per-pane attributes.
// All positions and room dimensions below are in Unreal centimetres. Horizontal normals are Unreal [X,Y].
import * as THREE from 'three';
import { COURTYARD, HUS_L, NEIGHBOR_OPENINGS, ROOM_MAP, WINDOW_SCHEDULE } from '../../src/config.js';
import { roomColours, roomLevels } from '../../src/interiormap.js';
import { roundCm, webToUnreal, webToUnrealRounded } from './coordinates.mjs';

const cm = (v) => roundCm(100 * v);
function roomPanes(mesh, isHusL) {
  const { position, roomC, roomA, roomB, normal } = mesh.geometry.attributes;
  if (!roomC || !roomA || !roomB) throw new Error('Desktop room attributes missing on ' + mesh.name);
  const panes = new Map(), centre = new THREE.Vector3();
  const index = mesh.geometry.index, vertices = index?.count ?? position.count;
  const vert = (i) => index ? index.getX(i) : i;
  // A single room can span both triangles of a pane, or the many triangles of a thin glazed box.
  // Choose the normal of its largest upright triangle, to avoid tiny edge and horizontal cap faces.
  const p = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3(), n = new THREE.Vector3();
  for (let i = 0; i < vertices; i += 3) {
    const v = vert(i);
    if (roomC.getW(v) <= 0) continue;
    const building = isHusL ? 'Hus L' : mesh.userData.buildingRanges.find((r) => v < r.end).building;
    n.fromBufferAttribute(normal, v).transformDirection(mesh.matrixWorld);
    if (Math.abs(n.y) > 0.5) continue;
    p.fromBufferAttribute(position, v);
    a.fromBufferAttribute(position, vert(i + 1)).sub(p);
    b.fromBufferAttribute(position, vert(i + 2)).sub(p);
    const area = a.cross(b).lengthSq();
    centre.fromBufferAttribute(roomC, v).applyMatrix4(mesh.matrixWorld);
    const key = centre.toArray().join(',');
    const previous = panes.get(key), faces = previous?.faces ?? new Map();
    const direction = [n.x, n.z], directionKey = direction.map((v) => v.toFixed(4)).join(',');
    const offset = cm(p.applyMatrix4(mesh.matrixWorld).sub(centre).dot(n));
    if (area > (faces.get(directionKey)?.area ?? 0)) faces.set(directionKey, { area, normal: direction, offset });
    if (area <= (previous?.area ?? 0)) continue;
    const packed = roomB.getX(v), kind = Math.floor(packed + 0.001), seed = roomB.getY(v);
    const data = {
      // #2456: G for the garage box's park windows; the web draws rooms behind them too.
      house: building === 'garage' ? 'G' : building.slice(-1), position: webToUnrealRounded(centre.toArray()),
      normal: [n.x, n.z], halfWidth: cm(roomB.getZ(v)), halfHeight: cm(roomB.getW(v)),
      depth: cm(roomC.getW(v)), floor: cm(roomA.getX(v)), ceiling: cm(roomA.getY(v)),
      left: cm(roomA.getZ(v)), right: cm(roomA.getW(v)), dressing: ROOM_MAP.kinds[kind].name,
      cover: (packed % 1) / 0.99, seed, colours: roomColours(seed), duskLit: mesh.name === 'neighborLitGlass'
    };
    panes.set(key, { area, data, faces });
  }
  return [...panes.values()].map(({ data, faces }) => ({ ...data,
    faces: [...faces.values()].filter(({ normal }) => Math.abs(normal[0]*data.normal[0]+normal[1]*data.normal[1]) > .999)
      .map(({ normal, offset }) => ({ normal, offset })) }));
}

function scheduledWindows({ object, habits, plainGlazing }, routines) {
  const windows = [], transform = new THREE.Matrix4(), point = new THREE.Vector3(), q = new THREE.Quaternion(), scale = new THREE.Vector3();
  const face = new THREE.Vector3(), { width, height } = object.geometry.parameters;
  for (let i = 0; i < object.count; i++) {
    const habit = habits[i];
    // A missing local house means a neighbouring building, independent of Lunden power (#2421).
    object.getMatrixAt(i, transform);
    const e = transform.elements, f = Math.fround;
    const dot = f(f(f(e[12]*f(12.9898)) + f(e[13]*f(78.233))) + f(e[14]*f(37.719)));
    const noise = f(f(Math.sin(dot))*f(43758.5453)), glowSeed = noise - Math.floor(noise);
    transform.premultiply(object.matrixWorld).decompose(point, q, scale);
    face.set(0, 0, 1).applyQuaternion(q);
    const { key, hall = false, home, kind, on, off, morning, wake, leave, rgb, tv } = habit;
    routines[key] ??= { home, kind, on, off, morning, wake, leave, rgb, tv };
    windows.push({ house: habit.house ?? 'external', localPower: !!habit.house, position: webToUnrealRounded(point.toArray()), normal: [face.x, face.z],
      width: cm(width * scale.x), height: cm(height * scale.y), glowSeed, hall, plainGlazing: plainGlazing?.[i] ?? false, routine: key });
  }
  return windows;
}

// Preserve the source wash cuts round doors and windows and the terrain-following pool triangles.
// `colour` (sRGB hex) and `peak` are the web material's colour and full-fade opacity.
function surfaceGeometry(mesh, start = 0, count = null) {
  const { position, uv } = mesh.geometry.attributes, index = mesh.geometry.index;
  const point = new THREE.Vector3(), vertices = [], indices = [], seen = new Map();
  for (let i = start; i < start + (count ?? index?.count ?? position.count); i++) {
    const v = index ? index.getX(i) : i;
    const xyz = webToUnrealRounded(point.fromBufferAttribute(position, v).applyMatrix4(mesh.matrixWorld).toArray());
    const vertex = [...xyz, uv.getX(v), uv.getY(v)], key = vertex.join(',');
    if (!seen.has(key)) { seen.set(key, vertices.length); vertices.push(vertex); }
    indices.push(seen.get(key));
  }
  return { vertices, indices };
}

function glowSurface(mesh, colour, peak, name = mesh.name) {
  return { name, colour, peak, ...surfaceGeometry(mesh) };
}

function pergolaBulbsData(group) {
  const { on, lit, off, lods } = group.userData.pergolaBulbs;
  if (lods.length !== COURTYARD.pergolas.length) throw new Error('Missing desktop pergola near/far bulbs');
  return { on, lit, off, sets: lods.map(({ near, far, start, end }) => {
    near.updateWorldMatrix(true, false);
    far.updateWorldMatrix(true, false);
    const box = near.geometry.boundingBox.clone().applyMatrix4(near.matrixWorld);
    return { min: webToUnreal(box.min.toArray()), max: webToUnreal(box.max.toArray()),
      start: start * 100, end: end * 100, near: surfaceGeometry(near), far: surfaceGeometry(far) };
  }) };
}

// #2430: the courtyard bollards' bands under the caps (courtyard.js `bollardBands`), their upright faces only (the caps
// lie inside the bollard), each corner moved `clear` m out along its normal so the band clears the imported gard band.
function bandSurface(mesh, clear = 0.001) {
  const { position, normal, uv } = mesh.geometry.attributes, index = mesh.geometry.index;
  const point = new THREE.Vector3(), n = new THREE.Vector3(), normals = new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld);
  const vertices = [], indices = [], seen = new Map(), corner = (i) => index ? index.getX(i) : i;
  for (let t = 0; t < (index?.count ?? position.count); t += 3) {
    const face = [0, 1, 2].map((k) => corner(t + k));
    if (face.some((v) => Math.abs(n.fromBufferAttribute(normal, v).applyMatrix3(normals).normalize().y) > 0.5)) continue;
    for (const v of face) {
      n.fromBufferAttribute(normal, v).applyMatrix3(normals).normalize();
      point.fromBufferAttribute(position, v).applyMatrix4(mesh.matrixWorld).addScaledVector(n, clear);
      const vertex = [...webToUnrealRounded(point.toArray()), uv.getX(v), uv.getY(v)], key = vertex.join(',');
      if (!seen.has(key)) { seen.set(key, vertices.length); vertices.push(vertex); }
      indices.push(seen.get(key));
    }
  }
  return { name: 'courtyardBollardBands', vertices, indices };
}

export function facadeLightingData(world, zones) {
  const panes = [], fixtures = [], windows = [], surfaces = [], spills = [], routines = {};
  for (const group of world.object.children) {
    const isHusL = !!group.userData.neighborOpenings;
    if ((!isHusL && !group.userData.siteNeighborOpenings) || !zones.includes(isHusL ? 'hus-l' : 'kvarteret')) continue;
    for (const name of isHusL ? ['neighborGlass', 'neighborLitGlass', 'neighborEntryGlass'] : ['siteNeighborGlass']) {
      panes.push(...roomPanes(group.getObjectByName(name), isHusL));
    }
    for (const fixture of group.userData.wallLampFixtures) {
      const gallery = fixture.kind === 'gallery';
      const lamp = gallery ? HUS_L.loft.lamp : fixture.kind === 'entrance' ? HUS_L.doorLamp : HUS_L.patioLamp;
      fixtures.push({ ...fixture, position: webToUnrealRounded(fixture.position),
        width: cm(lamp.w - (gallery ? 0.02 : 0.03)), height: cm(lamp.h - (gallery ? 0 : 0.04)) });
    }
    for (const name of isHusL ? ['doorLampWash', 'doorLampPools'] : ['loggiaLampWash', 'loggiaLampPools']) {
      const dl = HUS_L.doorLamp;
      surfaces.push(glowSurface(group.getObjectByName(name), dl.color, name.endsWith('Wash') ? dl.wash.peak : dl.pool.peak));
    }
    if (!isHusL) {
      const source = group.userData.windows, base = windows.length;
      windows.push(...scheduledWindows(source, routines));
      // One draped pool per opening. The web rewrites its vertex colours from this same pane.
      if (group.getObjectByName('windowSpillPools') && !source.spillRanges?.length) {
        throw Error('Missing ground pool ranges on neighbour windows');
      }
      for (const [pane, start, count] of source.spillRanges ?? []) {
        spills.push({ pane: base + pane, ...surfaceGeometry(source.spill, start, count) });
      }
    }
  }
  // #2397: the courtyard bollards' ground pools (courtyard.js, hidden by day and therefore not in the gard GLB). The
  // web fades them with the same night fraction as the wall lamps; bollardLight carries their own thresholds.
  const PL = COURTYARD.bollards.pool;
  if (zones.includes('gard')) {
    const pools = world.object.getObjectByName('courtyard-bollard-pools');
    if (!pools) throw new Error('courtyard-bollard-pools missing from the world');
    surfaces.push(glowSurface(pools, PL.color, PL.peak, 'courtyardBollardPools'));
  }
  // #2430: the bands' colour switch (a strict night threshold with power, no fade or latch), with the gard zone too
  const bandMesh = zones.includes('gard') && world.object.children.find((c) => c.userData.bollardBands)?.userData.bollardBands;
  if (zones.includes('gard') && !bandMesh) throw new Error('courtyard bollardBands missing from the world');
  const bollardBands = bandMesh ? { ...COURTYARD.bollards.band, ...bandSurface(bandMesh) } : undefined;
  const courtyard = zones.includes('gard') && world.object.children.find((c) => c.userData.pergolaBulbs);
  if (zones.includes('gard') && !courtyard) throw new Error('courtyard pergola bulbs missing from the world');
  const pergolaBulbs = courtyard ? pergolaBulbsData(courtyard) : undefined;
  const dl = HUS_L.doorLamp;
  const {glassColor, roughness, metalness, clearcoatRoughness, sky, horizon, ground, groundDark, silhouette,
    reflectionDay, reflectionNight} = NEIGHBOR_OPENINGS;
  const siteGlass = zones.includes('kvarteret') ? {glassColor, roughness, metalness, clearcoatRoughness,
    sky, horizon, ground, groundDark, silhouette, reflectionDay, reflectionNight} : undefined;
  return { panes, fixtures, surfaces, windows, windowSpill: { colour: COURTYARD.windowSpill.color, peak: COURTYARD.windowSpill.peak, pools: spills }, siteGlass, roomLevels: { day: roomLevels(0), night: roomLevels(1), strength: ROOM_MAP.strength },
    facadeGlow: HUS_L.facadeGlow, wallLight: { on: dl.on, off: dl.off, fade: dl.fade, colour: dl.color, washPeak: dl.wash.peak, poolPeak: dl.pool.peak },
    bollardLight: { on: PL.on, off: PL.off, fade: PL.fade, colour: PL.color, peak: PL.peak }, bollardBands, pergolaBulbs,
    schedule: { routines, fade: WINDOW_SCHEDULE.fade, tv: WINDOW_SCHEDULE.tv, glow: ROOM_MAP.glow } };
}
