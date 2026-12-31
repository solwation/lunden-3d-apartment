import { reportsFetch } from './reports.js';
import { beerShelfFetch } from './beershelf.js';
import { youtubeSearchFetch, cinemaPostersFetch } from './youtubesearch.js';
import { playroomPostersFetch } from './playroomposters.js';
import { layoutFetch } from './layout.js';
import { crashFetch } from './crash.js';
import { GAMES, gamesFetch, cleanLook, publicRows } from './games.js';
import { PlayerRoom, refuse, CLOSE } from './players.js';
import { boardsFetch } from './boards.js';
import { accountKey } from '../src/accountkey.js';
import { accountFetch, mergeScores } from './accounts.js';
export { PlayerRoom };
// Kv. Lunden L1007 — the shared world (#178, #119): a small Cloudflare Worker with one KV namespace (binding
// LUNDEN). It keeps the drawings taped up in the flat, and the sheet on the Sovrum 3 desk,
// so visitors find things they didn't make themselves. Writing is open (there is no secret a public page could
// keep), so the damage is kept small here: CORS only for the site (+ localhost), JPEG/PNG only, size caps, a
// cap on how many there are, and a per-IP write limit.
//
//   GET    /drawings              → [{ id, surface, level, pos, normal, rot, time, updated, up? }] (up: on a ceiling)
//   GET    /drawings/:id          → the image (image/jpeg or image/png)
//   PUT    /drawings/:id          ← { surface, level, pos, normal, rot, time, updated, image?: data URL }
//   DELETE /drawings/:id
//   GET    /paper                 → { image, updated } (or 404)
//   PUT    /paper                 ← { image: data URL, updated }
//   GET    /scores                → [{ key, name, score, updated, avatar? }] the top SCORE_TOP (#198; #1585: key = rowKey(id), a
//                                  one-way public row key — the private id is never returned; avatar = the row's look code)
//   POST   /scores                ← { id, name, score, avatar? } — one stored row per player id, listed as one row per name (#3477) (an opaque identity, today the browser's
//                                  local UUID; an invalid avatar is ignored and keeps the row's old look); a score can't grow faster than
//                                  SCORE_RATE per minute since that row's last post (SCORE_START for a new row). name '' = "Anonym" (#677;
//                                  an anonymous post never strips the name of an existing row; equal points: named first)
//   GET    /boards                → { lists: { <id>: [{ key, name, value, updated, avatar? }] } } alternative top lists (#1710, boards.js; DrawingRoom storage, not KV)
//   POST   /boards                ← { id, name, c: { counter: n }, avatar? } the player's stats counters, <= 1 write per player per 30 s, rate-capped per counter
//   POST   /account               ← { id, name, look?, choice?, place? } → { score, c, m, look?, place? } the account of a name (#3477, accounts.js; DrawingRoom storage)
//   GET    /games/:game           → [{ key, name, score, updated, avatar? }] the top 10 of klossar (#1577, games.js)
//   POST   /games/:game           ← { id, name, score, ms, lines, avatar? } klossar only: one best row per id and
//                                  game, bounded by what the rules allow in ms
//   PUT    /presence/:id          ← { name, score } (name '' = anonymous) → { count, names, players, anon }; GET /presence the same without joining
//   GET    /cinema/posters        → { day, items: [{ id, title, channel }], stale } the BIO's daily YouTube film posters (#1575, youtubesearch.js)
//   GET    /playroom/posters      → { day, rooms: { hall, spel, biljard: [{ src, w, h, title, artist, licence, licenceUrl, page }] }, stale } the
//                                  playhouse's daily Wikimedia Commons posters (#1670, playroomposters.js)
//   POST   /crash                 ← a crash report from the game (#629, cloudflare/crash.js); GET /crash, /crash/:id read them (admin token)
//   GET    /players               WebSocket upgrade → the PlayerRoom Durable Object (#666, cloudflare/players.js): other players as ghosts
//   DELETE /admin/:what           (what = drawings | paper | scores | games | crash | players | all; /admin/scores?id=<id or name>: one row) with "Authorization: Bearer <ADMIN_TOKEN>"
//   PUT    /admin/players         switch the players' room on again after the brake; GET /admin/players: its month's count
//                                  — the emergency brake; ADMIN_TOKEN is a Worker secret (cloudflare/setup.sh sets one)
//
// KV keys: 'drawings' (the metadata list), 'drawing:<id>' (image bytes, metadata { type }), 'paper' (JSON),
// 'scores' (all rows { id, name, score, updated, avatar? }, the best MAX_SCORES), 'game:<game>' (#1577: the same rows per computer game), 'presence:<id>' (short-lived visitors), 'cinema-posters' (#1575: the last good poster day), 'playroom-posters' (#1670: the last vetted Commons pool).
// Cat photos are personal and stay in each visitor's browser (#211).

// Same compact appearance validation as the existing multiplayer protocol (games.js cleanLook, #1585).
const presenceAvatar = cleanLook;

const ORIGINS = [/^https:\/\/solwation\.github\.io$/, /^http:\/\/localhost(:\d+)?$/, /^http:\/\/127\.0\.0\.1(:\d+)?$/];
const MAX_IMAGE = 300 * 1024;  // bytes per image
const MAX_DRAWINGS = 100;
const DRAWING_TTL = 24 * 60 * 60 * 1000;
const WRITES_PER_MINUTE = 30;  // per IP (per Worker instance; add a LIMITER rate-limit binding for a global one)
const SURFACES = ['wall', 'fridge', 'freezer'];
const SCORE_TOP = 10, MAX_SCORES = 500, SCORE_RATE = 600, SCORE_START = 3000; // points per minute / a new row's first post
const ID = /^[A-Za-z0-9-]{6,64}$/;

const recent = new Map(); // ip → [timestamps] (this isolate only)
// #666: a refusal the players' room gave (month cap / switched off), remembered by this isolate so retries cost no
// Durable Object request: { code, until }.
let playersBlock = null;
const nextMonth = () => { const d = new Date(Date.now()); return Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1); };
const playerRoom = (env) => env.PLAYERS.get(env.PLAYERS.idFromName('world'));
const isAdmin = (request, env) => !!env.ADMIN_TOKEN && request.headers.get('Authorization') === `Bearer ${env.ADMIN_TOKEN}`;

function cors(origin) {
  const ok = origin && ORIGINS.some((r) => r.test(origin));
  return ok ? { 'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Methods': 'GET, PUT, POST, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization', 'Access-Control-Max-Age': '86400', Vary: 'Origin' } : { Vary: 'Origin' };
}

const json = (data, status, h) => new Response(JSON.stringify(data), { status, headers: { ...h, 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const fail = (status, msg, h) => json({ error: msg }, status, h);

/** A data URL → { bytes, type } if it is a JPEG or PNG within MAX_IMAGE, else null. */
function decodeImage(url) {
  const m = /^data:(image\/(?:jpeg|png));base64,([A-Za-z0-9+/=]+)$/.exec(url ?? '');
  if (!m || m[2].length > (MAX_IMAGE * 4) / 3 + 4) return null;
  let bin;
  try { bin = atob(m[2]); } catch { return null; }
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const jpeg = bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff;
  const png = bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47;
  if (!(m[1] === 'image/jpeg' ? jpeg : png) || bytes.length > MAX_IMAGE) return null;
  return { bytes, type: m[1] };
}

const num = (v, lo = -1e4, hi = 1e4) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
const vec = (v) => Array.isArray(v) && v.length === 3 && v.every((x) => num(x, -1000, 1000));

/** Only the known fields, checked (no user text is stored for drawings). */
function drawingMeta(id, b) {
  if (!SURFACES.includes(b.surface) || !vec(b.pos) || !vec(b.normal) || !num(b.rot, -1, 1) || !num(b.level ?? 0, 0, 1)
    || !num(b.time, 1e12, 1e13) || !num(b.updated, 1e12, 1e13)) return null;
  if (b.up !== undefined && !vec(b.up)) return null;
  return { id, surface: b.surface, level: b.level ?? 0, pos: b.pos, normal: b.normal, rot: b.rot, time: b.time, updated: b.updated, ...(b.up ? { up: b.up } : {}) };
}

async function limited(request, env) {
  const ip = request.headers.get('CF-Connecting-IP') ?? 'local';
  if (env.LIMITER) { const { success } = await env.LIMITER.limit({ key: ip }); return !success; }
  const now = Date.now(), list = (recent.get(ip) ?? []).filter((t) => now - t < 60000);
  list.push(now);
  recent.set(ip, list);
  if (recent.size > 5000) recent.clear();
  return list.length > WRITES_PER_MINUTE;
}

async function getList(env, key) { return (await env.LUNDEN.get(key, 'json')) ?? []; }

async function image(env, key, h) {
  const { value, metadata } = await env.LUNDEN.getWithMetadata(key, 'arrayBuffer');
  if (!value) return fail(404, 'not found', h);
  return new Response(value, { headers: { ...h, 'Content-Type': metadata?.type ?? 'image/jpeg', 'Cache-Control': 'public, max-age=300' } });
}

const worker = {
  async fetch(request, env) {
    const h = cors(request.headers.get('Origin'));
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
    const url = new URL(request.url), parts = url.pathname.split('/').filter(Boolean), [what, id] = parts;
    const m = request.method;
    const reportV3=what==='reports'&&id==='v3'&&parts.length===3; // #1841: explicit new-write route; older Workers reject before storing any image
    if (!reportV3 && (parts.length > 2 || (id !== undefined && !ID.test(id) && what !== 'admin'))) return fail(404, 'not found', h);
    if (what === 'report-session' || what === 'reports') return reportsFetch(request, env, h, limited);
    if (what === 'beer-shelf' && !id) return beerShelfFetch(request, env, h);
    if (what === 'youtube-search' && !id) {
      if (await limited(request, env)) return fail(429, 'too many requests', h);
      return youtubeSearchFetch(request, env, h);
    }
    if (what === 'cinema' && id === 'posters') { // #1575: the BIO's daily film posters (KV-cached day list, see youtubesearch.js)
      if (await limited(request, env)) return fail(429, 'too many requests', h);
      return cinemaPostersFetch(request, env, h);
    }
    if (what === 'playroom' && id === 'posters') { // #1670: the playhouse's daily Commons posters (KV-cached pool, see playroomposters.js)
      if (await limited(request, env)) return fail(429, 'too many requests', h);
      return playroomPostersFetch(request, env, h);
    }
    if (what === 'crash') return crashFetch(request, env, h, id); // #629
    if (what === 'players' && !id) { // #666: only a WebSocket from the site (a request without Origin is not a browser page)
      const origin = request.headers.get('Origin');
      if (!env.PLAYERS) return fail(404, 'not found', h);
      if (origin && !ORIGINS.some((r) => r.test(origin))) return fail(403, 'origin', h);
      if (request.headers.get('Upgrade') !== 'websocket') return fail(426, 'websocket only', h);
      if (playersBlock && Date.now() < playersBlock.until) return refuse(playersBlock.code, 'blocked');
      const r = await playerRoom(env).fetch(request);
      const code = Number(r.headers.get('X-Refused'));
      if (code === CLOSE.cap) playersBlock = { code, until: nextMonth() };
      else if (code === CLOSE.off) playersBlock = { code, until: Date.now() + 5 * 60_000 };
      return r;
    }
    if (what === 'admin' && env.PLAYERS && (id === 'players' || (id === 'all' && m === 'DELETE'))) { // the brake covers the room too (#666)
      if (!isAdmin(request, env)) return fail(403, 'no', h);
      const r = await playerRoom(env).fetch(new Request('https://players/admin', { method: m === 'PUT' || m === 'DELETE' ? m : 'GET' }));
      playersBlock = m === 'DELETE' ? { code: CLOSE.off, until: Date.now() + 5 * 60_000 } : m === 'PUT' ? null : playersBlock;
      if (id === 'players') return json(await r.json(), 200, h);
    }
    if (what === 'boards' && !id) { // #1710: alternative top lists live in the DrawingRoom's own storage (cloudflare/boards.js), not KV
      if (m === 'POST' && !env.boardStorage && await limited(request, env)) return fail(429, 'too many writes', h);
      if (!env.boardStorage && env.DRAWINGS) return env.DRAWINGS.get(env.DRAWINGS.idFromName('shared')).fetch(request);
      return boardsFetch(request, env, m, json, fail, h);
    }
    if (what === 'account' && !id) { // #3477: one account per name, in the same storage as the boards
      if (m === 'POST' && !env.boardStorage && await limited(request, env)) return fail(429, 'too many writes', h);
      if (!env.boardStorage && env.DRAWINGS) return env.DRAWINGS.get(env.DRAWINGS.idFromName('shared')).fetch(request);
      return accountFetch(request, env.boardStorage, m === 'POST' ? await getList(env, 'scores') : [], json, fail, h);
    }
    // One authority for drawing metadata: KV read/modify/write loses concurrent moves.
    if (env.DRAWINGS && (what === 'furniture' || what === 'drawings' || (what === 'admin' && (id === 'all' || id === 'drawings')))) {
      return env.DRAWINGS.get(env.DRAWINGS.idFromName('shared')).fetch(request);
    }
    if (what === 'furniture') {
      if (m === 'PUT' && await limited(request, env)) return fail(429, 'too many writes', h);
      if (!env.layoutStorage) return fail(503, 'layout storage unavailable', h);
      return layoutFetch(request, env.layoutStorage, h);
    }
    if (m === 'PUT' || m === 'DELETE' || m === 'POST') {
      if (await limited(request, env)) return fail(429, 'too many writes', h);
    }
    let body = null;
    if ((m === 'PUT' || m === 'POST') && !(what === 'presence' && id)) {
      const len = Number(request.headers.get('Content-Length') ?? 0);
      if (len > MAX_IMAGE * 1.5) return fail(413, 'too big', h);
      try { body = await request.json(); } catch { return fail(400, 'bad json', h); }
      if (!body || typeof body !== 'object') return fail(400, 'bad body', h);
    }

    if (what === 'presence') {
      // Visitors online (#424). Named players are listed once per name (best score), anonymous ones (#677: name '') one by
      // one as { name: '', score }; `names` holds the named ones only and `anon` counts the anonymous.
      const list = async () => {
        let count = 0, anon = 0, cursor;
        const names = [], players = [];
        do {
          const page = await env.LUNDEN.list({ prefix: 'presence:', ...(cursor ? { cursor } : {}) });
          count += page.keys.length;
          for (const k of page.keys) {
            const raw = await env.LUNDEN.get(k.name);
            if (!raw) continue;
            let parsed = null;
            try { parsed = JSON.parse(raw); } catch { if (typeof raw === 'string' && raw.trim()) parsed = { name: raw.trim() }; }
            if (!parsed || typeof parsed !== 'object') continue;
            const s = Number.isFinite(parsed.score) ? Number(parsed.score) : 0;
            const avatar = presenceAvatar(parsed.avatar), look = avatar ? { avatar } : {};
            if (!parsed.name) { anon++; players.push({ name: '', score: s, ...look }); continue; }
            const pEntry = players.find((p) => p.name && accountKey(p.name) === accountKey(parsed.name)); // #3477: one line per account
            if (!pEntry) names.push(parsed.name);
            if (!pEntry) players.push({ name: parsed.name, score: s, ...look });
            else if (s > pEntry.score) { pEntry.score = s; delete pEntry.avatar; Object.assign(pEntry, look); }
          }
          cursor = page.list_complete ? '' : page.cursor;
        } while (cursor);
        return json({ count, names, players, anon }, 200, h);
      };
      if (m === 'GET' && !id) return list();
      if (m === 'PUT' && id) {
        let name = '', score = 0, avatar = null;
        try {
          const b = await request.json();
          avatar = presenceAvatar(b?.avatar);
          if (b?.name && typeof b.name === 'string') name = b.name.replace(/[\u0000-\u001f<>&"]/g, '').trim().slice(0, 30);
          if (Number.isFinite(b?.score)) score = Math.max(0, Math.min(3000, Number(b.score) | 0));
        } catch { /* empty body or non-json */ }
        await env.LUNDEN.put(`presence:${id}`, JSON.stringify({ name, score, ...(avatar ? { avatar } : {}), t: Date.now() }), { expirationTtl: 120 });
        return list();
      }
    }

    if (what === 'drawings') {
      if (m === 'GET' && !id) return json(await getList(env, 'drawings'), 200, h);
      if (m === 'GET') {
        if (!(await getList(env, 'drawings')).some((d) => d.id === id)) return fail(404, 'not found', h);
        return image(env, `drawing:${id}`, h);
      }
      if (m === 'PUT' && id) {
        const meta = drawingMeta(id, body);
        if (!meta) return fail(400, 'bad drawing', h);
        const list = await getList(env, 'drawings'), old = list.find((d) => d.id === id);
        const expired = !old && await env.expiredDrawing?.(id);
        if (expired && meta.updated <= expired.updated) return fail(410, 'drawing expired', h);
        if (!old && list.length >= MAX_DRAWINGS) return fail(409, 'full', h);
        if (old && old.updated > meta.updated) return json(old, 200, h); // older news: the newer one stays
        // Replaying an acknowledged request must not extend its lifetime.
        if (old && old.updated === meta.updated && ['surface', 'level', 'pos', 'normal', 'rot', 'up'].every((k) => JSON.stringify(old[k]) === JSON.stringify(meta[k]))) return json(old, 200, h);
        meta.expiresAt = Date.now() + DRAWING_TTL;
        meta.revision = (old?.revision ?? 0) + 1; // distinguish moves in the same millisecond
        if (!old) {
          const img = decodeImage(body.image);
          if (!img) return fail(400, 'bad image', h);
          await env.LUNDEN.put(`drawing:${id}`, img.bytes, { metadata: { type: img.type } });
        }
        await env.LUNDEN.put('drawings', JSON.stringify([...list.filter((d) => d.id !== id), meta]));
        return json(meta, 200, h);
      }
      if (m === 'DELETE' && id) {
        const list = await getList(env, 'drawings');
        await env.LUNDEN.put('drawings', JSON.stringify(list.filter((d) => d.id !== id)));
        await env.LUNDEN.delete(`drawing:${id}`);
        return json({ ok: true }, 200, h);
      }
    }

    if (what === 'paper' && !id) {
      if (m === 'GET') { const p = await env.LUNDEN.get('paper', 'json'); return p ? json(p, 200, h) : fail(404, 'none', h); }
      if (m === 'PUT') {
        if (!decodeImage(body.image) || !num(body.updated, 1e12, 1e13)) return fail(400, 'bad paper', h);
        const old = await env.LUNDEN.get('paper', 'json');
        if (old && old.updated > body.updated) return json({ updated: old.updated }, 200, h);
        await env.LUNDEN.put('paper', JSON.stringify({ image: body.image, updated: body.updated }));
        return json({ updated: body.updated }, 200, h);
      }
    }

    if (what === 'games' && id) return gamesFetch(env, m, id, body, json, fail, h); // #1577

    if (what === 'scores' && !id) {
      const byScore = (a, b) => b.score - a.score || (b.name ? 1 : 0) - (a.name ? 1 : 0); // equal points: the named first (#677)
      const top = (l) => publicRows(mergeScores(l).sort(byScore).slice(0, SCORE_TOP)); // #3477: one row per name; #1585: { key, name, score, updated, avatar? }, never the id
      if (m === 'GET') return json(await top(await getList(env, 'scores')), 200, h);
      if (m === 'POST') {
        const name = typeof body.name === 'string' ? body.name.replace(/[\u0000-\u001f<>&"]/g, '').trim().slice(0, 20) : '';
        if (!ID.test(body.id ?? '') || !Number.isInteger(body.score) || body.score < 0 || body.score > 1e7) return fail(400, 'bad score', h);
        let list = await getList(env, 'scores');
        const now = Date.now(), old = list.find((r) => r.id === body.id);
        const cap = old ? old.score + SCORE_RATE * ((now - old.updated) / 60000 + 1) : SCORE_START;
        const score = Math.max(Math.min(body.score, Math.floor(cap)), old?.score ?? 0); // not faster than anyone can play
        const avatar = cleanLook(body.avatar) || old?.avatar || ''; // #1585: a missing/invalid look is ignored, never refuses the score
        list = [...list.filter((r) => r.id !== body.id), { id: body.id, name: name || old?.name || '', score, updated: now, ...(avatar ? { avatar } : {}) }]; // #677: an anonymous post never strips a name
        list.sort(byScore);
        await env.LUNDEN.put('scores', JSON.stringify(list.slice(0, MAX_SCORES)));
        return json(await top(list), 200, h);
      }
    }

    if (what === 'admin' && m === 'DELETE') {
      if (!env.ADMIN_TOKEN || request.headers.get('Authorization') !== `Bearer ${env.ADMIN_TOKEN}`) return fail(403, 'no', h);
      const all = id === 'all';
      if (all || id === 'drawings') { for (const d of await getList(env, 'drawings')) await env.LUNDEN.delete(`drawing:${d.id}`); await env.LUNDEN.delete('drawings'); }
      if (all || id === 'paper') await env.LUNDEN.delete('paper');
      if (id === 'crash') { // crash reports (#629): cleared on their own, not by 'all'
        let cursor;
        do {
          const page = await env.LUNDEN.list({ prefix: 'crash', ...(cursor ? { cursor } : {}) });
          for (const k of page.keys) await env.LUNDEN.delete(k.name);
          cursor = page.list_complete ? '' : page.cursor;
        } while (cursor);
      }
      const one = url.searchParams.get('id');
      if (id === 'scores' && one) await env.LUNDEN.put('scores', JSON.stringify((await getList(env, 'scores')).filter((r) => r.id !== one && r.name !== one)));
      else if (all || id === 'scores') await env.LUNDEN.delete('scores');
      if (id === 'games') for (const g of GAMES) await env.LUNDEN.delete(`game:${g}`); // #1577
      return json({ ok: true }, 200, h);
    }
    return fail(404, 'not found', h);
  },
};

export default worker;

// Import the existing metadata once; images remain in LUNDEN KV. All clients,
// including old builds and admin requests, use this same serialized authority.
export class DrawingRoom {
  constructor(ctx, env) { this.ctx = ctx; this.env = env; }

  async expire() {
    const storage = this.ctx.storage, now = Date.now();
    const list = await storage.get('drawings') ?? [];
    const next = [];
    let changed = false;
    for (const d of list) {
      // Existing drawings get a full day when this policy is first enabled.
      if (!Number.isFinite(d.expiresAt)) { d.expiresAt = now + DRAWING_TTL; changed = true; }
      if (d.expiresAt <= now) {
        await storage.put(`expired:${d.id}`, { updated: d.updated });
        await this.env.LUNDEN.delete(`drawing:${d.id}`);
        changed = true;
      } else next.push(d);
    }
    if (changed) await storage.put('drawings', next);
  }

  async scheduleExpiry() {
    const list = await this.ctx.storage.get('drawings') ?? [];
    if (list.length) await this.ctx.storage.setAlarm(Math.min(...list.map((d) => d.expiresAt)));
    else await this.ctx.storage.deleteAlarm();
  }

  alarm() {
    return this.ctx.blockConcurrencyWhile(async () => {
      await this.expire();
      await this.scheduleExpiry();
    });
  }

  fetch(request) {
    return this.ctx.blockConcurrencyWhile(async () => {
      const storage = this.ctx.storage, kv = this.env.LUNDEN;
      if (new URL(request.url).pathname.startsWith('/reports')) {
        return worker.fetch(request, { ...this.env, DRAWINGS: undefined, PLAYERS: undefined, reportStorage: storage, reportForwarded: true });
      }
      if (new URL(request.url).pathname === '/boards' || new URL(request.url).pathname === '/account') {
        return worker.fetch(request, { ...this.env, DRAWINGS: undefined, PLAYERS: undefined, boardStorage: storage });
      }
      if (new URL(request.url).pathname === '/furniture') {
        return worker.fetch(request, { ...this.env, DRAWINGS: undefined, PLAYERS: undefined, layoutStorage: storage });
      }
      if (await storage.get('drawings') === undefined) {
        await storage.put('drawings', await kv.get('drawings', 'json') ?? []);
      }
      await this.expire();
      const LUNDEN = {
        get: async (key, type) => key === 'drawings' ? await storage.get(key) : kv.get(key, type),
        put: async (key, value, options) => key === 'drawings' ? storage.put(key, JSON.parse(value)) : kv.put(key, value, options),
        delete: async (key) => key === 'drawings' ? storage.put(key, []) : kv.delete(key),
        getWithMetadata: (...args) => kv.getWithMetadata(...args),
      };
      const response = await worker.fetch(request, { ...this.env, DRAWINGS: undefined, PLAYERS: undefined, LUNDEN,
        expiredDrawing: (id) => storage.get(`expired:${id}`) });
      await this.scheduleExpiry();
      return response;
    });
  }
}
