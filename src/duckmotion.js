// #2126: pure, seeded mallard behaviour on top of DuckBrain (duckfigure.js turns it into poses): dabbling
// and preening/shaking while resting, a short wing-beating take-off when the player rushes
// at a duck, and the strength/shape of a faint V wake. No THREE, no network state: every bird derives its own
// sequence from its seed, so nothing new is synced. Food lures, eating, kisses and rewards keep precedence.
import { DUCK_MOTION as M } from './config.js';
export { M as DUCK_MOTION };

export class DuckActivity {
  constructor(seed = 1) {
    this.seed = Math.abs(Math.floor(seed)) % 2147483646 + 1;
    Object.assign(this, { kind: null, t: 0, dur: 0, side: 1, cool: 0, wake: 0, time: 0 });
    this.next = M.every[0] * this.random() + M.every[1] * this.random();
  }
  random() { this.seed = this.seed * 48271 % 2147483647; return this.seed / 2147483647; }
  /** Resting behaviours keep the brain in place (DuckBrain `hold`); a take-off does not. */
  get holding() { return this.kind === 'dabble' || this.kind === 'preen' || this.kind === 'shake'; }
  get airborne() { return this.kind === 'takeoff'; }
  start(kind) { const d = M.dur[kind]; Object.assign(this, { kind, t: 0, dur: d[0] + this.random() * d[1], side: this.random() < .5 ? -1 : 1 }); }
  stop() { this.kind = null; this.t = 0; }
  /** Advance one bird; `disturbed`: the caller saw the player rush at it; `asleep`: its brain is paused by distance. Returns the current kind (or null). */
  update(dt, b, { disturbed = false, asleep = false } = {}) {
    dt = Math.min(Math.max(dt, 0), .1); this.time += dt; this.cool = Math.max(0, this.cool - dt);
    const busy = !!(b.kissing || b.eating > 0 || b.lured || b.roosting);
    if (this.kind) { this.t += dt; if (this.t >= this.dur || b.kissing || (busy && this.kind !== 'takeoff') || (this.kind === 'dabble' && !b.swimming)) this.stop(); }
    if (!this.kind && !busy) {
      if (disturbed && this.cool <= 0) { this.start('takeoff'); this.cool = M.takeoff.cooldown; }
      else if ((this.next -= dt) <= 0) {
        this.next = M.every[0] + this.random() * M.every[1];
        const kinds = Object.keys(M.weights).filter(k => k !== 'dabble' || b.swimming), total = kinds.reduce((s, k) => s + M.weights[k], 0);
        let r = this.random() * total; this.start(kinds.find(k => (r -= M.weights[k]) < 0) ?? kinds[kinds.length - 1]);
      }
    }
    b.hold = this.holding;
    // The wake follows actual swimming motion only: still, ashore, kissing-paused or airborne birds leave none.
    const target = b.swimming && b.moving && !asleep && !this.airborne ? 1 : 0;
    this.wake += (target - this.wake) * Math.min(1, dt * M.wake.ease);
    if (!target && this.wake < 2e-3) this.wake = 0;
    return this.kind;
  }
}

/**
 * V-wake ribbon vertices for one bird in world space, written to `pos` (xyz) / `alpha` from `offset` vertices on.
 * Two arms trail the breast at the Kelvin half-angle; each arm is `segments` quads whose alpha fades with distance,
 * carries slow travelling ripples and drops to zero where `water(x, z)` says the arm has reached the bank.
 */
export function wakeVertices(b, strength, y, water, pos, alpha, offset = 0) {
  const W = M.wake, n = W.segments, sy = Math.sin(b.yaw), cy = Math.cos(b.yaw), tan = Math.tan(W.angle);
  let v = offset;
  for (const side of [-1, 1]) {
    for (let i = 0; i <= n; i++) {
      const u = i / n, back = W.apex - u * (W.length + W.apex), lateral = side * u * W.length * tan, half = (W.width[0] + (W.width[1] - W.width[0]) * u) / 2;
      const cx = b.x + sy * back + cy * lateral, cz = b.z + cy * back - sy * lateral;
      const wet = water(cx, cz), ripple = .65 + .35 * Math.sin(b.phase - u * W.ripple);
      const a = wet ? strength * W.alpha * Math.pow(1 - u, 1.3) * Math.min(1, u * 6 + .2) * ripple : 0;
      for (const edge of [-1, 1]) {
        // Ribbon edges are perpendicular to the arm (arm direction = back + lateral spread).
        const ex = edge * half * (cy + sy * side * tan), ez = edge * half * (-sy + cy * side * tan), len = Math.hypot(1, tan);
        pos[v * 3] = cx + ex / len; pos[v * 3 + 1] = y; pos[v * 3 + 2] = cz + ez / len; alpha[v] = a; v++;
      }
    }
  }
  return v;
}
export const wakeVertexCount = () => 2 * (M.wake.segments + 1) * 2;
