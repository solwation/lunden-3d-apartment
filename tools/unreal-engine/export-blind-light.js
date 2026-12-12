// #2751: what Blinds.update (src/blinds.js) needs at runtime in Unreal: the visitor's room daylight cut by its blinds
// and curtains (BLINDS.dim, Curtain.daylightCut, BLINDS.fade) and the white pleated blinds' glow (BLINDS.glow).
// The coverage itself moves at runtime (interaction.windowCoverings[].motion.samples[].cover, the controllers' Cover);
// this is the static part: which covering belongs to which room, its weight, and the room raster player.level/roomAt read.
import * as THREE from 'three';
import { BLINDS, LEVELS, PLAYER } from '../../src/config.js';

const CELL = 0.1; // m per raster cell: twice RoomMap's 5 cm, still inside a door leaf's thickness of RoomMap.at's ±0.1 m search

const linear = (hex) => new THREE.Color().setHex(hex).toArray().map((v) => Math.round(v * 1e6) / 1e6);

/** world: the L1007 world (blinds, roomMaps, size). */
export function blindLight(world) {
  const { list, curtains } = world.blinds ?? {};
  if (!Array.isArray(list) || !Array.isArray(curtains) || !world.roomMaps?.length) throw Error('Blind light requires the L1007 blinds and room maps');
  const rooms = [];
  const roomOf = (b) => {
    if (!b.room) throw Error('Blind light: covering without a room: ' + b.id);
    let i = rooms.findIndex((r) => r.level === b.level && r.room === b.room);
    if (i < 0) i = rooms.push({ level: b.level, room: b.room }) - 1;
    return i;
  };
  const blinds = list.map((b) => ({ id: b.id, covering: 'window-covering-' + b.id, level: b.level, room: roomOf(b),
    dark: b.dark, out: b.out, width: b.x1 - b.x0 }));
  const cloth = curtains.map((c) => ({ id: c.id, covering: 'window-covering-' + c.id, level: c.level, room: roomOf(c),
    daylightCut: c.daylightCut, glass: c.spec.glass[1] - c.spec.glass[0] }));
  // world.roomAt(level, x, z) at each cell centre, as the index of a covering room + 1 (0: no covering room)
  const { x: W, z: D } = world.size, nx = Math.ceil(W / CELL), nz = Math.ceil(D / CELL);
  const raster = world.roomMaps.slice(0, 2).map((map, level) => {
    const cells = new Array(nx * nz).fill(0);
    for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) {
      const name = map.at((i + 0.5) * CELL, (k + 0.5) * CELL);
      cells[k * nx + i] = rooms.findIndex((r) => r.level === level && r.room === name) + 1;
    }
    return cells;
  });
  return {
    source: 'src/blinds.js#Blinds.update, src/config.js#BLINDS, src/curtains.js#Curtain.daylightCut, src/rooms.js#RoomMap.at, src/player.js#level',
    dim: { ...BLINDS.dim }, glow: { ...BLINDS.glow }, fade: BLINDS.fade,
    colors: { day: linear(BLINDS.colors.day), warm: linear(BLINDS.colors.warm) },
    // player.level: feet above floor + levelSwitchHeight is the upper level; the flat's own storeys only (not the roofs)
    floor: LEVELS[0].floor, levelSwitch: PLAYER.levelSwitchHeight, top: LEVELS[1].top,
    rooms, blinds, curtains: cloth,
    raster: { cell: CELL, nx, nz, levels: raster },
  };
}
