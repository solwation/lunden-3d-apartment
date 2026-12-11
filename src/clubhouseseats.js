import { PLAYROOM as R, COMPUTER_MEDIA } from './config.js';

// #1365 / #2676: the clubhouse's seats as data: the eight BIO chairs and the computer chairs at the clubhouse's
// stations. Each row is the invisible pick box that Playroom builds (room-relative x, z in metres, y its centre,
// w/h/d its size, yaw its rotation) and the `userData.rest` that src/rest.js restTarget turns into E targets.
// The Unreal export (tools/unreal-engine/export-clubhouse-use.js) reads the same rows.
export function clubhouseSeats() {
  const { seat: S, screen: scr } = R.furniture.cinema, D = COMPUTER_MEDIA.desk, rows = [];
  S.rowX.forEach((x, row) => S.z.forEach((z, i) => rows.push({
    x, z, y: 0.48, w: S.width, h: 0.92, d: S.depth, yaw: -Math.PI / 2,
    rest: { kind: 'sit', name: `biostol ${row * S.z.length + i + 1}`, verb: 'sätta dig i',
      spots: [{ x: 0, y: S.height, z: 0.03, look: [scr.z - z, x - scr.x, scr.bottom + scr.h / 2] }] },
  })));
  for (const s of COMPUTER_MEDIA.stations.filter((st) => st.clubhouse)) rows.push({
    x: s.x - R.x + Math.sin(s.yaw) * D.seatOffset, z: s.z - R.z, y: 0.25, w: D.chair[0], h: 0.5, d: D.chair[2], yaw: s.yaw,
    rest: { kind: 'sit', name: `datorstolen · ${s.name}`, verb: 'sätta dig på',
      spots: [{ x: 0, y: D.seat, z: 0, aim: [0, 0], dir: [0, -1], look: [0, -D.seatOffset, D.monitorY] }] },
  });
  return rows;
}
