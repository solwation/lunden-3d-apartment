// #2686: the outdoor gym at Karpvägen (src/outdoorgym.js, src/gymapparatus.js, src/outdoorgymdecor.js) for Unreal: the
// web builds it in main.js (new OutdoorGym on parkGround), not in buildWorld, so it is built here the same way and its
// group becomes its own zone `utegym`, with walking collision from the gym's own obstacle outlines. Each station that is
// used in one place (räckhäv, bänkpress, step-up, dips, the two sit-up benches) also gets a row: its pick box, its stand
// point after the exercise, the view's yaw and pitch, and the eye along one cycle (sampled by the web's own update at
// effort 0, ¼, ½, ¾ and 1), so Unreal moves the view exactly as the web does. The press's log is its own node with its lift.
// The four course routes (armgång, sidoklättring, balansgång, stubbar) are not ported yet (they walk a route first).
import * as THREE from 'three';
import { HOLD, OUTDOOR_GYM as C, REST } from '../../src/config.js';
import { OutdoorGym } from '../../src/outdoorgym.js';
import { parkGround } from '../../src/surroundings.js';
import { roundCm, webPitchToUnrealPitch, webToUnrealRounded, webYawToUnrealYaw } from './coordinates.mjs';
import { footprintCollision } from './export-parked-vehicles.js';

export const GYM_ZONE = 'utegym';
export const LOG_ID = 'gym-press-log';
const CYCLE = [0, .25, .5, .75, 1];
const deg = (r) => Math.round(r * 180 / Math.PI * 1e6) / 1e6;
const unreal = (v) => webToUnrealRounded([v.x, v.y, v.z]);

function boxOf(object) {
  object.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(object);
  return { x0: b.min.x, y0: b.min.y, z0: b.min.z, x1: b.max.x, y1: b.max.y, z1: b.max.z };
}

/** One station's row: the eye along a cycle from the web's own OutdoorGym.update (effort level = cycle, no decay). */
function stationRow(gym, s) {
  const rest = { active: true, target: s.target, t: 1, scale: 1 };
  gym.update(0, rest);
  const eyes = CYCLE.map((cycle) => {
    gym.effort.level = cycle; gym.effort.peaked = false; gym.effort.cooldown = 0;
    gym.update(1e-12, rest);
    return unreal(s.spot.pos);
  });
  const log = s.stock ? { node: LOG_ID, lift: roundCm(s.spec.lift * 100) } : null;
  gym.update(0, { active: false });
  const pick = s.target.pickable, p = pick.geometry.parameters;
  // the view as Rest.begin turns it (src/rest.js; as export-player.js restData): towards lookPos, lying at REST.lie.startPitch
  const look = s.spot.lookPos, eye = s.origin, dx = look ? look.x - eye.x : 0, dz = look ? look.z - eye.z : 0;
  const startYaw = look ? Math.atan2(-dx, -dz) : s.spot.yaw;
  const startPitch = s.spot.kind === 'lie' ? REST.lie.startPitch : look ? Math.atan2(look.y - eye.y, Math.hypot(dx, dz)) : 0;
  return { id: s.spec.id, label: s.spec.label, name: s.target.name, kind: s.spot.kind,
    pick: { centre: unreal(pick.position), size: [p.width, p.depth, p.height].map((v) => roundCm(v * 100)), yaw: deg(-pick.rotation.y) },
    entry: webToUnrealRounded([s.entry[0], s.entryGround, s.entry[1]]), // the station's approach point on the ground (tests)
    yaw: roundCm(webYawToUnrealYaw(deg(s.spot.yaw))), startYaw: roundCm(webYawToUnrealYaw(deg(startYaw))),
    startPitch: roundCm(webPitchToUnrealPitch(deg(startPitch))), eyes, log };
}

export function exportOutdoorGym(formatVersion, nameMaterial) {
  const scene = new THREE.Group();
  const gym = new OutdoorGym({ scene, ground: parkGround });
  const root = new THREE.Group();
  root.name = GYM_ZONE;
  root.userData = { id: GYM_ZONE, zone: GYM_ZONE, kind: 'zone', formatVersion };
  let triangles = 0;
  const seen = new Set(), named = new Map(); // (one key per material: the wood and steel are shared by several meshes)
  for (const child of [...gym.group.children]) {
    if (!child.isMesh || child.name.endsWith('-pick') || !child.visible) continue; // (the invisible pick boxes, the drinking water)
    const id = seen.has(child.name) ? `${child.name}-${seen.size}` : child.name;
    seen.add(id);
    const materials = (Array.isArray(child.material) ? child.material : [child.material]).map((m, i) => named.get(m) ?? named.set(m, nameMaterial(m, `${id}-${i}${m.vertexColors ? '_vc' : ''}`)).get(m)); // (`_vc`: import_world.py's vertex-colour masters)
    child.material = Array.isArray(child.material) ? materials : materials[0];
    child.name = id;
    // the gravel pad is walked on (it lies 3.5 cm over the park ground); everything else blocks through the outlines below
    // (shared/schema/node-extras.schema.json: noCollision only as true, castShadow only as false; absent = the default)
    child.userData = { id, zone: GYM_ZONE, kind: 'structure', ...(id !== 'gym-gravel' ? { noCollision: true } : {}),
      ...(child.castShadow ? {} : { castShadow: false }), source: 'src/outdoorgym.js#OutdoorGym', materialKeys: materials.map((m) => m.name), box: boxOf(child) };
    root.add(child);
    triangles += (child.geometry.index ? child.geometry.index.count : child.geometry.getAttribute('position').count) / 3;
  }
  // the gym's own walking obstacles (OutdoorGym.polys: posts, benches, the press, the step, the course), as the web's mover
  const blockers = gym.polys.map((poly, i) => {
    const ground = Math.min(...poly.map(([x, z]) => parkGround(x, z)));
    return { id: `utegym-block-${i}`, zone: GYM_ZONE, foot: poly, base: ground - .3, top: ground + 2.4 };
  }).filter((b) => b.foot.length === 4);
  triangles += footprintCollision(root, blockers, 'src/outdoorgym.js#OutdoorGym.polys');
  const stations = gym.stations.filter((s) => !s.route).map((s) => stationRow(gym, s));
  const rows = {
    zone: GYM_ZONE, source: 'src/outdoorgym.js, src/gymapparatus.js, src/gymeffort.js, src/gymefforthud.js; src/config.js OUTDOOR_GYM',
    centre: webToUnrealRounded([C.at[0], parkGround(...C.at), C.at[1]]), reachCm: roundCm(HOLD.reach * 100), // (src/main.js picks a target within the hand's reach)
    stations, notPorted: gym.stations.filter((s) => s.route).map((s) => s.spec.id),
  };
  return { root, triangles, rows };
}
