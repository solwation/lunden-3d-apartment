// #2481: IndoorHalos carries the actual lamp objects even when export lowMemory skips its draw.
import * as THREE from 'three';
import { LIGHTING, WINDOW_LIGHT } from '../../src/config.js';

const FIRST_ROOMS = [{ room: 'Sovrum 4', level: 1 }];

export function indoorHaloRows(halos, lampRows) {
  if (!halos?.entries?.length) throw Error('Missing actual L1007 IndoorHalos sources');
  const anchors = [];
  for (const { room, level } of FIRST_ROOMS) {
    const matches = halos.entries.filter(({ lamp }) => {
      const row = lampRows.get(lamp);
      return row?.kind === 'room' && row.room === room && row.level === level;
    });
    if (matches.length !== 1) throw Error(`Expected one indoor halo anchor for ${room} on floor ${level}`);
    const lamp = matches[0].lamp, row = lampRows.get(lamp);
    if (!row.id || typeof lamp.color !== 'number') throw Error('Missing stable indoor halo ID or source tint');
    anchors.push({ lamp: row.id, center: row.position.unreal, colour: new THREE.Color(lamp.color).toArray() });
  }
  const { size, toward, minPx, above, peak, day, exposureMin } = LIGHTING.halo;
  const { overcast, clear } = LIGHTING.sky;
  return {
    anchors,
    profile: {
      radius: 100 * size, toward: 100 * toward, minPx, above, peak, day: [...day], exposureMin,
      exposureOvercast: overcast.exposure, exposureClear: clear.exposure, windowExposure: WINDOW_LIGHT.exposure,
    },
    source: 'src/lights.js Lights.halos, src/indoorhalo.js IndoorHalos, src/lamphalo.js and src/groundglow.js',
  };
}
