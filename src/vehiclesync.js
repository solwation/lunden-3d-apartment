import { VEHICLE_SYNC as V } from './config.js';

/**
 * #3593: the e-scooters, the bicycles and the jetpack stand at the same place for everybody, and one player at a time has each
 * (the room: cloudflare/vehicles.js, which documents the protocol). `vehicles`: adapters by id (bicycleVehicle, jetpackVehicle):
 *   { id, slot, home(), stand(p, yaw, pitch), take(), gone(), lose(), where(), shown(ghost) }.
 * `mine()`: { bike, pack } = the ids one has now. It is compared every frame, so every way of getting off (stepping off, a crash,
 * a drowning, a reset) is told. The room's word wins over what this browser remembers; only what was left without a
 * connection is offered to it, and a ride under way. Without a room that knows vehicles nothing here moves anything.
 */
export class VehicleSync {
  constructor({ vehicles, mine, send, unsend = () => {}, ground, others = () => null, now = () => Date.now() }) {
    Object.assign(this, { vehicles: new Map(vehicles.map((v) => [v.id, v])), mine, send, unsend, ground, others, now, on: false, had: {}, away: new Map(), unsent: new Map(), pending: new Map(), lost: new Set(), onLost: null });
  }

  tell(m) {
    if (this.on && this.send({ t: 'vh', ...m })) this.unsent.delete(m.id);
    else if (m.k !== 'r') this.unsent.set(m.id, m); // (a ride under way is told at the welcome)
  }

  /** Each frame. */
  update() {
    const now = this.now(), mine = this.mine();
    for (const slot of ['bike', 'pack']) {
      const was = this.had[slot] ?? null, is = mine[slot] ?? null;
      if (was === is) continue;
      this.had[slot] = is;
      if (was && !this.lost.has(was)) {
        const at = this.vehicles.get(was)?.where();
        if (at) this.away.set(was, this.on ? now + V.ms : Infinity); else this.away.delete(was);
        this.tell(at ? { id: was, k: 'p', ...at } : { id: was, k: 'h' });
      }
      if (is) { this.away.delete(is); this.pending.delete(is); this.unsent.delete(is); this.tell({ id: is, k: 'r' }); }
    }
    for (const [id, until] of this.away) { const v = this.vehicles.get(id); v.step?.(); if (until <= now) { this.away.delete(id); v.home(); } }
    for (const [id, row] of this.pending) if (this.ready(row, now)) { this.pending.delete(id); this.apply(row); }
    for (const id of this.lost) this.giveUp(id);
  }

  /** The vehicle changes when the rider's (later drawn) figure does, at most V.wait ms later: never two of it, never none. */
  ready(row, now) {
    const g = row.i ? this.others(row.i) : null;
    return !g || now >= row.due || !!this.vehicles.get(row.id).shown(g) === (row.k === 'r');
  }

  has(id) { const m = this.mine(); return m.bike === id || m.pack === id; }

  /** Somebody else has what one rides: get off (not in the air), and then it is where the room says. */
  giveUp(id) {
    if (this.has(id) && !this.vehicles.get(id).lose()) return;
    const v = this.vehicles.get(id); this.had[v.slot] = null;
    this.unsend(id); // (a ride still waiting to be asked for would be granted once the other is done with it)
    this.lost.delete(id); this.unsent.delete(id);
    const row = this.pending.get(id); this.pending.delete(id); if (row) this.apply(row);
  }

  row(m, wait) {
    const v = this.vehicles.get(m?.id); if (!v) return; // (a phone has fewer scooters)
    const row = { ...m, due: this.now() + (wait ? V.wait : 0), until: this.now() + Math.min(m.ms ?? 0, V.ms) };
    if (this.has(m.id)) {
      if (m.k !== 'r' && !this.lost.has(m.id)) return; // (our own ride, asked for just now, comes after this)
      if (!this.lost.has(m.id)) { this.lost.add(m.id); this.onLost?.(m.id); }
      this.pending.set(m.id, row); this.giveUp(m.id); return;
    }
    this.unsent.delete(m.id);
    if (m.k === 'r') v.reserve?.();
    if (this.ready(row, this.now())) { this.pending.delete(m.id); this.apply(row); } else this.pending.set(m.id, row);
  }

  apply(row) {
    const v = this.vehicles.get(row.id);
    this.away.delete(row.id);
    if (row.k === 'r') v.take();
    else if (row.k === 'p') {
      let [x, y, z] = row.p, l = row.l;
      if (row.d) { const g = this.ground(x, z, y, row.r, v.slot); y = g.y; l = g.pitch; }
      v.stand({ x, y, z }, row.r, l); this.away.set(row.id, row.until);
    } else v.home();
  }

  /** The room's messages: a row, a refusal { k: 'n', row }, the welcome's { list } (null: an older room). */
  receive(m) {
    if (m.list !== undefined) { this.welcome(m.list, m.me); return; }
    if (m.k === 'n') {
      if (this.has(m.id) && m.row?.k !== 'r') return;
      this.away.delete(m.id); this.row(m.row, false); return;
    }
    this.row(m, true);
  }

  welcome(list, me) {
    for (const [id, row] of this.pending) { this.pending.delete(id); if (!this.lost.has(id)) this.apply(row); }
    this.on = Array.isArray(list);
    if (!this.on) return;
    const known = new Set(list.map((r) => r.id)), mine = this.mine();
    for (const r of list) if (!(r.k === 'r' && r.i === me)) this.row(r, false);
    for (const v of this.vehicles.values()) {
      if (known.has(v.id) || this.has(v.id)) continue;
      const m = this.unsent.get(v.id);
      if (m?.k === 'p') { this.away.set(v.id, this.now() + V.ms); this.tell(m); } else { this.unsent.delete(v.id); this.away.delete(v.id); v.home(); }
    }
    for (const id of [mine.bike, mine.pack]) if (id && !this.lost.has(id)) this.tell({ id, k: 'r' });
  }

  /** The connection is gone: what others ride cannot be followed, so it is at home here until the next welcome. Call it every frame without one. */
  offline() {
    if (!this.on) return;
    this.on = false;
    for (const [id, row] of this.pending) { this.pending.delete(id); if (!this.lost.has(id) && row.k !== 'r') this.apply(row); }
    for (const v of this.vehicles.values()) if (v.gone()) v.home();
  }
}

/** A bicycle record (player.js; streetlife, courtyard, garage, scooters) as a shared vehicle. `V3`: THREE.Vector3; `player`: whose ride. */
export function bicycleVehicle(bike, player, V3) {
  const home = { p: bike.position.clone(), yaw: bike.yaw, atSource: bike.atSource }, low = V.hidden;
  const put = (p, yaw, pitch) => bike.place(new V3(p.x, p.y, p.z), yaw, pitch);
  const on = () => Math.hypot(player.pos.x - bike.position.x, player.pos.z - bike.position.z) < V.inside;
  const free = (on) => { bike.taken = !on; bike.ridden = !on; bike.pick.visible = on; };
  return {
    id: bike.id, slot: 'bike', shown: (g) => g.bikeMesh,
    where: () => bike.atSource || bike.position.distanceTo(home.p) < 0.01 && Math.abs(bike.yaw - home.yaw) < 0.01 ? null
      : { p: bike.position.toArray().map((v) => Math.round(v * 1000) / 1000), r: bike.yaw, l: bike.pitch ?? 0 },
    reserve: () => { bike.ridden = true; },
    gone: () => bike.ridden && player.riding?.bike !== bike,
    take() { put({ x: bike.position.x, y: low, z: bike.position.z }, bike.yaw, 0); bike.atSource = false; free(false); },
    stand(p, yaw, pitch) { put(p, yaw, pitch); bike.atSource = false; free(true); bike.through = on(); }, // (left where we stand: we can walk out of it)
    step() { if (bike.through) bike.through = on(); },
    home() { if (bike.restore) bike.restore(); else if (bike.atSource !== home.atSource || !bike.position.equals(home.p) || bike.yaw !== home.yaw) put(home.p, home.yaw, 0); bike.atSource = home.atSource; free(true); },
    lose: () => player.riding?.bike !== bike || player.dismountBicycle(true),
  };
}

/** The one jetpack (jetpack.js). */
export function jetpackVehicle(jetpack) {
  const r = (v) => Math.round(v * 1000) / 1000;
  return {
    id: 'jetpack', slot: 'pack', shown: (g) => g.pack,
    where: () => (jetpack.state === 'ground' ? { p: jetpack.model.position.toArray().map(r), r: r(jetpack.model.rotation.y), l: 0 } : null),
    gone: () => jetpack.state === 'taken',
    take: () => jetpack.take(),
    stand(p, yaw) { jetpack.state = 'ground'; jetpack.place(p.x, p.y, p.z, yaw); },
    home() { if (jetpack.state !== 'hook') { jetpack.state = 'ground'; jetpack.goHome(); } },
    lose() { if (!jetpack.worn) return true; if (jetpack.flying) return false; jetpack.take(); return true; },
  };
}
