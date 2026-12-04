import { CHANGELOG_NOTE } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';

export function changelogNoteMeasurements() {
  const { x, y, z, w, tilt, limit } = CHANGELOG_NOTE;
  return {
    centreCm: webToUnrealRounded([x, y, z]),
    widthCm: w * 100,
    angleDeg: tilt * 180 / Math.PI,
    limit,
  };
}
