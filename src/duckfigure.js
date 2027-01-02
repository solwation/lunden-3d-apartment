// #3554: which of Realism Foundry 3D's duck movements each bird shows, from its brain (duckbrain.js) and its behaviour
// (duckmotion.js DuckActivity). Plain numbers, no scene: ducks.js sets the result on the model, and the Unreal export bakes
// its clips from the same function (tools/unreal-engine/export-river-ducks.js).
import { duckMoves, resting } from './foundry-duck.js';
import { DUCKS, DUCK_MODEL as D, DUCK_MOTION as M } from './config.js';

const DIRECT = ['travel', 'paddle', 'side', 'flap', 'tip', 'sweep']; // phases, sides and wing beats: never eased
const REST = ['sit', 'tuck']; // the night's rest comes and goes more slowly

/** The pose a bird aims for. `t`: its own clock (s), `walked` m how far it has walked. */
export function figureTarget(b, a, { t = 0, walked = 0 } = {}) {
  const afloat = b.swimming ? 1 : 0, kind = b.kissing ? null : a?.kind, u = kind ? Math.min(1, a.t / a.dur) : 0;
  const clip = (name, options) => duckMoves[name].at(u * duckMoves[name].long, options);
  if (kind === 'takeoff') { // up with quick beats and down again, still over the same way
    const half = u < .5 ? 'takeOff' : 'land', v = u < .5 ? u * 2 : u * 2 - 1;
    return duckMoves[half].at(v * duckMoves[half].long, { afloat, high: M.takeoff.lift });
  }
  if (kind === 'dabble') return { ...clip(a.side < 0 ? 'upend' : 'dabble') }; // half of them tip the whole body
  if (kind === 'preen') return { ...clip('preen', { afloat }), side: a.side };
  if (kind === 'shake') return clip('flapWings', { afloat });
  if (b.sleeping && !b.eating && !b.lured) return { ...duckMoves.roost.at(t, { afloat }), side: b.female ? 1 : -1 };
  const eat = b.eating > 0 ? duckMoves.eat.at((1 - b.eating / DUCKS.eat) * duckMoves.eat.long, { afloat }) : null;
  // A greeting bird holds its head still, so that the two bills meet (DUCK_MODEL.bill).
  if (b.kissing) return b.moving ? afloat ? { afloat, kick: .5 } : { travel: walked, stepping: 1 } : { afloat };
  if (afloat) return { ...duckMoves.swim.at(t, { speed: b.moving ? DUCKS.swimSpeed : 0 }), ...(b.moving ? {} : { forward: 0 }), ...eat };
  return b.moving && !eat ? { ...duckMoves.walk.at(t), travel: walked + 1e-6, stepping: 1 } : { ...duckMoves.stand.at(t), ...eat };
}

/** One bird's figure over time: eases between what it does, so that nothing jumps. */
export class DuckFigure {
  constructor(seed = 0) { Object.assign(this, { pose: { ...resting, stepping: 0 }, t: seed % 97, walked: 1e-6, stroke: 0, last: null }); }
  update(dt, b, activity) {
    const from = this.last ?? (this.last = { x: b.x, z: b.z }), moved = Math.hypot(b.x - from.x, b.z - from.z), first = this.ready !== true;
    this.last.x = b.x; this.last.z = b.z; this.ready = true; this.t += dt;
    if (!b.swimming && moved < .3) this.walked += moved;
    this.stroke += dt * (b.swimming && b.moving ? D.stroke[1] : D.stroke[0]);
    const next = { ...resting, stepping: 0, travel: this.walked, ...figureTarget(b, activity, this), paddle: this.stroke }, p = this.pose;
    for (const key in p) {
      const rate = REST.includes(key) ? next[key] > p[key] ? D.settle : D.wake : D.ease;
      p[key] = first || DIRECT.includes(key) ? next[key] : p[key] + (next[key] - p[key]) * (1 - Math.exp(-dt * rate));
    }
    return p;
  }
  /** A bird in the water stands `habitat.sink` under it (duckhabitat.js); the model's own place is the surface. */
  get lift() { return DUCKS.habitat.sink * this.pose.afloat; }
}
