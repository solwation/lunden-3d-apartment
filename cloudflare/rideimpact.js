// #3594: both participants opt in on ordinary state packets. The client never
// chooses a victim. Only the room can pair two sockets and take their lives.
import { BICYCLE, SCOOTER, RIDE_CRASH, RIDE_IMPACT as C } from '../src/config.js';

export function onRoad(state, rc) {
  return (rc === 1 || rc === 2) && state.cr == null && !state.pose && !state.gx && !state.am && state.jp !== 2;
}

// At 5 Hz even a normal scooter can pass a player between two snapshots.
// Sweep the front of the vehicle along the measured segment. Use the actual
// height there, so riders on a bridge cannot hit someone underneath.
export function ridePath(a, s, rc, now) {
  const prev = a.s, dt = now - a.roadAt, scooter = s.sc != null;
  if (rc !== 2 || !prev || !(dt > 0 && dt <= C.intervalMs) || a.impactUntil > now ||
      (scooter ? prev.sc == null : s.bk == null || prev.bk == null)) return null;
  const [x,y,z] = prev.p, dx = s.p[0] - x, dz = s.p[2] - z, dy = s.p[1] - y;
  const length = Math.hypot(dx,dz), heading = s.sc ?? s.bk;
  const limit = scooter ? SCOOTER.tuned.motion.maxSpeed : BICYCLE.motion.maxSpeed;
  if (length < Math.max(C.minTravel, RIDE_CRASH.speed * (dt - C.jitterMs) / 1000) || length > limit * (dt + C.jitterMs) / 1000 ||
      -dx * Math.sin(heading) - dz * Math.cos(heading) < C.forward * length) return null;
  return { x, y, z, dx, dy, dz, length, yaw: Math.atan2(-dz,dx) };
}

export function contact(path, other, now) {
  if (!other?.s || other.roadAt == null || other.impactUntil > now) return Infinity;
  const { x, y, z, dx, dy, dz, length } = path, [px,py,pz] = other.s.p;
  const along = ((px-x)*dx + (pz-z)*dz) / length;
  if (along <= 0 || along > length + BICYCLE.front + C.radius) return Infinity;
  const side = Math.abs((px-x)*dz - (pz-z)*dx) / length;
  if (Math.hypot(side, Math.max(0,along-length-BICYCLE.front)) > C.radius) return Infinity;
  const height = y + dy * Math.min(1,along / length);
  return Math.abs(py-height) <= C.height ? along : Infinity;
}
