import { FURNITURE } from './config.js';

// #493: the old single root could move every poster in Sovrum 4 off its wall.
// New per-art ids deliberately cannot collide with that old group id.
export const LEGACY_POSTER_GROUP = 'f-kposters-1-0-0-0-0';
export function migratePosterLayout(state) {
  if (!state?.pieces || !Object.hasOwn(state.pieces, LEGACY_POSTER_GROUP)) return state;
  const pieces = { ...state.pieces };
  delete pieces[LEGACY_POSTER_GROUP];
  return { ...state, revision: state.revision + 1, pieces,
    migrations: { ...state.migrations, individualPosters: 1 } };
}

// #692: the former Verona L sofa had one saved pose. Carry that rigid transform to all three
// new movable roots once, then retire the old id. Keeping the new ids from FURNITURE here lets
// both the client cache and the shared-layout endpoint perform exactly the same migration.
export function migrateVeronaLayout(state) {
  const oldId = Object.keys(state?.pieces ?? {}).find((id) => id.startsWith('f-veronasofa-0-4.29-13.09-'));
  if (!oldId || state.migrations?.veronaModules) return state;
  const parts = FURNITURE.filter((item) => item.type === 'veronasofa' && item.part);
  if (parts.length !== 3) return state;
  const ids = parts.map((item) => `f-veronasofa-${item.level}-${item.x}-${item.z}-0-0`);
  const pieces = { ...state.pieces }, old = pieces[oldId];
  delete pieces[oldId];
  if (!ids.some((id) => Object.hasOwn(pieces, id))) {
    const oldPos = [4.29, 0, 13.09], oldYaw = Math.PI;
    const pos = Array.isArray(old?.pos) && old.pos.length === 3 ? old.pos : oldPos;
    const q = Array.isArray(old?.quat) && old.quat.length === 4 ? old.quat : [0, 1, 0, 0];
    const savedYaw = Math.atan2(2 * (q[3] * q[1] + q[0] * q[2]), 1 - 2 * (q[1] ** 2 + q[0] ** 2));
    const turn = savedYaw - oldYaw;
    const moved = Math.hypot(pos[0] - oldPos[0], pos[1] - oldPos[1], pos[2] - oldPos[2]) > 0.001 || Math.abs(turn) > 0.001;
    if (moved) {
      const c = Math.cos(turn), s = Math.sin(turn);
      parts.forEach((item, i) => {
        const dx = item.x - oldPos[0], dz = item.z - oldPos[2];
        const x = pos[0] + c * dx + s * dz, z = pos[2] - s * dx + c * dz;
        const yaw = (item.rot ?? 0) * Math.PI / 180 + Math.PI + turn;
        pieces[ids[i]] = { pos: [x, pos[1] + (item.y ?? 0), z], quat: [0, Math.sin(yaw / 2), 0, Math.cos(yaw / 2)], revision: state.revision + 1 };
      });
    }
  }
  return { ...state, revision: state.revision + 1, pieces,
    migrations: { ...state.migrations, veronaModules: 1 } };
}

// #3523 (the user): the daybed stands along Livia's west wall, where its pillow end points at the door. Lay the pillow at the
// window once; a daybed that stands anywhere else, or whose pillow end somebody chose, is left alone.
export function migrateDaybedHead(state) {
  if (!state?.pieces || state.migrations?.daybedHead) return state;
  const id = Object.keys(state.pieces).find((key) => key.startsWith('f-daybed-')), at = state.pieces[id];
  if (!at || at.stored || state.materials?.[id]?.variant || !Array.isArray(at.pos) || !Array.isArray(at.quat)) return state;
  const [x, y, z] = at.pos, turn = 2 * Math.atan2(at.quat[1], at.quat[3]);
  if (!(x > 0.2 && x < 1.2 && y > 3 && y < 3.6 && z > 1 && z < 3.3 && Math.cos(turn - Math.PI / 2) > 0.99)) return state;
  const revision = state.revision + 1;
  return { ...state, revision, materials: { ...state.materials, [id]: { ...state.materials?.[id], variant: { choice: 'left', revision } } },
    migrations: { ...state.migrations, daybedHead: 1 } };
}

// #3524 (the user): KULLEN is the bedside table between Livia's daybed and the window wall. The gap there is 20 cm, so the daybed,
// the MALM at its foot and the plant on it move 17 cm towards the door, once, and only from exactly where they stood.
const KULLEN = FURNITURE.find((item) => item.type === 'kullen'), SHIFT = 0.17;
export const KULLEN_ID = `f-kullen-${KULLEN.level}-${KULLEN.x}-${KULLEN.z}-0-0`;
export const KULLEN_PLACE = { pos: [0.202 + 0.004 + KULLEN.d / 2, 3.25, 0.65], quat: [0, Math.SQRT1_2, 0, Math.SQRT1_2] }; // the back to the west wall, the drawers to the room
export function migrateKullen(state) {
  if (!state?.pieces || state.migrations?.kullen || state.pieces[KULLEN_ID]) return state;
  const from = { 'f-daybed-': [0.7, 1.7, Math.PI / 2], 'f-malm-1-0.7-': [0.7, 3, 0], 'f-pot-malm-1-0': [0.46, 2.96] }, pieces = { ...state.pieces }, revision = state.revision + 1;
  for (const [prefix, [x, z, yaw]] of Object.entries(from)) {
    const id = Object.keys(pieces).find((key) => key.startsWith(prefix)), at = pieces[id];
    const there = at && !at.stored && Array.isArray(at.pos) && Array.isArray(at.quat) && at.pos[1] > 3 && at.pos[1] < 5 && Math.hypot(at.pos[0] - x, at.pos[2] - z) < 0.02
      && (yaw === undefined || Math.cos(2 * Math.atan2(at.quat[1], at.quat[3]) - yaw) > 0.999);
    if (there) pieces[id] = { ...at, pos: [at.pos[0], at.pos[1], at.pos[2] + SHIFT], revision };
    else if (yaw !== undefined) return state; // another arrangement: the chest waits at its first place
  }
  pieces[KULLEN_ID] = { ...structuredClone(KULLEN_PLACE), revision };
  return { ...state, revision, pieces, migrations: { ...state.migrations, kullen: 1 } };
}

// #3531: aimed at the wall, Livia's TV was put on the floor behind it, in Sovrum 1, where nobody finds it. It goes back to its own
// wall once; moved by somebody since, it is left alone.
const LIVIA_TV = FURNITURE.find((item) => item.type === 'tv' && item.mediaId === 'bedroom3');
export function migrateLostTv(state) {
  if (!state?.pieces || state.migrations?.lostTv) return state;
  const id = Object.keys(state.pieces).find((key) => key.startsWith(`f-tv-1-${LIVIA_TV.x}-${LIVIA_TV.z}-`)), at = state.pieces[id];
  if (!at || at.stored || !Array.isArray(at.pos) || Math.hypot(at.pos[0] - 4.4, at.pos[1] - 3.485, at.pos[2] - 2.7) > 0.02) return state;
  const revision = state.revision + 1;
  return { ...state, revision, pieces: { ...state.pieces, [id]: { pos: [LIVIA_TV.x, 3.25 + LIVIA_TV.y, LIVIA_TV.z], quat: [0, -Math.SQRT1_2, 0, Math.SQRT1_2], revision } },
    migrations: { ...state.migrations, lostTv: 1 } };
}

/** Every one-time change of a saved layout, the same in the client's cache and the shared-layout endpoint. */
export const migrateLayout = (state) => migrateLostTv(migrateKullen(migrateDaybedHead(migrateVeronaLayout(migratePosterLayout(state)))));
