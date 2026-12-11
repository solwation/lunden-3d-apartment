import * as THREE from 'three';
import { PLAYROOM as room, REST } from '../../src/config.js';
import { clubhouseSeats } from '../../src/clubhouseseats.js';
import { restTarget } from '../../src/rest.js';
import { networkRestRoot } from './export-player.js';
import { roundCm, webPitchToUnrealPitch, webToUnrealRounded as unreal, webYawToUnrealYaw } from './coordinates.mjs';

const deg = (radians) => radians * 180 / Math.PI;
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const P = (x, y, z) => ({ web: [r4(x), r4(y), r4(z)], unreal: unreal([x, y, z]) });

/** #2676: ordinary use of the clubhouse in Unreal: the disco light (src/playroom.js setDisco/toggleDisco, #1365, #1642)
 *  and the BIO and computer chairs as rest spots (src/clubhouseseats.js through src/rest.js restTarget, the same
 *  formatting as export-player.js spawn.rest). Unreal centimetres and degrees. */
export function clubhouseUseMeasurements() {
  const F = room.furniture, C = room.clubhouse, h = room.ceiling, north = -room.d / 2;
  const at = (x, y, z) => unreal([room.x + x, y, room.z + z]);
  const BILJARD = 1; // PLAYROOM.zones [BIO, BILJARD, SPEL, hall]
  const disco = {
    source: 'src/playroom.js (discoTarget, setDisco, toggleDisco), src/playroomposters.js setDisco, src/config.js PLAYROOM.disco/zones',
    name: 'discolampan', verbs: { on: 'släcka', off: 'tända' }, badges: { on: 'Discolampan är tänd', off: 'Discolampan är släckt' },
    initiallyOn: true,
    // the two pick boxes of the web: the wall switch by the door and the ball itself (centre, half extent)
    picks: [
      { id: 'clubhouse-disco-switch', center: at(F.discoSwitch.x, F.discoSwitch.y, F.discoSwitch.z), extent: [8, 3, 8] },
      { id: 'clubhouse-disco-ball', center: at(F.ball.x, F.ball.y, F.ball.z), extent: Array(3).fill(roundCm(F.ball.r * 150)) },
    ],
    ball: { center: at(F.ball.x, F.ball.y, F.ball.z), offTint: 0.28 },
    // BILJARD's ceiling lamp (export-clubhouse.js ceilingLights at x 0, half way between the north wall and the hall
    // partition) and its diffuser: the zone's lamp and panel terms while the disco is on, relative to the normal ones
    biljardLamp: at(0, h - room.appearance.lampDrop, (north + C.front) / 2),
    lampScale: { on: r4(room.disco.lampDim / room.zones.lamp[BILJARD]), off: 1 },
    panelScale: { on: r4(room.disco.panelDim / room.zones.panel[BILJARD]), off: 1 },
  };
  const seats = [];
  for (const row of clubhouseSeats()) {
    const pick = new THREE.Object3D();
    pick.position.set(room.x + row.x, row.y, room.z + row.z); pick.rotation.y = row.yaw; pick.userData.rest = row.rest;
    const t = restTarget(pick, { x: room.x + row.x, z: room.z + row.z, level: 0 }, 0);
    t.spots.forEach((sp, index) => {
      const look = sp.lookPos, eye = sp.pos, dx = look ? look.x - eye.x : 0, dz = look ? look.z - eye.z : 0;
      const startYaw = look ? Math.atan2(-dx, -dz) : sp.yaw;
      const startPitch = look ? Math.atan2(look.y - eye.y, Math.hypot(dx, dz)) : 0;
      // The web picks a chair by its pick box; Unreal's PickSpot aims at a point and refuses one behind the first hit.
      // The computer chairs' seat-top aim (y D.seat) lies behind their 105 cm back from the aisle, so every clubhouse
      // seat is aimed at its seated eye instead, as spawn.rest does for indoor seats without an aim (*assumption*).
      const aim = eye;
      seats.push({ networkRoot: networkRestRoot(sp), item: `clubhouse:${t.name}`, name: t.name, verb: t.verbText, index, kind: sp.kind,
        eye: P(eye.x, eye.y, eye.z), aim: P(aim.x, aim.y, aim.z), yaw: roundCm(webYawToUnrealYaw(deg(sp.yaw))),
        startYaw: roundCm(webYawToUnrealYaw(deg(startYaw))), startPitch: roundCm(webPitchToUnrealPitch(deg(startPitch))) });
    });
  }
  return { version: 1, source: 'src/clubhouseseats.js, src/rest.js restTarget, src/playroom.js', sitEye: roundCm(REST.sitEye * 100), disco, seats };
}
