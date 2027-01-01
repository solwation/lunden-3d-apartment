// #3095 / #2580: step(0) updates the switch but cannot finish a previous shot's fade.
// Settle only the fence strings before Lights.update selects the point-light slots.
import { PATIO } from '../../src/config.js';
import { updateParasols, updateStringLights } from '../../src/patio.js';

export function settlePatioStrings(patio, mode, daylight) {
  const sl = patio.strings;
  if (!sl) return;
  sl.forced = mode === 'all';
  sl.on = sl.forced; // Start a dusk reading with the same hysteresis state as a fresh scene.
  updateStringLights(sl, mode === 'none' ? 1 : daylight, PATIO.stringLights.fade, patio.supply);
}

// #3096 / #2766: like CaptureParasol.snap, take a fresh automatic reading after
// weather has updated, before drawing shadows. No elapsed time or manual override.
export function settlePatioParasol(patio, day) {
  if (patio.saveState()) throw Error('Automatic capture requires no manual parasol override');
  const before = patio.state.parasols;
  updateParasols(day, 0, true);
  return {sunHeight: day.sunDir.y, overcast: day.overcast, before, open: patio.state.parasols};
}
