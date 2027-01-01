// #2148: bicycle riding motion from what every peer already sees: speed, yaw rate and slope. Pure (no three.js): a cadence from
// the speed and an auto-shifting gear, the freewheel when coasting / slowing, lean into a curve, pitch on a slope, standing on a
// steep climb, the fork's steering angle and where the hands sit on the turned handlebar. bikemodel.js turns the model by it.
import { BIKE_RIDE as R, BICYCLE_GRIP as GRIP } from './config.js';

const TAU = Math.PI * 2, G = 9.81;
const fin = (v, d = 0) => (Number.isFinite(v) ? v : d);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ease = (rate, dt) => 1 - Math.exp(-rate * dt);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

export const newBikeRide = () => ({ wheel: 0, crank: 0, crankRate: 0, roll: 0, pitch: 0, steer: 0, stand: 0, accel: 0, yawRate: 0, slope: 0, speed: 0, freewheel: false, ready: false });

/** Wheel revolutions per crank revolution at `speed` m/s (an auto-shifting gear). */
export const gearRatio = (speed) => clamp(R.gear.low + Math.abs(fin(speed)) * R.gear.perSpeed, R.gear.low, R.gear.high);
/** Crank angular speed (rad/s) when pedalling at `speed` m/s. */
export const cadenceRate = (speed) => Math.abs(fin(speed)) / R.wheelRadius / gearRatio(speed);

/**
 * One frame. `speed` m/s (forward positive), `yawRate` rad/s (turning left positive, the camera-yaw convention), `slope` rad (uphill positive).
 * Mutates and returns `s`: wheel / crank angles (rad; both negative going forward, about the bike's z), roll (rad, top toward
 * the right positive, about the bike's forward axis), pitch (nose up positive), steer (rad, left positive, about the vertical), stand (0 … 1).
 */
export function stepBikeRide(s, dt, speed, yawRate, slope) {
  dt = clamp(fin(dt), 0, 0.1);
  speed = clamp(fin(speed), -3, 14); yawRate = clamp(fin(yawRate), -6, 6); slope = clamp(fin(slope), -R.pitchMax, R.pitchMax);
  if (!s.ready) { s.ready = true; s.speed = speed; s.yawRate = yawRate; s.slope = slope; }
  if (dt === 0) return s;
  const accel = (speed - s.speed) / dt;
  s.accel += (clamp(accel, -15, 15) - s.accel) * ease(1 / R.accelTau, dt);
  s.yawRate += (yawRate - s.yawRate) * ease(1 / R.yawTau, dt);
  s.slope += (slope - s.slope) * ease(1 / R.slopeTau, dt);
  s.speed = speed;
  s.wheel = (s.wheel - speed / R.wheelRadius * dt) % TAU;
  s.freewheel = speed < 0.3 || s.accel < -R.freewheelDecel || s.slope < -R.freewheelSlope;
  const want = s.freewheel ? 0 : cadenceRate(speed);
  s.crankRate += (want - s.crankRate) * ease(R.crankEase, dt);
  if (s.crankRate < 0.02 && want === 0) s.crankRate = 0;
  s.crank = (s.crank - s.crankRate * dt) % TAU;
  const v = Math.abs(speed);
  const lean = clamp(Math.atan(v * s.yawRate / G) * R.leanGain, -R.leanMax, R.leanMax);
  s.stand += (smooth(R.stand.from, R.stand.to, s.slope) * (s.freewheel ? 0 : 1) - s.stand) * ease(R.stand.ease, dt);
  const rock = R.stand.rock * s.stand * Math.sin(s.crank);
  s.roll += (-lean + rock - s.roll) * ease(R.leanEase, dt);
  s.pitch += (s.slope - s.pitch) * ease(R.leanEase, dt);
  const steer = clamp(Math.atan(R.wheelbase * s.yawRate / Math.max(1.5, v)), -R.steerMax, R.steerMax);
  s.steer += (steer - s.steer) * ease(R.steerEase, dt);
  return s;
}

/** The hand on `side` (+1 left, -1 right, the figure's frame: x left, z forward) on the grip of a handlebar steered by `steer` rad
 * about the model's leaning steering axis. */
export function bikeGrip(side, steer, out = [0, 0, 0]) {
  const [ax, ay] = R.steerAt, [kx, ky] = R.steerAxis, c = Math.cos(steer), n = Math.sin(steer);
  const x = GRIP.x - ax, y = GRIP.y - ay, z = -side * GRIP.z, l = (kx * x + ky * y) * (1 - c); // (the bike's z is right)
  out[0] = -(z * c + (kx * y - ky * x) * n); out[1] = ay + y * c - kx * z * n + ky * l; out[2] = ax + x * c + ky * z * n + kx * l;
  return out;
}

/** The ankle on `side` (+1 left, -1 right) at the crank angle `crank` rad, in the figure's frame. */
export function bikeFoot(side, crank) {
  const P = R.pedals, a = crank - Math.PI / 2 + (side > 0 ? 0 : Math.PI);
  return [side * P.x, P.y + P.arm * Math.sin(a), P.z + P.arm * Math.cos(a)];
}

/** The rider's seat: the hip [y, z] and torso lean, the standing climb blended in by `stand`. */
export function bikeSeat(stand, hip = [0, 0], base = R.seat) {
  hip[0] = base.hip[0] + (R.stand.hip[0] - base.hip[0]) * stand; hip[1] = base.hip[1] + (R.stand.hip[1] - base.hip[1]) * stand;
  return { hip, lean: base.lean + (R.stand.lean - base.lean) * stand };
}
