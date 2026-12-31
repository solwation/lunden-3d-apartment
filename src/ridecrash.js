import { RIDE_CRASH as C } from './config.js';

// Riding into a wall (#3474): the rider is thrown off, falls in the own view's slow motion and in third person, lies there a few
// seconds and gets up, one life shorter. Pure geometry and timing here (no three.js), used by player.js, main.js and ghosts.js.
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
/** The world's (x, z) direction of a heading (the riders' convention: forward = (cos, -sin)). */
export const along = (yaw) => [Math.cos(yaw), -Math.sin(yaw)];

/**
 * The speed straight into what stops the bicycle at (x, z): `open(x, z)` = a wheel's room there. The wall's direction is the smallest turn
 * away from the heading that is open for C.probe m, so grazing along a wall counts little and head-on counts all. 0 when nothing is in front.
 */
export function wallSpeed(speed, x, z, yaw, open) {
  if (!(speed > 0)) return 0;
  const free = (a) => { const [dx, dz] = along(yaw + a); for (let d = C.probe / 3; d <= C.probe + 1e-6; d += C.probe / 3) if (!open(x + dx * d, z + dz * d)) return false; return true; };
  if (free(0)) return 0;
  for (let a = C.fan; a < Math.PI / 2 - 1e-6; a += C.fan) if (free(a) || free(-a)) return speed * Math.sin(a);
  return speed;
}

/**
 * Where the rider ends up: the feet beside the bicycle, the body back from the wall, all of it on free ground. `clear(x, z)` returns the
 * ground's height there or null. → { x, z, y, lie } (lie: the heading from the feet to the head) or null (no room: no fall).
 */
export function landing(x, z, yaw, clear) {
  const [fx, fz] = along(yaw);
  let best = null;
  for (const back of C.land.back) for (const side of C.land.side) for (const s of [1, -1]) {
    const px = x - fx * back + fz * side * s, pz = z - fz * back - fx * side * s, y = clear(px, pz);
    if (y === null || clear((x + px) / 2, (z + pz) / 2) === null) continue;
    for (const turn of C.land.turn) {
      const lie = yaw + Math.PI + turn * s, [dx, dz] = along(lie);
      let long = 0;
      for (const d of C.land.body) { const g = clear(px + dx * d, pz + dz * d); if (g === null || Math.abs(g - y) > C.land.level) break; long = d; }
      if (!best || long > best.long) best = { x: px, z: pz, y, lie, long };
      if (long >= C.land.body[C.land.body.length - 1]) return best;
    }
  }
  return best;
}

/** From the saddle to the ground, `age` s into the fall: 0 … 1 along the ground and the metres above it. */
export const flight = (age, out = { k: 0, up: 0 }) => { const t = clamp(age / C.fall, 0, 1); out.k = 1 - (1 - t) ** 2; out.up = C.hop * Math.sin(Math.PI * Math.min(1, t * 1.15)); if (out.up < 0) out.up = 0; return out; };

/**
 * The figure's pose `age` s after the crash, `up` s after it began to rise (negative: not yet): the fields of avatarknock.js knockPose, or null when
 * it stands again. dir: the figure's frame [x left, z forward], the way the head goes.
 */
export function crashPose(age, up, dir, out = { crouch: 0, lean: 0, head: 0, tilt: 0, axis: [0, 0], lift: 0 }) {
  if (!(age >= 0) || up >= C.rise) return null;
  const down = clamp(age / C.fall, 0, 1), rise = up > 0 ? smooth(up / C.rise) : 0, n = Math.hypot(dir[0], dir[1]) || 1;
  const tilt = C.topple * down * down * (3 - 2 * down) * (1 - smooth(rise * 1.5));
  out.crouch = Math.max(0.35 * Math.sin(Math.PI * down), up > 0 ? Math.sin(Math.PI * rise) * 0.95 : 0);
  out.lean = up > 0 ? -0.3 * Math.sin(Math.PI * rise) : 0; out.head = 0.25 * down * (1 - rise);
  out.tilt = tilt; out.axis[0] = dir[1] / n; out.axis[1] = -dir[0] / n; out.lift = C.lift * Math.sin(Math.min(tilt, Math.PI / 2));
  return out;
}

/** The own crash's clock: the fall at C.slow of its speed (not with reduced motion), then lying, then rising. */
export class CrashClock {
  constructor({ calm = false } = {}) { this.calm = calm; this.age = 0; this.up = -1; this.real = 0; }
  get lying() { return this.age >= C.fall && this.up < 0; }
  get done() { return this.up >= C.rise; }
  /** `hold`: stay down (the last life is gone: the ordinary blackout follows). */
  update(dt, hold = false) {
    dt = clamp(Number.isFinite(dt) ? dt : 0, 0, 0.1); this.real += dt;
    if (this.up >= 0) this.up += dt; else this.age += dt * (!this.calm && this.age < C.fall ? C.slow : 1);
    if (this.up < 0 && !hold && this.age >= C.fall + C.lie) this.up = 0;
    return this;
  }
}

/** The camera's place round the fallen rider: the first of a fan of directions with the longest free sight. `open(x, z)` as above. */
export function crashView(x, z, yaw, open) {
  let best = null;
  for (const a of C.view.fan) {
    const [dx, dz] = along(yaw + a); let d = 0;
    for (let t = 0.3; t <= C.view.back + 1e-6; t += 0.3) { if (!open(x + dx * t, z + dz * t)) break; d = t; }
    if (!best || d > best.d + 0.25) best = { x: x + dx * Math.max(0.6, d - 0.2), z: z + dz * Math.max(0.6, d - 0.2), d };
  }
  return best;
}
