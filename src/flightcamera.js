import { JETPACK } from './config.js';

const V = JETPACK.view, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };

/**
 * The camera of the flight (#3475): behind the eye along the look, a little to the right and up, turned so that the cross in the
 * middle of the picture is still on what the eye looks at V.aim m ahead. `t` = how far out it is, 0 (the eye) … 1. The look is the
 * player's: yaw 0 = -z, a positive pitch is up.
 */
export function flightView(eye, yaw, pitch, t = 1, out = {}) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), b = V.back * t, s = V.side * t, u = V.up * t;
  const fx = -sy * cp, fz = -cy * cp;
  out.x = eye.x - fx * b + cy * s + sy * sp * u; out.y = eye.y - sp * b + cp * u; out.z = eye.z - fz * b - sy * s + cy * sp * u;
  const dx = eye.x + fx * V.aim - out.x, dy = eye.y + sp * V.aim - out.y, dz = eye.z + fz * V.aim - out.z;
  out.yaw = yaw + Math.atan2(Math.sin(Math.atan2(-dx, -dz) - yaw), Math.cos(Math.atan2(-dx, -dz) - yaw)); out.pitch = Math.atan2(dy, Math.hypot(dx, dz));
  return out;
}

/** Slides the camera out when a flight begins and back when it ends, and nearer when something is in the way. */
export class FlightCamera {
  /** `open(x, y, z)`: may the camera be there? */
  constructor(open) { Object.assign(this, { open, on: false, k: 0, reach: 1, t: 0, at: {}, saved: null }); }

  /** `flying`: in the air with the jetpack; `height`: m over what is below (a kerb or a low jump is no flight); `calm`: no sliding. */
  update(dt, eye, yaw, pitch, { flying, height, calm = false, off = false }) {
    this.on = !off && flying && (this.on || height > V.from);
    if (off) this.k = 0;
    else if (calm) this.k = this.on ? 1 : 0;
    else this.k = clamp(this.k + (this.on ? dt : -dt) / V.ease, 0, 1);
    if (!this.k) { this.t = 0; this.reach = 1; return; }
    // the free way out from the eye; the camera comes in at once and slides out again
    const n = Math.ceil(V.back / V.step); let free = 0;
    for (let i = 1; i <= n; i++) { const p = flightView(eye, yaw, pitch, i / n, this.at); if (!this.open(p.x, p.y, p.z)) break; free = i / n; }
    this.reach = free < this.reach || calm ? free : Math.min(free, this.reach + dt / V.ease);
    this.t = this.reach * V.back < V.near ? 0 : this.reach * smooth(this.k); // too tight for a picture of oneself: the ordinary view
  }

  /** Is the figure far enough from the camera to be shown whole? */
  get figure() { return !!this.saved && this.t * V.back >= V.near; }

  /** Moves the camera for the drawing alone; aiming, walking and what the others see keep the eye. `restore` puts it back. */
  apply(camera) {
    this.restore(camera);
    if (!this.t) return false;
    const p = camera.position, r = camera.rotation;
    this.saved = [p.x, p.y, p.z, r.x, r.y];
    const v = flightView(p, r.y, r.x, this.t, this.at);
    p.set(v.x, v.y, v.z); r.x = v.pitch; r.y = v.yaw;
    return true;
  }
  restore(camera) {
    if (!this.saved) return;
    const [x, y, z, pitch, yaw] = this.saved; this.saved = null;
    camera.position.set(x, y, z); camera.rotation.x = pitch; camera.rotation.y = yaw;
  }
}
