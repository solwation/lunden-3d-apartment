import { AVATAR_KNOCK, DEATH as D } from './config.js';
import { knockPose } from './avatarknock.js';
import { along } from './ridecrash.js';

// Dying (#3476): the figure collapses where it stands (avatarknock.js knockPose, the fall that the others see) and the camera goes one turn
// round it before the picture goes black (fall.js). Pure geometry and timing here (no three.js), used by main.js and ghosts.js.
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }, mix = (k, a, b) => a + (b - a) * k;
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), TAU = Math.PI * 2, N = 48;

/** The age (s) at which a dead figure is held: lying. */
export const DEAD_AGE = AVATAR_KNOCK.sink + AVATAR_KNOCK.fall;

/** The collapse that others see (knockPose), but the knees let go on the way over: it ends stretched out on the ground and stays there. */
export function deadPose(age, dir, out) {
  const pose = knockPose(clamp(age, 0, DEAD_AGE), dir, out), limp = 1 - smooth((age - AVATAR_KNOCK.sink) / AVATAR_KNOCK.fall) * D.limp;
  pose.crouch *= limp; pose.lean *= limp; pose.head *= limp;
  return pose;
}

/** The heading (along()) the body falls along from (x, z): `yaw` or the smallest turn from it with room for the whole body. `open(x, z)`. */
export function fallHeading(x, z, yaw, open) {
  let best = null;
  for (const turn of D.turns) {
    const [dx, dz] = along(yaw + turn); let long = 0;
    for (const d of D.body) { if (!open(x + dx * d, z + dz * d)) break; long = d; }
    if (!best || long > best.long) best = { yaw: yaw + turn, long };
    if (long >= D.body[D.body.length - 1]) break;
  }
  return best.yaw;
}

/**
 * How far out the camera may go in each of N directions round (x, z): the free way from over the body, then smoothed over the neighbours so
 * that the camera glides in before a wall and never past it. `open(x, y, z)`: may the camera be there?
 */
export function orbitReach(x, y, z, open) {
  const free = [], half = D.soft;
  for (let i = 0; i < N; i++) {
    const [dx, dz] = along(i / N * TAU); let d = D.near;
    for (let t = D.near; t <= D.back + 1e-6; t += D.step) { if (!open(x + dx * t, y + mix(t / D.back, D.look, D.up), z + dz * t)) break; d = t; }
    free.push(d);
  }
  const least = free.map((_, i) => { let v = Infinity; for (let k = -half; k <= half; k++) v = Math.min(v, free[(i + k + N) % N]); return v; });
  return least.map((_, i) => { let sum = 0; for (let k = -half; k <= half; k++) sum += least[(i + k + N) % N]; return sum / (2 * half + 1); });
}

export class DeathScene {
  /**
   * Feet at { x, y, z }, `ground` under them (a flyer drops there first), the body along `lie`, the camera from `eye` { x, y, z, yaw, pitch }.
   * `calm` (reduced motion): no turn, one still picture. `lying`: the body is down already (thrown off a bicycle).
   */
  constructor({ at, ground = at.y, lie, eye, open, calm = false, lying = false }) {
    Object.assign(this, { x: at.x, z: at.z, y0: at.y, ground: Math.min(ground, at.y), lie, eye: { ...eye }, calm, t: 0, y: at.y });
    this.drop = Math.min(D.drop, Math.sqrt(2 * (this.y0 - this.ground) / 9.8)); // s down to the ground
    this.age = lying ? DEAD_AGE : -this.drop;
    const [dx, dz] = along(lie); this.cx = this.x + dx * D.middle; this.cz = this.z + dz * D.middle;
    this.reach = orbitReach(this.cx, this.ground, this.cz, open);
    // out backwards from the eye, or on from where the crash's camera stands
    const ex = eye.x - this.cx, ez = eye.z - this.cz;
    this.from = lying && Math.hypot(ex, ez) > 1 ? Math.atan2(-ez, ex) : Math.atan2(-Math.cos(eye.yaw), Math.sin(eye.yaw));
    this.cam = { x: eye.x, y: eye.y, z: eye.z, yaw: eye.yaw, pitch: eye.pitch };
  }
  /** Seconds until the picture begins to go black. */
  get lead() { return this.drop + (this.calm ? D.still : D.wait + D.turn); }
  /** The knockPose's age: it stays down. */
  get pose() { return clamp(this.age, 0, DEAD_AGE); }

  update(dt) {
    dt = clamp(Number.isFinite(dt) ? dt : 0, 0, 0.1); this.t += dt; this.age += dt;
    const f = this.drop ? clamp(this.t / this.drop, 0, 1) : 1; this.y = mix(f * f, this.y0, this.ground);
    const a = this.from + (this.calm ? 0 : TAU * smooth((this.t - this.drop - D.wait) / D.turn)), u = ((a / TAU % 1 + 1) % 1) * N, i = Math.floor(u) % N;
    const r = mix(u - Math.floor(u), this.reach[i], this.reach[(i + 1) % N]), [dx, dz] = along(a), k = this.calm ? 1 : smooth(this.t / D.ease), e = this.eye, c = this.cam;
    const x = this.cx + dx * r, y = this.y + mix(r / D.back, D.look, D.up) + (D.back - r) * D.over, z = this.cz + dz * r, look = this.y + D.look;
    c.x = mix(k, e.x, x); c.y = mix(k, e.y, y); c.z = mix(k, e.z, z);
    c.yaw = e.yaw + wrap(Math.atan2(x - this.cx, z - this.cz) - e.yaw) * k; c.pitch = mix(k, e.pitch, Math.atan2(look - y, r));
    return this;
  }
}
