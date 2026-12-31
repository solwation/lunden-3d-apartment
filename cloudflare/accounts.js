import { accountKey } from '../src/accountkey.js';
import { rowKey } from '../src/rowkey.js';
import { COUNTERS } from '../src/boardcatalog.js';
import { levelsFrom } from '../src/medalcatalog.js';
import { cleanLook } from './games.js';
import { medalsOf, storedRows } from './boards.js';
// One account per player name (#3477). Nothing stored is merged: every browser keeps its own rows (/scores, /boards,
// /games, by player id), and the account is what they add up to each time it is read. So nothing is counted twice, two
// sessions at once never overwrite each other's points, and the old rows are all still there.
//
// Points and counters are summed, best values (COUNTERS[k].best) and /games take the highest, a medal level keeps the
// earliest time any row had it. Anonymous rows are never put together.
//
// POST /account <- { id, name, look?, choice?, place? } -> { score, c, m, look?, place? }
//   score, c   what the account's OTHER rows add up to: the page adds its own on top
//   m          the whole account's medals
//   look       { code, choice, t, own } the look last written by any session; own = by this id. choice: the player picked
//              the face in the mirror (src/olofname.js), else an Olof keeps the portrait
//   place      { x, z, feetY, yaw, pitch, t, own } the place last written
// Without look and place it only reads. The server's clock decides which write is the last. There is no password: whoever
// types a name gets its look, place and points, so nothing else is stored here.
//
// Storage: the DrawingRoom Durable Object, one key per account that has written: 'a:<name key>'.
const ID = /^[A-Za-z0-9-]{6,64}$/, MAX_BODY = 2048;
export const MAX_ACCOUNTS = 2000;

/** The rows of each account as lists; an anonymous row is a list of its own. */
export function groups(rows) {
  const out = new Map();
  for (const r of rows) {
    const key = accountKey(r.name), k = key ? `n:${key}` : `i:${r.id}`;
    if (out.has(k)) out.get(k).push(r); else out.set(k, [r]);
  }
  return [...out.values()];
}

/** /scores and /games rows, one per account: `best` takes the highest score instead of the sum. Name and look are the latest written. */
export function mergeScores(rows, best = false) {
  return groups(rows).map((list) => {
    if (list.length === 1) return list[0];
    const late = [...list].sort((a, b) => b.updated - a.updated), top = [...list].sort((a, b) => b.score - a.score || a.updated - b.updated)[0];
    const avatar = late.find((r) => r.avatar)?.avatar;
    return { id: top.id, name: late[0].name, score: best ? top.score : list.reduce((s, r) => s + r.score, 0),
      updated: best ? top.updated : late[0].updated, ...(avatar ? { avatar } : {}) };
  });
}

export function sumCounters(rows) {
  const c = {};
  for (const r of rows) for (const [k, v] of Object.entries(r.c ?? {})) c[k] = COUNTERS[k]?.best ? Math.max(c[k] ?? 0, v) : (c[k] ?? 0) + v;
  return c;
}

/** The /boards rows of one account as one row. `mt`: the times of levels only the account as a whole has reached. */
export function mergeRows(list, mt = {}) {
  if (list.length === 1) return list[0];
  const late = [...list].sort((a, b) => b.t - a.t), c = sumCounters(list), f = {}, medals = {};
  for (const r of list) {
    for (const [k, t] of Object.entries(r.f ?? {})) f[k] = Math.min(f[k] ?? t, t);
    for (const [id, times] of Object.entries(medalsOf(r))) times.forEach((t, i) => { (medals[id] ??= [])[i] = Math.min(medals[id][i] ?? t, t); });
  }
  for (const [id, level] of Object.entries(levelsFrom(c))) {
    const times = medals[id] ??= [];
    for (let i = times.length; i < level; i++) times[i] = mt[id]?.[i] ?? late[0].t;
  }
  const avatar = late.find((r) => r.avatar)?.avatar;
  return { id: late[0].id, name: late[0].name, c, f, mt: medals, t: late[0].t, ...(avatar ? { avatar } : {}) };
}

const accountOf = (storage, key) => storage.get(`a:${key}`);

/** Every /boards row, one per account. */
export async function accountRows(storage) {
  const kept = new Map([...(await storage.list({ prefix: 'a:' })).values()].map((a) => [a.key, a.mt]));
  return groups(await storedRows(storage)).map((list) => mergeRows(list, kept.get(accountKey(list[0].name))));
}

/** The medals of the account a player id belongs to. Levels reached only together get their time here, once. */
export async function accountMedals(storage, id, name = '', now = Date.now()) {
  const rows = await storedRows(storage), own = rows.find((r) => r.id === id), key = accountKey(name) || accountKey(own?.name);
  if (!key) return medalsOf(own);
  const list = rows.filter((r) => accountKey(r.name) === key || r.id === id);
  if (list.length < 2) return medalsOf(list[0]);
  const old = await accountOf(storage, key), mt = { ...(old?.mt ?? {}) }, had = {};
  for (const r of list) for (const [m, times] of Object.entries(medalsOf(r))) had[m] = Math.max(had[m] ?? 0, times.length);
  let fresh = false;
  for (const [m, level] of Object.entries(levelsFrom(sumCounters(list)))) {
    for (let i = had[m] ?? 0; i < level; i++) if (!mt[m]?.[i]) { mt[m] = [...(mt[m] ?? [])]; mt[m][i] = now; fresh = true; }
  }
  if (fresh) await write(storage, key, { ...old, mt }, now);
  return medalsOf(mergeRows(list, mt));
}

async function write(storage, key, account, now) {
  if (!await accountOf(storage, key)) {
    const all = [...(await storage.list({ prefix: 'a:' })).values()];
    if (all.length >= MAX_ACCOUNTS) await storage.delete(`a:${all.sort((a, b) => a.t - b.t)[0].key}`); // the longest silent one makes room
  }
  await storage.put(`a:${key}`, { ...account, key, t: now });
}

const num = (v, lo, hi) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
const round = (v) => Math.round(v * 1000) / 1000;
export function cleanPlace(p) {
  if (!p || typeof p !== 'object' || !num(p.x, -2000, 2000) || !num(p.z, -2000, 2000) || !num(p.feetY, -50, 500) || !num(p.yaw, -1000, 1000) || !num(p.pitch, -1.6, 1.6)) return null;
  return { x: round(p.x), z: round(p.z), feetY: round(p.feetY), yaw: round(p.yaw % (2 * Math.PI)), pitch: round(p.pitch) };
}

/** POST /account for the Worker (the per-IP write limiter already ran). scores: the /scores rows. */
export async function accountFetch(request, storage, scores, json, fail, h, now = Date.now()) {
  if (request.method !== 'POST') return fail(405, 'not allowed', h);
  if (!storage) return fail(503, 'account storage unavailable', h);
  const text = await request.text();
  if (text.length > MAX_BODY) return fail(413, 'too big', h);
  let body;
  try { body = JSON.parse(text); } catch { return fail(400, 'bad json', h); }
  const key = accountKey(body?.name);
  if (!key || typeof body.id !== 'string' || !ID.test(body.id)) return fail(400, 'bad account post', h);
  const m = await accountMedals(storage, body.id, body.name, now);
  const code = cleanLook(body.look), place = cleanPlace(body.place), by = await rowKey(body.id);
  let account = await accountOf(storage, key);
  if (code || place) {
    account = { ...account, ...(code ? { look: { code, choice: body.choice === true, t: now, by } } : {}), ...(place ? { place: { ...place, t: now, by } } : {}) };
    await write(storage, key, account, now);
  }
  const others = (list) => list.filter((r) => r.id !== body.id && accountKey(r.name) === key);
  const mine = (v) => { if (!v) return undefined; const { by: who, ...rest } = v; return { ...rest, own: who === by }; };
  return json({ score: others(scores).reduce((s, r) => s + r.score, 0), c: sumCounters(others(await storedRows(storage))), m,
    look: mine(account?.look), place: mine(account?.place) }, 200, h);
}
