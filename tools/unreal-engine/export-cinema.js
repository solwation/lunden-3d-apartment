import { PLAYROOM as room } from '../../src/config.js';
import { webRotationYToUnrealYaw, webToUnrealRounded as unreal } from './coordinates.mjs';

// #2677: the BIO's physical screen (src/playroomdevices.js `tv`), its six film poster faces (src/cinemaposters.js placement)
// and the salon's floor box, in Unreal centimetres. The film choice itself goes through the launcher's CinemaBridge to the
// Worker's GET /cinema/posters and GET /youtube-search, as the web does (src/main.js); shared playback is #2678's.

/** The cinema dialog's suggestion buttons (index.html #cinema-player `data-query`), in the web's order; tools/unreal-engine/tests/cinema-export.test.mjs
 *  checks them against index.html. */
export const CINEMA_SUGGESTIONS = [
  { label: 'Kortfilmer', query: 'animerad kortfilm' },
  { label: 'Natur & djur', query: 'natur djur dokumentär' },
  { label: 'Rymden', query: 'rymden dokumentär' },
  { label: 'Spel', query: 'gaming highlights' },
];

export function cinemaMeasurements() {
  const F = room.furniture, tv = F.tv, C = room.clubhouse, P = room.cinemaPosters;
  const at = (x, y, z) => unreal([room.x + x, y, room.z + z]);
  const north = -room.d / 2, south = C.front - C.wall / 2, east = -C.side - C.wall / 2, west = -room.w / 2;
  const canvas = [room.devices.canvas[0], Math.round(room.devices.canvas[0] * tv.h / tv.w)];
  // the poster faces sit `depth + 3 mm` out from their wall, facing into the BIO (CinemaPosters constructor)
  const out = P.depth + .003;
  const posters = P.spots.map((spot) => {
    const p = spot.wall === 'north' ? { x: spot.at, z: north, n: [0, 1], yaw: 0 }
      : spot.wall === 'south' ? { x: spot.at, z: south, n: [0, -1], yaw: Math.PI } : { x: east, z: spot.at, n: [-1, 0], yaw: -Math.PI / 2 };
    return { centre: at(p.x + p.n[0] * out, P.y, p.z + p.n[1] * out), yaw: webRotationYToUnrealYaw(p.yaw), wall: spot.wall };
  });
  const [lo, hi] = [at(west, 0, north), at(east, room.ceiling, south)];
  return {
    version: 1,
    // the web's plane: x = tv.x + 8 cm (in front of the exported screen box), rotation.y = π/2 (it faces east, into the salon)
    screen: { centre: at(tv.x + .08, tv.y + tv.h / 2, F.cinema.screen.z), yaw: webRotationYToUnrealYaw(Math.PI / 2),
      sizeCm: [Math.round(tv.w * 1000) / 10, Math.round(tv.h * 1000) / 10] },
    canvas,
    posters,
    posterSizeCm: [P.w * 100, P.h * 100],
    posterCell: P.cell,
    room: { min: lo.map((v, i) => Math.min(v, hi[i])), max: lo.map((v, i) => Math.max(v, hi[i])) },
    search: { minChars: 2, maxChars: 80, results: 8, suggestions: CINEMA_SUGGESTIONS, defaultQuery: 'animerad kortfilm' },
    source: 'src/playroomdevices.js tv screen and drawIdle; src/cinemaposters.js placement/draw; src/cinemaplayer.js search/choose; index.html #cinema-player',
  };
}
