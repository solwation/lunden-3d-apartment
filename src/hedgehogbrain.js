import { HEDGEHOGS } from './config.js';
import { catAt, hash01, routePlan } from './outdoorcatroute.js';

// What a hedgehog does (#3572): pure logic, no three.js (src/hedgehogbrain.test.mjs). At night each one walks a round of its own, a
// function of the clock, so that everybody sees it in the same place; people and worms make it leave the round for a while.
// It is shy: somebody who comes walking makes it freeze, then run or curl up. Near somebody who sits still it goes on as usual,
// and it runs up to a worm on the grass and eats it.

const C = HEDGEHOGS;
export const ACTS = ['sniff', 'listen', 'eat'];

/** The distance from a point to a leg of the round. */
function toLeg(px, pz, ax, az, bx, bz) {
  const dx = bx - ax, dz = bz - az, t = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(px - ax - dx * t, pz - az - dz * t);
}

/** A round within `spec.area` that starts and ends at home and keeps clear of `trees` [{ x, z }]. `ok(x, z)`: a hedgehog may be there. */
export function nightRound(spec, id, trees = [], ok = () => true) {
  const { x0, x1, z0, z1 } = spec.area, near = trees.filter((t) => t.x > x0 - 1 && t.x < x1 + 1 && t.z > z0 - 1 && t.z < z1 + 1);
  const clear = (a, b) => {
    if (near.some((t) => toLeg(t.x, t.z, a[0], a[1], b[0], b[1]) < C.margin)) return false;
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.4);
    for (let k = 0; k <= n; k++) if (!ok(a[0] + (b[0] - a[0]) * k / (n || 1), a[1] + (b[1] - a[1]) * k / (n || 1))) return false;
    return true;
  };
  const route = [spec.home];
  for (let k = 1, tries = 0; k < C.stops && tries < 900; tries++) {
    const p = [x0 + hash01(id, k, tries) * (x1 - x0), z0 + hash01(id, tries, k + 50) * (z1 - z0)], from = route[route.length - 1], len = Math.hypot(p[0] - from[0], p[1] - from[1]);
    if (len < C.legs[0] || len > C.legs[1] || !clear(from, p)) continue;
    route.push(p); k++;
  }
  while (route.length > 2 && !clear(route[route.length - 1], spec.home)) route.pop(); // the last leg leads home
  const rest = route.map((_, i) => C.rest[0] + hash01(id, i, 7) * (C.rest[1] - C.rest[0]));
  return routePlan(route, rest, C.pace);
}

/** How near somebody may come: `p` = { speed, still (s), low (sits or crouches) }. */
export function shyOf(p) {
  const S = C.shy;
  if (p.still >= S.stillAfter) return p.low ? S.low : S.still;
  return p.speed > S.fast ? S.run : p.low || p.speed < 1 ? S.creep : S.walk;
}

const turn = (a, b, most) => a + Math.max(-most, Math.min(most, Math.atan2(Math.sin(b - a), Math.cos(b - a))));

export class HedgehogBrain {
  /** `trees`: [{ x, z }]; `ok(x, z)`: grass it may walk on; `mouth`: m from its middle to where it picks things up. */
  constructor(spec, id, { trees = [], ok = () => true, mouth = 0.14 } = {}) {
    Object.assign(this, { spec, id, ok, mouth, name: spec.name, st: 'in', t: 0, x: spec.home[0], z: spec.home[1], yaw: 0, act: 'rest', rate: 1, moved: 0, worm: null, calm: 0, scared: 0 });
    this.trees = trees.filter((t) => Math.hypot(t.x - spec.home[0], t.z - spec.home[1]) < 60);
    this.plan = nightRound(spec, id, this.trees, ok);
  }
  get out() { return this.st !== 'in'; }
  /** Where its round has it at `now` (s, the wall clock). */
  scheduled(now) { return catAt(this.plan, now - C.epoch + this.id * 97, this.id); }
  set(st) { this.st = st; this.t = 0; }

  /** One step toward (x, z); true when it is there. Trees push it aside. */
  go(x, z, speed, dt, within = 0.02, room = C.margin * 0.8) {
    const dx = x - this.x, dz = z - this.z, d = Math.hypot(dx, dz);
    if (d <= within) return true;
    this.yaw = turn(this.yaw, Math.atan2(dx, dz), C.turn * dt);
    const step = Math.min(d, speed * dt);
    let nx = this.x + dx / d * step, nz = this.z + dz / d * step;
    for (const t of this.trees) {
      const ex = nx - t.x, ez = nz - t.z, e = Math.hypot(ex, ez);
      if (e < room && e > 1e-6) { nx = t.x + (ex / e) * room + (-ez / e) * step * 0.7; nz = t.z + (ez / e) * room + (ex / e) * step * 0.7; } // round it
    }
    if (!this.ok(nx, nz)) return true; // the edge of the lawn: no further
    this.moved = Math.hypot(nx - this.x, nz - this.z);
    this.x = nx; this.z = nz;
    return false;
  }
  /** Gait and its rate for the speed it moved at. */
  walk(speed) { this.act = speed > 0.24 ? 'run' : 'walk'; this.rate = speed / (this.act === 'run' ? 0.338 : 0.072) / this.spec.size; }

  /**
   * `night`: time to be out; `people`: [{ x, z, speed, still, low }]; `worm(x, z, reach)`: the nearest worm on the grass or null
   * ({ id, x, z, yaw, length }); `unseen`: nobody would notice it coming or going. Returns 'bite' when it takes the worm, 'fed' once it is eaten.
   */
  update(dt, { now, night, people = [], worm = () => null, unseen = true }) {
    this.t += dt; this.moved = 0;
    if (this.st === 'in') {
      if (!night) return null;
      const s = unseen ? this.scheduled(now) : { x: this.spec.home[0], z: this.spec.home[1], yaw: this.yaw };
      Object.assign(this, { x: s.x, z: s.z, yaw: s.yaw });
      this.set('round');
    }
    let near = Infinity, who = null; // the nearest one in shares of how near they may come
    for (const p of people) { const k = Math.hypot(p.x - this.x, p.z - this.z) / shyOf(p); if (k < near) { near = k; who = p; } }
    this.calm = near < 1 ? 0 : this.calm + dt;
    const st = this.st;
    if (near < 1 && (st === 'round' || st === 'home' || st === 'food' || st === 'wait' || (st === 'eat' && near < C.curlAt))) {
      this.worm = null;
      this.set(near < C.curlAt ? 'curl' : 'freeze');
    }
    switch (this.st) {
      case 'freeze':
        this.act = 'freeze'; this.rate = 1;
        if (near < C.curlAt) this.set('curl');
        else if (near < 1 && this.t > C.freeze[1]) { this.away = this.refuge(who); this.set('flee'); }
        else if (near >= 1 && this.t > C.freeze[0] && this.calm > C.calm) this.set('round');
        break;
      case 'flee': {
        if (near < C.curlAt) { this.set('curl'); break; }
        this.walk(C.run);
        if (this.go(this.away[0], this.away[1], C.run, dt, 0.1) || (this.calm > C.calm && this.t > C.flee)) this.set(near < 1 ? 'freeze' : 'round');
        break;
      }
      case 'curl': this.act = 'curl'; this.rate = 1; if (this.t >= 1.25) this.set('ball'); break;
      case 'ball': this.act = 'ball'; if (this.calm > C.ballCalm) this.set('uncurl'); break;
      case 'uncurl': this.act = 'uncurl'; if (near < C.curlAt) this.set('curl'); else if (this.t >= 1.45) this.set('round'); break;
      case 'wait': { // it smells something: the nose up, then off it goes
        this.act = 'listen'; this.rate = 1.4;
        const w = this.follow(worm); if (!w) break;
        this.yaw = turn(this.yaw, Math.atan2(w.x - this.x, w.z - this.z), C.turn * dt);
        if (this.t > C.wait) this.set('food');
        break;
      }
      case 'food': {
        const w = this.follow(worm); if (!w) break;
        // the nearest end of it, and the place from which the mouth reaches that
        const h = (w.length ?? 0.1) / 2, s = Math.sin(w.yaw ?? 0), c = Math.cos(w.yaw ?? 0), ends = [[w.x + s * h, w.z + c * h], [w.x - s * h, w.z - c * h]];
        const e = Math.hypot(ends[0][0] - this.x, ends[0][1] - this.z) < Math.hypot(ends[1][0] - this.x, ends[1][1] - this.z) ? ends[0] : ends[1];
        if (this.t > C.stuck) { this.shun = w.id; this.drop(); break; } // (behind a tree: it gives that one up)
        const d = Math.hypot(e[0] - this.x, e[1] - this.z) || 1e-6, want = Math.atan2(e[0] - this.x, e[1] - this.z);
        this.end = e;
        if (d > this.mouth + 0.015) {
          const k = (d - this.mouth) / d; this.walk(C.run);
          if (this.go(this.x + (e[0] - this.x) * k, this.z + (e[1] - this.z) * k, d < 0.5 ? C.run * 0.5 : C.run, dt, 0.004, C.margin * 0.5) && d > this.mouth + 0.05) this.drop(); // it cannot get there
        } else {
          if (d < this.mouth - 0.02) { this.x -= (e[0] - this.x) / d * 0.1 * dt; this.z -= (e[1] - this.z) / d * 0.1 * dt; } // too close: a step back
          this.yaw = turn(this.yaw, want, C.turn * dt); this.act = 'sniff'; this.rate = 1;
          if (Math.abs(Math.atan2(Math.sin(want - this.yaw), Math.cos(want - this.yaw))) < 0.06) { this.bitten = false; this.set('eat'); }
        }
        break;
      }
      case 'eat': {
        this.act = 'eat'; this.rate = 1 / C.chew;
        const k = this.t / (2.4 * C.chew);
        if (!this.bitten && k >= 0.25) { this.bitten = true; return 'bite'; }
        if (k >= 1) { const fed = this.worm; this.worm = null; this.fedWorm = fed; this.set('round'); return 'fed'; }
        break;
      }
      case 'home':
        if (night) { this.set('round'); break; }
        this.walk(C.catchUp);
        if (unseen || this.go(this.spec.home[0], this.spec.home[1], C.catchUp, dt, 0.1)) this.set('in');
        break;
      default: { // its round
        if (!night) { this.set('home'); break; }
        const w = worm(this.x, this.z, C.smell);
        if (w && w.id !== this.shun && this.calm > C.calm) { this.worm = w; this.set('wait'); break; }
        const s = this.scheduled(now), off = Math.hypot(s.x - this.x, s.z - this.z);
        if (off > 0.03 + C.pace * dt * 1.5) { const v = off > 0.8 ? C.catchUp : C.pace * 1.7; this.walk(v); if (this.go(s.x, s.z, v, dt, 0.02) && off > 0.5) { this.x = s.x; this.z = s.z; } break; }
        this.moved = off; this.x = s.x; this.z = s.z;
        this.yaw = turn(this.yaw, s.yaw, C.turn * dt);
        if (s.walking) this.walk(C.pace);
        else { this.act = ACTS[Math.floor(hash01(this.id + 31, s.lap, s.leg) * ACTS.length)]; this.rate = 1; }
      }
    }
    return null;
  }
  /** The worm it is after, where it lies now; back to the round when it is gone. */
  follow(worm) {
    const w = worm(this.x, this.z, C.smell + 1, this.worm?.id);
    if (!w) { this.drop(); return null; }
    this.worm = w;
    return w;
  }
  drop() { this.worm = null; this.set('round'); }
  /** The stop of its round that lies best away from `p`. */
  refuge(p) {
    let best = this.spec.home, most = -Infinity;
    for (const g of this.plan.legs) {
      const from = Math.hypot(g.bx - p.x, g.bz - p.z), far = Math.hypot(g.bx - this.x, g.bz - this.z);
      const ahead = ((g.bx - this.x) * (this.x - p.x) + (g.bz - this.z) * (this.z - p.z)) / ((far || 1) * (Math.hypot(this.x - p.x, this.z - p.z) || 1));
      const score = from + 3 * ahead - 0.3 * far;
      if (score > most) { most = score; best = [g.bx, g.bz]; }
    }
    return best;
  }
}
