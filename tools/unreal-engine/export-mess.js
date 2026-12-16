// #2900: crumbs, dust and the stick vacuum for Unreal (src/mess.js, src/vacuum.js). The vacuum's model is a loose carry thing
// of the l1007 zone (built by `exportVacuum`, the web's own Vacuum class at its dock); this writes the rows Unreal's
// BP_LundenMess needs: LIFE_MESS (max, merge, size, the dust rule), the vacuum's floor head in the model's own frame and its
// working radius, and the dust candidates. The web throws a bit of dust near a wall of a random room, where the visitor
// could reach (src/mess.js dust: player.js isFree with LIFE_MESS.margin, within LIFE_MESS.dust.wall of a wall segment);
// Unreal has no plan walls or isFree, so the web's own rule is sampled here on a grid and Unreal picks one at random.
import * as THREE from 'three';
import { LIFE_MESS, LEVELS, CLEANING, LIFE } from '../../src/config.js';
import { webToUnrealRounded, roundCm } from './coordinates.mjs';
import { wateringRandom } from './export-watering.js';

export const VACUUM_ID = 'furn_vacuum_l1007';
export const MESS_KINDS = ['crumb', 'dust']; // the order of Unreal's per-kind arrays (smears have no source there yet)
const STEP = 0.2; // m: the dust grid's spacing (our pick: about a spot's width)
const PER_ROOM = 8; // candidates kept per room and level (spread along the room's walls; our pick)
const VACUUM_RADIUS = 0.35; // src/vacuum.js: the floor head takes spots within 0.35 m
export const CLOTH_ID = 'furn_dishcloth'; // #2901: the dishcloth (export-home-things.js, a carry thing)
const CLOTH_RADIUS = 0.35; // src/cloth.js wipe: mess.take within 0.35 m of the point
const CLOTH_MAX_WIPES = 5; // src/cloth.js maxWipes: dirty after five wipes, rinsed clean at the running tap

/** The stick vacuum at its dock (src/vacuum.js Vacuum), on its own seeded random. */
export async function exportVacuum() {
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2900);
  try {
    const { Vacuum } = await import('../../src/vacuum.js');
    return new Vacuum(new THREE.Group(), new THREE.PerspectiveCamera(), null, null);
  } finally {
    Math.random = sceneRandom;
  }
}

function segDist(x, z, [ax, az, bx, bz]) {
  const dx = bx - ax, dz = bz - az, l = dx * dx + dz * dz;
  const t = l ? Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / l)) : 0;
  return Math.hypot(x - ax - t * dx, z - az - t * dz);
}

/** world: the built world (roomAt, levels[l].wallSegments); player: a Player on it (isFree). */
export function messRows(world, player) {
  const D = LIFE_MESS.dust, box = { x0: 0, x1: 5.75, z0: 0, z1: 12.7 }; // src/mess.js the default box (main.js passes none)
  const candidates = [], rooms = [];
  for (const level of [0, 1]) {
    const walls = world.levels[level]?.wallSegments ?? [], byRoom = new Map();
    for (let x = box.x0 + STEP / 2; x < box.x1; x += STEP) {
      for (let z = box.z0 + STEP / 2; z < box.z1; z += STEP) {
        const px = Math.round(x * 1000) / 1000, pz = Math.round(z * 1000) / 1000, room = world.roomAt(level, px, pz);
        if (!room || !player.isFree(px, pz, level, LIFE_MESS.margin)) continue;
        if (!walls.some((sg) => segDist(px, pz, sg) < D.wall)) continue;
        if (!byRoom.has(room)) byRoom.set(room, []);
        byRoom.get(room).push([px, pz]);
      }
    }
    for (const [room, spots] of byRoom) {
      let r = rooms.indexOf(`${level}:${room}`);
      if (r < 0) { rooms.push(`${level}:${room}`); r = rooms.length - 1; }
      const keep = Math.min(PER_ROOM, spots.length);
      for (let i = 0; i < keep; i++) {
        const [x, z] = spots[Math.floor((i + 0.5) * spots.length / keep)];
        candidates.push({ at: webToUnrealRounded([x, LEVELS[level].floor, z]), room: r });
      }
    }
  }
  if (!candidates.length) throw Error('No dust candidates in L1007 (roomAt / isFree / wallSegments changed?)');
  const V = CLEANING.vacuum, swap = ([x, y, z]) => [roundCm(x * 100), roundCm(z * 100), roundCm(y * 100)];
  return {
    kinds: MESS_KINDS, max: MESS_KINDS.map((k) => LIFE_MESS.max[k]), sizeCm: MESS_KINDS.map((k) => roundCm(LIFE_MESS.size[k] * 100)),
    mergeCm: roundCm(LIFE_MESS.merge * 100), per: LIFE_MESS.per,
    dust: { every: D.every, perRoom: D.perRoom, amount: D.amount }, rooms: rooms.map((r) => r.split(':').slice(1).join(':')),
    candidates,
    // src/vacuum.js buildVacuumModel: the floor head 3.5 cm up and 15 cm out of the dock's front (−z), in the model's frame
    vacuum: { id: VACUUM_ID, headCm: swap([0, 0.035, -0.15]), radiusCm: roundCm(VACUUM_RADIUS * 100), capacity: V.dustCapacity },
    // #2901: the dishcloth (src/cloth.js, src/dishes.js rinseCloth / wipeWorktop). `worktops`: main.js life.worktopAt's tops
    // (world.cupSurfaces with userData.worktop, ±1 cm, the top's height ±3 cm): a wipe there is src/tasks.js's
    // resetKitchen.wipe. `taps`: LIFE.wash.taps (dishes.js isWashTap), where the cloth is rinsed.
    cloth: { id: CLOTH_ID, radiusCm: roundCm(CLOTH_RADIUS * 100), maxWipes: CLOTH_MAX_WIPES, taps: LIFE.wash.taps,
      worktops: (world.cupSurfaces ?? []).filter((m) => m.userData.worktop).map((m) => {
        const b = new THREE.Box3().setFromObject(m), y = m.userData.surface;
        return { min: webToUnrealRounded([b.min.x - 0.01, y - 0.03, b.min.z - 0.01]), max: webToUnrealRounded([b.max.x + 0.01, y + 0.03, b.max.z + 0.01]) };
      }),
      texts: { use: 'Torka', dirty: 'Disktrasan är smutsig – skölj den vid kranen först', soiled: 'Disktrasan blev smutsig', rinsed: 'Disktrasan sköljd' } },
    texts: { start: 'Starta', stop: 'Stäng av', full: 'Dammbehållaren är full' },
    source: 'src/mess.js (Mess.add / take / dust / save), src/vacuum.js (Vacuum.update), src/cloth.js (Cloth.wipe / rinse), src/config.js LIFE_MESS, CLEANING.vacuum, LIFE.wash',
  };
}
