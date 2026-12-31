import { SCOOTER_TUNING as T } from '../src/config.js';

// #3473: which e-scooters are tuned, for everybody (the client: src/scootertuning.js). The room keeps when each one's tuning ends:
// T.ms after it was last used. Saved in the object's own storage (key 'scooters', at most T.max numbers): the half hour outlives
// hibernation and an empty room. Written when somebody tunes, mounts, leaves and every T.every ms of a ride; no timer.
//   client -> room: { t: 'sk', i } "e-scooter i is tuned and in use now"; at most one per T.gap ms per connection.
//   room -> everybody (the sender too): { t: 'sk', i, ms } = how long it stays tuned if nobody rides it.
//   welcome: scooters: [[i, ms], …] (left out when none is tuned).
// The scooters' places are each client's own, so the room cannot check that the sender stands at one.

/** A client's message, or null. */
export function cleanScooter(text) {
  let m;
  try { m = JSON.parse(text); } catch { return null; }
  return m?.t === 'sk' && Number.isInteger(m.i) && m.i >= 0 && m.i < T.max ? { i: m.i } : null;
}

export class RoomScooters {
  constructor(ctx, send, peers) { Object.assign(this, { ctx, send, peers, until: new Map() }); }
  async load() {
    const rows = await this.ctx.storage.get('scooters');
    if (Array.isArray(rows)) for (const [i, at] of rows) if (Number.isInteger(i) && i >= 0 && i < T.max && Number.isFinite(at)) this.until.set(i, at);
  }
  /** What is left of each tuning; the ended ones are forgotten. */
  list(now = Date.now()) {
    for (const [i, at] of this.until) if (at <= now) this.until.delete(i);
    return [...this.until].map(([i, at]) => [i, Math.min(at - now, T.ms)]);
  }
  async handle(ws, a, m, now = Date.now()) {
    if (now - (a.sk ?? 0) < T.gap) return;
    a.sk = now;
    this.until.set(m.i, now + T.ms); this.list(now);
    await this.ctx.storage.put('scooters', [...this.until]);
    const out = JSON.stringify({ t: 'sk', i: m.i, ms: T.ms });
    for (const { ws: x } of this.peers()) this.send(x, out);
  }
}
