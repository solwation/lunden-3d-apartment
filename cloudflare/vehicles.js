import { VEHICLE_SYNC as V } from '../src/config.js';

// #3593: where the shared vehicles (e-scooters, bicycles, the jetpack) stand and who rides them, for everybody (the client:
// src/vehiclesync.js). Only what is away from its own place has a row; a vehicle left alone goes home V.ms after it was put down.
// Saved in the object's own storage (key 'vehicles', at most V.max rows), so it outlives hibernation and an empty room.
//   client -> room: { t: 'vh', id, k: 'r' } I ride it; { …, k: 'p', p: [x, y, z], r: yaw, l: pitch } I left it there; { …, k: 'h' } it is home.
//   room -> the others: { t: 'vh', id, k: 'r', i } | { …, k: 'p', i, p, r, l, ms, d? } | { …, k: 'h', i }. `ms`: left until it goes home;
//     d: 1 = the rider vanished, so p is where they were (perhaps in the air): every client stands it on the ground there.
//   room -> the sender alone, when somebody else has it: { t: 'vh', k: 'n', id, row } with the row as it is.
//   welcome: vehicles: [row, …], also when empty (it tells the client that this room knows vehicles).
// A rider's row follows their state in memory and is saved every V.every ms: all that is lost if the object dies under them.

const num = (v, max) => typeof v === 'number' && Number.isFinite(v) && Math.abs(v) <= max;
const round = (v) => Math.round(v * 1000) / 1000;
const ID = new RegExp(V.id);

/** A client's message, or null. */
export function cleanVehicle(text) {
  let m;
  try { m = JSON.parse(text); } catch { return null; }
  if (m?.t !== 'vh' || typeof m.id !== 'string' || m.id.length > 40 || !ID.test(m.id)) return null;
  if (m.k === 'r' || m.k === 'h') return { id: m.id, k: m.k };
  if (m.k !== 'p' || !Array.isArray(m.p) || m.p.length !== 3 || !m.p.every((v) => num(v, V.bound)) || !num(m.r, 100) || !num(m.l, Math.PI / 2)) return null;
  return { id: m.id, k: 'p', p: m.p.map(round), r: round(m.r), l: round(m.l) };
}

/** The vehicle's own yaw from its rider's state: bk / sc are the heading in camera yaw (main.js state), the jetpack turns with the look. */
export const yawOf = (s) => { const h = s.bk ?? s.sc; return round(h === undefined ? s.r : Math.atan2(Math.cos(h), -Math.sin(h))); };

export class RoomVehicles {
  /** `peers()`: [{ ws, i }] connected; `away()`: the ids of the players away (#2216), who keep what they ride. */
  constructor(ctx, send, peers, away = () => []) { Object.assign(this, { ctx, send, peers, away, rows: new Map() }); }

  async load() {
    const rows = await this.ctx.storage.get('vehicles');
    if (Array.isArray(rows)) for (const [id, row] of rows) if (typeof id === 'string' && ID.test(id) && row && typeof row === 'object') this.rows.set(id, row);
  }
  save() { return this.ctx.storage.put('vehicles', [...this.rows]); }
  tell(m, but = null) { const out = JSON.stringify({ t: 'vh', ...m }); for (const { ws } of this.peers()) if (ws !== but) this.send(ws, out); }
  here(i) { return this.peers().some((x) => x.i === i) || this.away().includes(i); }
  wire(id, row, now) { return row.at === undefined ? { id, k: 'r', i: row.i } : { id, k: 'p', p: row.p, r: row.r, l: row.l, ms: Math.max(0, Math.min(V.ms, row.at - now)), ...(row.d ? { d: 1 } : {}) }; }

  /** Every row as it is now: the ones whose time is up are forgotten, and what a vanished rider had stands where they were. */
  async list(now = Date.now()) {
    let changed = false;
    for (const [id, row] of this.rows) {
      if (row.at !== undefined) { if (row.at <= now) { this.rows.delete(id); changed = true; } }
      else if (!this.here(row.i)) { this.release(id, row, null, now); changed = true; }
    }
    if (changed) await this.save();
    return [...this.rows].map(([id, row]) => this.wire(id, row, now));
  }

  async handle(ws, a, m, now = Date.now()) {
    const row = this.rows.get(m.id), held = row && row.at === undefined && row.i !== a.i && this.here(row.i);
    // (No distance check: the message may overtake the state after a teleport, and a client could lie in that too.)
    if (held || (!row && m.k !== 'h' && this.rows.size >= V.max)) {
      this.send(ws, JSON.stringify({ t: 'vh', k: 'n', id: m.id, row: row ? this.wire(m.id, row, now) : { id: m.id, k: 'h' } }));
      return;
    }
    if (m.k === 'h') { if (!this.rows.delete(m.id)) return; }
    else if (m.k === 'r') {
      for (const [id, r] of this.rows) if (id !== m.id && r.at === undefined && r.i === a.i && (id === 'jetpack') === (m.id === 'jetpack')) this.release(id, r, a.s, now); // (one at a time)
      this.rows.set(m.id, { i: a.i, p: row?.p ?? a.s?.p ?? null, r: row?.r ?? 0, l: 0, w: now });
    } else this.rows.set(m.id, { p: m.p, r: m.r, l: m.l, at: now + V.ms });
    this.tell(m.k === 'h' ? { id: m.id, k: 'h', i: a.i } : { ...this.wire(m.id, this.rows.get(m.id), now), i: a.i }, ws);
    await this.save();
  }

  /** A rider's new state: where the vehicle is, should they vanish. */
  onState(a, now = Date.now()) {
    let due = false;
    for (const [id, row] of this.rows) if (row.at === undefined && row.i === a.i && a.s && (id === 'jetpack' ? a.s.jp : a.s.bk !== undefined || a.s.sc !== undefined)) {
      row.p = a.s.p; row.r = yawOf(id === 'jetpack' ? { r: a.s.r } : a.s);
      if (now - (row.w ?? 0) >= V.every) { row.w = now; due = true; }
    }
    return due ? this.save() : undefined;
  }

  release(id, row, s, now) {
    const on = s && (id === 'jetpack' ? s.jp : s.bk !== undefined || s.sc !== undefined), p = (on ? s.p : null) ?? row.p ?? s?.p;
    if (!p) { this.rows.delete(id); this.tell({ id, k: 'h', i: row.i }); return; }
    const left = { p, r: on ? yawOf(id === 'jetpack' ? { r: s.r } : s) : row.r, l: 0, at: now + V.ms, d: 1 };
    this.rows.set(id, left); this.tell({ ...this.wire(id, left, now), i: row.i });
  }

  /** Player `i` is gone for good (or comes back on a new connection): what they rode stands where they last were (`s`, their last state). */
  leave(i, s, now = Date.now()) {
    let any = false;
    for (const [id, row] of this.rows) if (row.at === undefined && row.i === i) { this.release(id, row, s, now); any = true; }
    return any ? this.save() : undefined;
  }
}
