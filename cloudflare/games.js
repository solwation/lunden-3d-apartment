import { GAME_BOARDS as G, BLOCKS, avatarCodeValid } from '../src/config.js';
import { EXTRAS_MAX, extrasValid } from '../src/avatarextras.js';
import { rowKey } from '../src/rowkey.js';
import { mergeScores } from './accounts.js';

// #3356: only Klossar has a live score endpoint. Leave older KV keys untouched.
export const GAMES = ['klossar'];
const ID = /^[A-Za-z0-9-]{6,64}$/;
export const cleanGameName = (name) => typeof name === 'string' ? name.replace(/[\u0000-\u001f<>&"]/g, '').trim().slice(0, 20) : '';
const int = (v, lo, hi) => Number.isInteger(v) && v >= lo && v <= hi;
/** #1585: a complete look code (the players' room `av` digits + `ax` extension, #1136/#1138; the same rules as
 * PlayerRoom's cleanAvatar/cleanAvatarExt) or null. Top-list rows store it so clients can draw a thumbnail. */
export function cleanLook(code) {
  if (typeof code !== 'string' || code.length > 73 + EXTRAS_MAX) return null;
  const m = /^([0-9]+)((?:[a-z][0-9]{1,3})*)(?:_(.*))?$/.exec(code); // #3470: `_` and the extras last
  return m && avatarCodeValid(m[1]) && m[2].length <= 60 && (m[3] === undefined || extrasValid(m[3])) ? code : null;
}
/** #1585: a stored row's public form — the one-way row key instead of the private id, plus the look code if any.
 * Old rows without a look are served without `avatar`. */
export const publicRows = (rows) => Promise.all(rows.map(async ({ id, name, score, updated, avatar }) =>
  ({ key: await rowKey(id), name, score, updated, ...(avatar ? { avatar } : {}) })));

/** The highest score the rules allow for a single-player round, or -1 when the stated round is impossible. */
export function maxScore(game, b) {
  if (!int(b.ms, G.minMs, G.maxMs)) return -1;
  const seconds = b.ms / 1000;
  if (game === 'klossar') {
    if (!int(b.lines, 0, Math.floor(seconds * G.blocks.linesPerSecond))) return -1;
    const pieces = Math.ceil(seconds * G.blocks.piecesPerSecond) + 1, level = 1 + Math.floor(b.lines / BLOCKS.linesPerLevel);
    return Math.floor(b.lines * BLOCKS.lineScores[4] / 4 * level + pieces * BLOCKS.rows * BLOCKS.hardDrop);
  }
  return -1;
}

const byScore = (a, b) => b.score - a.score || (b.name ? 1 : 0) - (a.name ? 1 : 0) || a.updated - b.updated;
export const topRows = (list) => publicRows(mergeScores(list, true).sort(byScore).slice(0, G.top));
export const readBoard = async (kv, game) => (await kv.get(`game:${game}`, 'json')) ?? [];

/** Keep one best row per id. Writes KV only when the row improves, gains a name or changes its look; returns the sorted
 * rows. #1585: a missing or invalid look code is ignored (never refuses the score) and keeps the row's earlier look. */
export async function recordGame(kv, game, { id, name, score, avatar }, now = Date.now()) {
  let list = await readBoard(kv, game);
  const old = list.find((r) => r.id === id), clean = cleanGameName(name);
  const best = Math.max(score, old?.score ?? 0), newName = clean || old?.name || '', look = cleanLook(avatar) || old?.avatar || '';
  if (old && old.score >= score && old.name === newName && (old.avatar || '') === look) return list;
  list = [...list.filter((r) => r.id !== id), { id, name: newName, score: best, updated: old && old.score >= score ? old.updated : now, ...(look ? { avatar: look } : {}) }].sort(byScore).slice(0, G.maxRows);
  await kv.put(`game:${game}`, JSON.stringify(list));
  return list;
}

/** GET/POST /games/:game for the Worker (the generic per-IP write limiter already ran for POST). */
export async function gamesFetch(env, method, game, body, json, fail, h) {
  if (!GAMES.includes(game)) return fail(404, 'not found', h);
  if (method === 'GET') return json(await topRows(await readBoard(env.LUNDEN, game)), 200, h);
  if (method !== 'POST') return fail(405, 'not allowed', h);
  if (!ID.test(body.id ?? '') || !int(body.score, 0, G.maxScore)) return fail(400, 'bad score', h);
  const cap = maxScore(game, body);
  if (cap < 0 || body.score > cap) return fail(400, 'implausible score', h);
  return json(await topRows(await recordGame(env.LUNDEN, game, { id: body.id, name: body.name, score: body.score, avatar: body.avatar })), 200, h);
}
