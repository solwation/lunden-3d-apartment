import { playerLocalStorage as localStorage, playerSessionStorage as sessionStorage, profiles } from './playerprofiles.js';
import { accountKey } from './accountkey.js';
import { hasMirrorChoice } from './olofname.js';
import { setAccountBase } from './stats.js';
import { cloudUrl } from './cloud.js';
import { ACCOUNT as A } from './config.js';

// One account per player name (#3477). The Worker (cloudflare/accounts.js) adds up what every browser with the name has sent
// and keeps the look and the place written last. A page that starts a new visit takes those over; a visit that is already
// going on is never moved or changed by another one. Points: this browser keeps and sends only its own, and shows them on
// top of what the others have (stats.js setAccountBase). Offline the last known sum and the browser's own look are used.
//
// A new visit = a new tab, or another player picked. A reload of the same tab carries on (the mark in sessionStorage).
const RECORD = 'lunden.account', MARK = 'lunden.accountVisit', LOOK = 'lunden.avatar', CHOICE = 'lunden.avatar.faceChoice';
const read = (store, k) => { try { return store.getItem(k); } catch { return null; } };
const write = (store, k, v) => { try { if (v === null) store.removeItem(k); else store.setItem(k, v); } catch { /* blocked or full */ } };
const tab = () => { try { return globalThis.sessionStorage; } catch { return null; } }; // not the player's own: the mark is the tab's
const PLACE = ['x', 'z', 'feetY', 'yaw', 'pitch'];
const goodPlace = (p) => !!p && PLACE.every((k) => Number.isFinite(p[k]));

export class Account {
  constructor({ url = cloudUrl(), fetch = globalThis.fetch?.bind(globalThis), beacon = globalThis.navigator?.sendBeacon?.bind(globalThis.navigator) } = {}) {
    Object.assign(this, { url, fetchFn: fetch, beacon, key: '', name: '', record: null, place: null, sentPlace: null, sentAt: 0, sentLook: null, late: false, synced: false, hasLook: false, busy: null, medals: null });
  }

  get on() { return !!this.url && !!this.fetchFn && !!this.key; }
  get id() { return read(localStorage, 'lunden.playerId'); }
  look() { return read(localStorage, LOOK); }
  chosen(code = this.look()) { return hasMirrorChoice(this.name, code, read(localStorage, CHOICE)); }

  use(name) {
    this.name = String(name ?? ''); this.key = accountKey(name);
    let r = null; try { r = JSON.parse(read(localStorage, RECORD)); } catch { /* broken: start over */ }
    this.record = this.key && r?.key === this.key ? r : { key: this.key, look: 0, place: 0 };
    setAccountBase(this.record);
  }

  /** Wait for the answer at the page's start, ACCOUNT.timeout ms from now at most: the page's own loading must not use the time up.
   * An answer after that brings the points only; its look and place wait for the next visit. */
  async ready(started) {
    let timer; await Promise.race([started, new Promise((r) => { timer = setTimeout(r, A.timeout); })]);
    clearTimeout(timer); this.late = true;
  }

  /** At the page's start, before anything reads the saved look and place. */
  async start(name = read(localStorage, 'lunden.name')) {
    this.use(name);
    const visit = profiles?.id ?? this.id, fresh = read(tab(), MARK) !== visit;
    write(tab(), MARK, visit);
    this.hasLook = false; this.synced = this.on && await this.post({}, fresh);
    this.sentLook = this.hasLook ? this.look() : null; // an account without a look gets this browser's
    return this;
  }

  /** The start screen's first name: the account's look and place, or null for either. */
  async login(name) {
    this.use(name); this.place = null; this.late = false;
    const before = this.look();
    this.hasLook = false; this.synced = this.on && await this.post({}, true);
    this.late = true;
    const look = this.look();
    this.sentLook = this.hasLook ? look : null;
    return { look: look !== before ? look : null, place: this.place };
  }

  keep() { write(localStorage, RECORD, JSON.stringify(this.record)); }

  take(answer, fresh) {
    if (this.late) fresh = false;
    const { look, place } = answer, r = this.record;
    Object.assign(r, { score: Math.max(0, Number(answer.score) || 0), c: answer.c && typeof answer.c === 'object' ? answer.c : {} });
    if (fresh && look?.code && look.t > (r.look ?? 0) && !look.own) {
      write(localStorage, LOOK, look.code);
      write(localStorage, CHOICE, look.choice ? JSON.stringify({ name: this.name, code: look.code }) : null);
    }
    if (fresh && goodPlace(place) && place.t > (r.place ?? 0) && !place.own) {
      this.place = this.sentPlace = Object.fromEntries(PLACE.map((k) => [k, place[k]]));
      write(sessionStorage, 'lunden.session', null); // this tab's older place
    }
    // What another visit writes from now on is for the next one, so it stays unseen here (r.look / r.place).
    if (look && (fresh || look.own)) r.look = look.t;
    if (place && (fresh || place.own)) r.place = place.t;
    this.medals = answer.m; this.hasLook = !!look;
    this.keep();
    setAccountBase(r);
    this.onMedals?.(answer.m);
  }

  async post(extra, fresh = false) {
    const key = this.key, ctl = typeof AbortController === 'function' ? new AbortController() : null, timer = setTimeout(() => ctl?.abort(), A.abort);
    try {
      const r = await this.fetchFn(`${this.url}/account`, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: this.body(extra), signal: ctl?.signal });
      if (!r.ok) return false;
      const answer = await r.json();
      if (key !== this.key) return false; // another name meanwhile
      this.take(answer, fresh);
      return true;
    } catch { return false; } finally { clearTimeout(timer); }
  }

  body(extra) { return JSON.stringify({ id: this.id, name: this.name, ...extra }); }

  /** What has changed since the last write: the look at once, the place when it has moved ACCOUNT.move metres. */
  changes(place) {
    const out = {}, code = this.look();
    if (code && code !== this.sentLook) Object.assign(out, { look: code, choice: this.chosen(code) });
    if (goodPlace(place) && !(this.sentPlace && Math.hypot(place.x - this.sentPlace.x, place.z - this.sentPlace.z, place.feetY - this.sentPlace.feetY) < A.move))
      out.place = Object.fromEntries(PLACE.map((k) => [k, place[k]]));
    return out;
  }

  /** Called every few seconds with the place while a visit is on (null otherwise), and with `leaving` when the page goes away. */
  async tick(place, leaving = false) {
    if (!this.on) return;
    if (this.sentLook === null && !this.synced) this.sentLook = this.look(); // offline at the start: a new browser's default look must not replace the account's
    const now = Date.now(), changes = this.changes(place);
    if (!leaving && !changes.look && now - this.sentAt < A.every) return;
    if (!Object.keys(changes).length && (leaving || now - this.sentAt < A.refresh)) return;
    const sent = () => { this.sentAt = now; if (changes.look) this.sentLook = changes.look; if (changes.place) this.sentPlace = changes.place; };
    if (leaving) { if (this.beacon?.(`${this.url}/account`, new Blob([this.body(changes)], { type: 'text/plain' }))) sent(); return; }
    if (this.busy) return;
    this.busy = this.post(changes).then((ok) => { if (ok) sent(); else this.sentAt = now; }).finally(() => { this.busy = null; });
    await this.busy;
  }
}

export const account = new Account();
const started = account.start().catch(() => account); // asked for as soon as the page's modules are in
export const accountReady = () => account.ready(started);
