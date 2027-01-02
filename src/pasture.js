// #3598. Foundry owns the length and cuts. The paddock owns the clock, old saves
// (#1342) and the room's six-bit cells (#1644). No change to the grid or wire size.
import { grassLength } from './realism-foundry-3d/grass-length.js';
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

export function pasture(x0, z0, W, H, cell) {
  const map = grassLength({ x0, z0, x1: x0 + W * cell, z1: z0 + H * cell, cell });
  const { bytes } = map;
  // A byte takes almost 17 minutes to grow. Preserve shorter visits across reloads.
  let fraction = 0;
  function grow(amount) {
    const total = fraction + Math.min(1, amount) * 255;
    const steps = Math.floor(total);
    fraction = total - steps;
    if (steps) map.grow(steps / 255);
  }
  function load(data, now, regrow) {
    if (!data || data.W !== W || data.H !== H || !Number.isFinite(data.t) || typeof data.v !== 'string') return false;
    let bin;
    try { bin = atob(data.v); } catch { return false; }
    if (bin.length !== bytes.length) return false;
    map.load(Uint8Array.from(bin, c => c.charCodeAt(0)));
    fraction = Number.isFinite(data.f) && data.f >= 0 && data.f < 1 ? data.f : 0;
    grow(Math.max(0, now - data.t) / 1000 * regrow);
    return true;
  }
  function save(now) {
    let bin = '';
    for (const byte of bytes) bin += String.fromCharCode(byte);
    return { W, H, t: now, v: btoa(bin), f: fraction };
  }
  function message() {
    let v = '';
    for (const byte of bytes) v += B64[Math.round(byte * 63 / 255)];
    return { t: 'pkg', W, H, v };
  }
  function receive(m) {
    if (m.W !== W || m.H !== H || typeof m.v !== 'string' || m.v.length !== bytes.length) return false;
    const next = new Uint8Array(bytes.length);
    for (let i = 0; i < next.length; i++) {
      const n = B64.indexOf(m.v[i]);
      if (n < 0) return false;
      next[i] = Math.round(n * 255 / 63);
    }
    map.load(next);
    fraction = 0;
    return true;
  }
  return { map, grow, load, save, message, receive };
}
