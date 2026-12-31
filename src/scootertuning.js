import { SCOOTER_TUNING as T } from './config.js';

/**
 * #3473: a tuned e-scooter is tuned for everybody, until SCOOTER_TUNING.ms after its last ride (the room: cloudflare/scooters.js,
 * which documents the protocol). The records keep `tuned` (what the ride, the speedometer and the hatch read); here it gets its end,
 * `tunedUntil` (ms of this browser's clock). There is one message, "this tuned scooter is in use now": sent when the tuning is done,
 * when it is mounted, every `every` ms of the ride and when it is left. The room answers everybody with the time left. The same rule
 * runs here without a connection. A scooter one rides oneself never runs out.
 */
export class ScooterTuning {
  constructor({ scooters, send = () => false, now = () => Date.now() }) { Object.assign(this, { scooters, send, now, rider: null, sentAt: 0 }); }
  /** The screwdriver is done with `sc`, or it is ridden. */
  use(sc) {
    if (!sc?.tuned) return;
    sc.tunedUntil = this.now() + T.ms; this.sentAt = this.now();
    this.send({ t: 'sk', i: sc.index });
  }
  /** Each frame; `riding`: the scooter one stands on, or null. */
  update(riding) {
    const now = this.now(), was = this.rider;
    if (was !== riding) { this.rider = riding; this.use(was); this.use(riding); }
    else if (riding?.tuned && now - this.sentAt >= T.every) this.use(riding);
    for (const sc of this.scooters) if (sc.tuned && sc !== riding && now >= (sc.tunedUntil ?? 0)) this.set(sc, 0);
  }
  set(sc, ms) { sc.tuned = ms > 0; sc.tuneProgress = 0; sc.tunedUntil = ms > 0 ? this.now() + ms : 0; }
  /** The room's { t: 'sk', i, ms } or the welcome's { list: [[i, ms], …] }. A tuning made without the room is shared at the next ride. */
  receive(m) {
    for (const [i, ms] of Array.isArray(m?.list) ? m.list : [[m?.i, m?.ms]]) {
      const sc = this.scooters[i];
      if (sc && ms > 0) this.set(sc, Math.min(ms, T.ms));
    }
    if (m?.list && this.rider?.tuned) this.use(this.rider);
  }
}
