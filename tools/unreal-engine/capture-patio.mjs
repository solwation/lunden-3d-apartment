// #3095 / #2580: step(0) updates the switch but cannot finish a previous shot's fade.
// Settle only the fence strings before Lights.update selects the point-light slots.
import { PATIO } from '../../src/config.js';
import { updateStringLights } from '../../src/patio.js';

export function settlePatioStrings(patio, mode, daylight) {
  const sl = patio.strings;
  if (!sl) return;
  sl.forced = mode === 'all';
  sl.on = sl.forced; // Start a dusk reading with the same hysteresis state as a fresh scene.
  updateStringLights(sl, mode === 'none' ? 1 : daylight, PATIO.stringLights.fade, patio.supply);
}
