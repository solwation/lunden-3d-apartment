import { ITEMS, LIFE, LIFE_SYNC } from '../src/config.js';
import { cleanLifeRecord, cleanLifePlace, lifeKey, cleanMessRow, messKey } from '../src/lifesync.js';

// #1981 (part of #1964): the life simulator's things (food, dishes, laundry, rubbish) as ONE kitchen for the room. The protocol is
// in src/lifesync.js. The room keeps a record per instance and who holds it; it asks no game rule, only what keeps the kitchen whole:
//   - an instance held by a connected player cannot be changed, moved or removed by anybody else (the first batch the room gets
//     wins; the other is refused whole and gets the room's state back);
//   - one thing per slot / carrier spot; a carrier exists before what lies on it, and is not removed from under it;
//   - at most LIFE_SYNC.max instances, LIFE_SYNC.held held per connection.
// When a player leaves (or the room wakes without them), what they held goes back to where it was taken from if that is still free,
// else to where they stood, else it is gone with what lay on it (the kitchen's stock comes back by itself, life.js `restock`).
// Saved (the user, 2026-11-15: the shared world is kept between visits) in the room's Durable Object storage BEFORE a change is
// confirmed: LIFE_SYNC.chunks values `li0` … (rows [record, holder | 0, where it was taken from | 0], spread by id so a change writes
// only its own chunks) and `lim` { v: 1, at } (when the kitchen was last touched, written at most once a day): untouched for
// LIFE_SYNC.keepDays days it starts over empty, and the next player brings their own.

const hash = (id) => { let h = 0; for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0; return h % LIFE_SYNC.chunks; };
const binStores = new Map([['binFood', 'binsFood'], ['binPack', 'binsPack'], ['bin', 'sinkBins']]);

export class RoomLife {
  /** ctx: the Durable Object's (storage); send(ws, text); peers(): [{ ws, a }] the open connections with their attachments; clock(): ms. */
  constructor(ctx, send, peers, clock = () => Date.now()) {
    Object.assign(this, { ctx, send, peers, clock, state: new Map(), parts: new Map(), mess: new Map(), touched: 0, messTouched: 0, chain: Promise.resolve() }); // id -> { e, h, pv }; parts: name -> JSON text; mess: key -> spot row (#1990)
    this.ready = (async () => {
      const st = ctx?.storage;
      if (!st) return;
      const meta = await st.get('lim');
      this.touched = meta?.v === 1 && Number.isFinite(meta.at) ? meta.at : 0;
      const ms = await st.get('lim2');
      this.messTouched = ms?.v === 1 && Number.isFinite(ms.at) ? ms.at : 0;
      if (ms?.v === 1 && Array.isArray(ms.s)) for (const r of ms.s.slice(0, 200)) { const row = cleanMessRow(r, 0.001, 1); if (row) this.mess.set(messKey(row), row); }
      const px = await st.get('lix');
      if (px?.v === 1 && Array.isArray(px.p)) for (const r of px.p.slice(0, 32)) if (Array.isArray(r) && LIFE_SYNC.parts.includes(r[0]) && typeof r[1] === 'string' && r[1].length <= LIFE_SYNC.part) this.parts.set(r[0], r[1]);
      for (let c = 0; c < LIFE_SYNC.chunks; c++) {
        const rows = await st.get(`li${c}`);
        for (const r of Array.isArray(rows) ? rows.slice(0, LIFE_SYNC.max) : []) {
          const e = Array.isArray(r) ? cleanLifeRecord(r[0]) : null;
          if (e && this.state.size < LIFE_SYNC.max && !this.state.has(e.id)) this.state.set(e.id, { e, h: typeof r[1] === 'string' ? r[1] : null, pv: cleanLifePlace(r[2]) });
        }
      }
    })().catch(() => { /* an unreadable save: an empty kitchen */ });
  }
  enqueue(fn) { const work = this.chain.then(async () => { await this.ready; return fn(); }); this.chain = work.catch(() => {}); return work; }
  flush() { return this.chain; }
  bagVersions = new WeakMap();
  fixedBin(v) {
    if (!v || v.h) return null;
    const e = v.e, p = e.place;
    return p?.at === 'slot' && p.slot === 0 && p.store === binStores.get(e.type) ? e : null;
  }
  moveVersion(v) {
    if (v?.e.type !== 'rubbishBag' || !['world', 'hand'].includes(v.e.place.at)) return null;
    if (!this.bagVersions.has(v)) this.bagVersions.set(v, crypto.randomUUID());
    return this.bagVersions.get(v);
  }
  bagVersion(v) {
    const e = this.fixedBin(v), noBag = e?.machine?.nobag;
    if (!e || (e.amount ?? 0) !== 0 || e.parts?.length || (noBag !== 1 && noBag !== true)) return null;
    // A replacement row gets a new version, even if a later cycle leaves the same contents.
    if (!this.bagVersions.has(v)) this.bagVersions.set(v, crypto.randomUUID());
    return this.bagVersions.get(v);
  }
  binVersion(v) {
    const e = this.fixedBin(v), noBag = e?.machine?.nobag;
    if (!e || noBag === 1 || noBag === true) return null;
    if (!this.bagVersions.has(v)) this.bagVersions.set(v, crypto.randomUUID());
    return this.bagVersions.get(v);
  }
  wireRows(state, ids, field) {
    const rows = [], bv = {};
    for (const id of ids) {
      const row = state.get(id);
      if (!row) continue;
      rows.push([row.e, row.h ?? 0]);
      const version = this.bagVersion(row) ?? this.binVersion(row) ?? this.moveVersion(row);
      if (version) bv[id] = version;
    }
    return { [field]: rows, ...(Object.keys(bv).length ? { bv } : {}) };
  }
  /** Write the chunks holding `ids` as `state` has them; throws when the storage does. */
  async writeChunks(state, ids) {
    const st = this.ctx?.storage;
    if (!st) return;
    const chunks = new Set([...ids].map(hash));
    for (const c of chunks) { const rows = []; for (const [i, v] of state) if (hash(i) === c) rows.push([v.e, v.h ?? 0, v.pv ?? 0]); await st.put(`li${c}`, rows); }
  }
  async commit(state, ids, now) { await this.writeChunks(state, ids); await this.touch(now); }
  /** The kitchen was used now (instances, a part or crumbs/dust, #2005): `lim` moves on, at most once a day. Throws when the storage does. */
  async touch(now) {
    const st = this.ctx?.storage;
    if (st && now - this.touched > 864e5) { await st.put('lim', { v: 1, at: now }); this.touched = now; }
  }
  /** Is the whole of `state` sound where `ids` are concerned? '' or why not. */
  check(state, ids) {
    if (state.size > LIFE_SYNC.max) return 'full';
    const keys = new Map();
    for (const [i, v] of state) { const k = lifeKey(v.e.place); if (!k) continue; if (keys.has(k) && (ids.has(i) || ids.has(keys.get(k)))) return 'full'; keys.set(k, i); }
    for (const [i, v] of state) {
      if (v.e.place.at !== 'on') continue;
      let p = v.e.place, n = 0, touched = ids.has(i);
      while (p.at === 'on') { // up the carriers: each exists, no loop
        const par = state.get(p.parent);
        if (!par || ++n > 16) { if (touched || ids.has(p.parent)) return 'bad'; break; }
        if (ids.has(p.parent)) touched = true;
        p = par.e.place;
      }
    }
    return '';
  }
  /** What nobody here holds any more is put down: where it came from, else at `feet`, else gone (with what lies on it). Returns
   *  { state, ids } to commit and tell, or null when nothing changed. */
  released(feet = null, gone = null) {
    const live = new Set(this.peers().map((p) => p.a?.i)); if (gone) live.delete(gone);
    const lost = [...this.state].filter(([, v]) => v.h && !live.has(v.h));
    if (!lost.length) return null;
    const next = new Map(this.state), ids = new Set();
    const taken = () => new Set([...next.values()].map((v) => lifeKey(v.e.place)).filter(Boolean));
    for (const [i, v] of lost) {
      const keys = taken(), pv = v.pv && (lifeKey(v.pv) ? !keys.has(lifeKey(v.pv)) && (v.pv.at !== 'on' || next.has(v.pv.parent)) : true) ? v.pv : null;
      const place = pv ?? (feet ? cleanLifePlace({ at: 'world', pos: feet, yaw: 0 }) : null);
      ids.add(i);
      if (place) next.set(i, { e: { ...v.e, place }, h: null, pv: null });
      else { const drop = [i]; while (drop.length) { const d = drop.pop(); next.delete(d); ids.add(d); for (const [j, w] of next) if (w.e.place.at === 'on' && w.e.place.parent === d) drop.push(j); } }
    }
    return { state: next, ids };
  }
  tell(by, n, state, ids, only = null, no = null, receipt = {}) {
    const x = [...ids].filter((id) => !state.has(id));
    const out = JSON.stringify({ t: 'li', ...(no ? { no } : { by }), n, ...this.wireRows(state, ids, 's'), x, ...receipt });
    if (only) this.send(only, out); else for (const { ws } of this.peers()) this.send(ws, out);
  }
  async sweep(now, feet = null, gone = null) {
    const lastTouch = Math.max(this.touched, this.messTouched);
    if (this.state.size && now - lastTouch > LIFE_SYNC.keepDays * 864e5 && lastTouch) { // long untouched: starts over
      try { const all = new Set(this.state.keys()); await this.ctx?.storage?.put('lix', { v: 1, p: [] }); await this.ctx?.storage?.put('lim2', { v: 1, s: [] }); await this.commit(new Map(), all, now); this.state = new Map(); this.parts = new Map(); this.mess = new Map(); this.messTouched = 0; } catch { /* next time */ }
      return;
    }
    const r = this.released(feet, gone);
    if (!r) return;
    try { await this.commit(r.state, r.ids, now); } catch { return; }
    this.state = r.state;
    this.tell('', 0, r.state, r.ids);
  }
  /** The whole kitchen to a new connection, in pages. */
  welcome(ws, now = this.clock()) {
    return this.enqueue(async () => {
      await this.sweep(now);
      const ids = [...this.state.keys()];
      for (let k = 0; k === 0 || k < ids.length; k += LIFE_SYNC.page) {
        const page = this.wireRows(this.state, ids.slice(k, k + LIFE_SYNC.page), 'r');
        this.send(ws, JSON.stringify({ t: 'li', k: 'a', ...(k === 0 ? { f: 1 } : {}), ...(k + LIFE_SYNC.page >= ids.length ? { z: 1 } : {}), ...page }));
      }
    });
  }
  /** What the room has of the home's other state (after the kitchen's pages). */
  partsWelcome(ws) { return this.enqueue(() => this.send(ws, JSON.stringify({ t: 'lx', k: 'a', p: [...this.parts] }))); }
  /** A part's new word { k, d }: saved, then told to the others. Too fast or a failed save: dropped (the sender's next change says it again). */
  part(ws, a, m, now = this.clock()) {
    return this.enqueue(async () => {
      if (now - (a.lxAt ?? 0) < LIFE_SYNC.partEvery * 1000 * 0.6) return;
      a.lxAt = now;
      if (this.parts.get(m.k) === m.d) return;
      const next = new Map(this.parts); next.set(m.k, m.d);
      try { await this.ctx?.storage?.put('lix', { v: 1, p: [...next] }); await this.touch(now); } catch { return; }
      this.parts = next;
      const out = JSON.stringify({ t: 'lx', k: m.k, d: m.d, by: a.i });
      for (const { ws: x } of this.peers()) if (x !== ws) this.send(x, out);
    });
  }
  /** #1990: every spot of crumbs / dust to a new connection (`e`: nothing is kept yet at all: bring your own). */
  messWelcome(ws) { return this.enqueue(() => this.send(ws, JSON.stringify({ t: 'lm', k: 'a', vacuum: 1, s: [...this.mess.values()], ...(!this.state.size && !this.mess.size ? { e: 1 } : {}) }))); }
  /** #1990: amounts added to / taken from spots (rows with a delta): saved, then the touched spots as they are now go to everybody.
   *  A new spot past its kind's cap is not made (the sender hears amt 0). Too fast / a failed save: the sender gets the room's word. */
  messRequests = new WeakMap();
  messy(ws, a, ops, now = this.clock(), request = undefined) {
    return this.enqueue(async () => {
      const previous = this.messRequests.get(ws);
      const lastAt = Math.max(a.lmAt ?? 0, previous?.at ?? 0);
      const lastRequest = Math.max(a.lmRequest ?? 0, previous?.request ?? 0);
      const slow = now - lastAt < LIFE_SYNC.messEvery * 1000 * 0.6;
      const duplicate = request !== undefined && request <= lastRequest;
      a.lmAt = Math.max(lastAt, now);
      a.lmRequest = Math.max(lastRequest, request ?? 0);
      this.messRequests.set(ws, { request: a.lmRequest, at: a.lmAt });
      const next = new Map(this.mess), keys = new Set(), count = (k) => { let n = 0; for (const r of next.values()) if (r[0] === k) n++; return n; };
      let removed = 0;
      for (const r of ops) {
        const key = messKey(r), cur = next.get(key);
        keys.add(key);
        if (slow || duplicate) continue;
        if (request !== undefined) {
          if (!cur || cur[5] !== 'floor') continue;
          const before = Math.round(cur[7] * 1000), limit = Math.min(before, Math.round(-r[7] * 1000));
          // Legacy clients dismiss a one-thousandth remainder. Leave the smallest visible amount if the nozzle cannot take all.
          const taken = limit === before - 1 ? limit - 1 : limit;
          removed += taken;
          if (taken === before) next.delete(key);
          else next.set(key, [...cur.slice(0, 7), (before - taken) / 1000, cur[8]]);
        } else if (cur) {
          const amt = Math.round(Math.min(1, cur[7] + r[7]) * 1000) / 1000;
          if (amt <= 0.001) next.delete(key); else next.set(key, [...cur.slice(0, 7), amt, cur[8]]);
        } else if (r[7] > 0.001 && count(r[0]) < LIFE_SYNC.messMax[r[0]]) next.set(key, r);
      }
      let ok = !slow && !duplicate;
      if (ok && (removed > 0 || request === undefined)) {
        const storage = this.ctx?.storage;
        try {
          if (request !== undefined && !storage) ok = false;
          else await storage?.put('lim2', { v: 1, at: now, s: [...next.values()] });
        } catch { ok = false; }
        if (ok) {
          this.mess = next;
          this.messTouched = now;
          // The spot write is the commit. A failed housekeeping touch must not contradict it.
          try { await this.touch(now); } catch { /* the next change can try the touch again */ }
        }
      }
      const gone = (key) => { const p = key.split('|'); return [p[0], +p[1], +p[2], +p[3], +p[4], 'floor', null, 0, 0]; };
      const update = { t: 'lm', s: [...keys].map((k) => this.mess.get(k) ?? gone(k)) };
      const out = JSON.stringify(update);
      if (request !== undefined) {
        this.send(ws, JSON.stringify({ ...update, ack: [request, ok ? removed : 0] }));
        if (ok && removed > 0) for (const { ws: x } of this.peers()) if (x !== ws) this.send(x, out);
      } else if (ok) {
        for (const { ws: x } of this.peers()) this.send(x, out);
      } else this.send(ws, out);
    });
  }
  handle(ws, a, m, now = this.clock()) { return this.enqueue(() => this.transact(ws, a, m, now)); }
  async transact(ws, a, m, now) {
    await this.sweep(now);
    let why = now - (a.liAt ?? 0) < LIFE_SYNC.every * 1000 * 0.6 ? 'slow' : '';
    a.liAt = now;
    if (m.mb) return this.moveBag(ws, a, m, now, why);
    if (m.tb) return this.tieBag(ws, a, m, now, why);
    if (m.sb) return this.sortBin(ws, a, m, now, why);
    if (m.nb) return this.newBag(ws, a, m, now, why);
    const ids = new Set([...m.s.map((e) => e.id), ...m.x]);
    const next = new Map(this.state);
    if (!why) {
      for (const i of ids) { const old = this.state.get(i); if (old?.h && old.h !== a.i) { why = 'held'; break; } } // (sweep: every holder left in the state is here)
      for (const e of m.s) {
        const old = this.state.get(e.id), hand = e.place.at === 'hand';
        next.set(e.id, { e, h: hand ? a.i : null, pv: hand ? (old && old.e.place.at !== 'hand' ? old.e.place : old?.pv ?? null) : null });
      }
      for (const i of m.x) next.delete(i);
      if (!why) why = this.check(next, ids);
      if (!why && [...next.values()].filter((v) => v.h === a.i).length > LIFE_SYNC.held) why = 'full';
      if (!why) { try { await this.commit(next, ids, now); } catch { why = 'save'; } }
    }
    if (why) { this.tell('', m.n, this.state, ids, ws, why); return; }
    this.state = next;
    this.tell(a.i, m.n, next, ids);
  }
  // #2898: a move consumes the version of an existing row. Never accept a replacement item
  // from a delayed command, or let another player put down or discard what someone else holds.
  async moveBag(ws, a, { n, mb: [id, version, place] }, now, why) {
    const current = this.state.get(id), ids = new Set([id]), take = place.at === 'hand', drop = place.at === 'bin';
    if (!why && this.moveVersion(current) !== version) why = 'stale';
    if (!why && (take ? current.h || current.e.place.at !== 'world' : current.h !== a.i)) why = 'held';
    if (!why && drop && current.e.machine?.sort !== place.sort) why = 'bad';
    if (!why && take && [...this.state.values()].filter(v => v.h === a.i).length >= LIFE_SYNC.held) why = 'full';
    if (!why) {
      const next = new Map(this.state);
      if (drop) next.delete(id);
      else next.set(id, { e: { ...current.e, place }, h: take ? a.i : null, pv: take ? current.e.place : null });
      why = this.check(next, ids);
      if (!why) {
        try { await this.touch(now); await this.writeChunks(next, ids); } catch { why = 'save'; }
        if (!why) {
          this.state = next;
          this.tell(a.i, n, next, ids, null, null, { mb: id });
          return;
        }
      }
    }
    this.tell('', n, this.state, ids, ws, why, { mb: id });
  }
  // #2898: sort one waste item into a bagged fixed bin, checking version, strict sorting and capacity.
  async sortBin(ws, a, { n, sb: [id, version, kind] }, now, why) {
    const current = this.state.get(id), ids = new Set([id]);
    if (!why && this.binVersion(current) !== version) why = 'stale';
    const def = current && ITEMS[current.e.type];
    const sort = def?.sort ?? 'rest', cap = def?.capacity ?? 10, vol = kind === 'package' ? 2 : 1;
    if (!why && LIFE.rules.strictSorting && sort !== kind) why = 'bad';
    const amount = Math.round(((current?.e.amount ?? 0) + vol) * 1e6) / 1e6;
    if (!why && amount > cap + 1e-6) why = 'full';
    if (!why) {
      const parts = (current.e.parts ?? []).map((p) => ({ ...p }));
      const existing = parts.find((p) => p.type === kind);
      if (existing) existing.amount = Math.round(((existing.amount ?? 0) + 1) * 1e6) / 1e6;
      else parts.push({ type: kind, amount: 1 });
      const e = cleanLifeRecord({ ...current.e, amount, parts });
      if (!e) why = 'bad';
      else {
        const next = new Map(this.state);
        next.set(id, { ...current, e });
        why = this.check(next, ids);
        if (!why) {
          try { await this.touch(now); await this.writeChunks(next, ids); } catch { why = 'save'; }
          if (!why) {
            this.state = next;
            this.tell(a.i, n, next, ids, null, null, { sb: id });
            return;
          }
        }
      }
    }
    this.tell('', n, this.state, ids, ws, why, { sb: id });
  }
  // #2898: tie a non-empty bagged fixed bin into a new rubbishBag in the sender's hand (contents moved, never copied).
  async tieBag(ws, a, { n, tb: [id, version] }, now, why) {
    const current = this.state.get(id);
    if (!why && this.binVersion(current) !== version) why = 'stale';
    const amount = current?.e.amount ?? 0;
    if (!why && amount <= 0) why = 'bad';
    if (!why && [...this.state.values()].filter((v) => v.h === a.i).length >= LIFE_SYNC.held) why = 'full';
    if (!why && this.state.size >= LIFE_SYNC.max) why = 'full';
    if (!why) {
      let bagId = '';
      for (let tries = 0; tries < 32; tries++) {
        const candidate = `rubbishBag#${Math.floor(Math.random() * 9e8 + 1e8)}`;
        if (!this.state.has(candidate)) { bagId = candidate; break; }
      }
      const sort = ITEMS[current.e.type]?.sort ?? 'rest';
      const { amount: _a, parts: _p, ...restBin } = current.e;
      const nextBin = cleanLifeRecord({ ...restBin, machine: { ...(current.e.machine ?? {}), nobag: 1 } });
      const bag = bagId ? cleanLifeRecord({
        id: bagId,
        type: 'rubbishBag',
        place: { at: 'hand' },
        amount,
        ...(current.e.parts?.length ? { parts: current.e.parts.map((p) => ({ ...p })) } : {}),
        machine: { sort },
      }) : null;
      if (!nextBin || !bag) why = 'bad';
      else {
        const next = new Map(this.state), ids = new Set([id, bagId]);
        next.set(id, { ...current, e: nextBin });
        next.set(bagId, { e: bag, h: a.i, pv: null });
        why = this.check(next, ids);
        if (!why) {
          try { await this.touch(now); await this.writeChunks(next, ids); } catch { why = 'save'; }
          if (!why) {
            this.state = next;
            this.tell(a.i, n, next, ids, null, null, { tb: id });
            return;
          }
        }
      }
    }
    this.tell('', n, this.state, new Set([id]), ws, why, { tb: id });
  }
  async newBag(ws, a, { n, nb: [id, version] }, now, why) {
    const current = this.state.get(id), ids = new Set([id]);
    if (!why && this.bagVersion(current) !== version) why = 'stale';
    if (!why) {
      const { nobag, ...machine } = current.e.machine;
      const e = { ...current.e };
      if (Object.keys(machine).length) e.machine = machine;
      else delete e.machine;
      const next = new Map(this.state);
      next.set(id, { ...current, e });
      // This operation writes one chunk. Write housekeeping first so a failed save cannot
      // report refusal after making the new bag durable.
      try { await this.touch(now); await this.writeChunks(next, ids); } catch { why = 'save'; }
      if (!why) {
        this.state = next;
        this.tell(a.i, n, next, ids, null, null, { nb: id });
        return;
      }
    }
    this.tell('', n, this.state, ids, ws, why, { nb: id });
  }
  /** A connection left: what it held is put down (at its feet when its old place is taken). */
  leave(a, now = this.clock()) { return this.enqueue(() => (a?.i ? this.sweep(now, Array.isArray(a.s?.p) ? a.s.p : null, a.i) : null)); }
}
