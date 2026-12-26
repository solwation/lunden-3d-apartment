// Run the Worker locally without Cloudflare (tests, tools/cloudtest.html): an in-memory KV, plain Node ≥ 18.
//   node cloudflare/dev.mjs [port=8144] [admin token, default 'testtoken']
// (the default is what tools/cloudtest.html and resettest.html send to wipe the Worker between runs, #635)
// then open the site with &cloud=http://localhost:8144
import http from 'node:http';
import { readFileSync } from 'node:fs';
import worker, { PlayerRoom } from './worker.js';
import { installRuntime, fakeNamespace, bridge } from './devws.mjs';

installRuntime(); // WebSocketPair, 101 responses (#666)

// #3329: the rooms measure gaps with Date.now() (life.js `slow`, roomboule.js `busy`, rate limits) and assume time never runs
// backwards, as on Cloudflare. Here the host's wall clock may: WSL2 steps it back about 1.6 s every half minute to correct its
// drift, and a step between two messages made a room refuse a batch or a throw as too early. The local Worker's clock follows
// the monotonic clock from the wall-clock time it started at.
const wallAtStart = Date.now() - performance.now();
Date.now = () => Math.floor(wallAtStart + performance.now());

const port = Number(process.argv[2] ?? 8144);
const store = new Map();
const LUNDEN = {
  async get(k, type) { const e = store.get(k); if (!e) return null; return type === 'json' ? JSON.parse(e.v) : e.v; },
  async getWithMetadata(k) { const e = store.get(k); return { value: e ? e.v : null, metadata: e?.meta ?? null }; },
  async put(k, v, opts = {}) { store.set(k, { v: typeof v === 'string' ? v : v.buffer.slice(v.byteOffset, v.byteOffset + v.byteLength), meta: opts.metadata }); },
  async delete(k) { store.delete(k); },
  async list(opts = {}) {
    const prefix = opts.prefix ?? '';
    const keys = [...store.keys()].filter((k) => k.startsWith(prefix)).map((name) => ({ name, metadata: store.get(name).meta }));
    const start = Number(opts.cursor ?? 0), end = opts.limit ? start + opts.limit : keys.length;
    return { keys: keys.slice(start, end), list_complete: end >= keys.length, ...(end < keys.length ? { cursor: String(end) } : {}) };
  },
};
const layouts = new Map();
// Optional local-only seed for reproducing migrations; never a public HTTP endpoint.
if (process.env.LUNDEN_LAYOUT_FIXTURE) layouts.set('furniture-layout', JSON.parse(readFileSync(process.env.LUNDEN_LAYOUT_FIXTURE, 'utf8')));
let layoutGate = Promise.resolve();
const layoutStorage = { get: async (k) => structuredClone(layouts.get(k)), put: async (k,v) => layouts.set(k, structuredClone(v)) };
const reports = new Map();
const reportStorage = { get: async k => structuredClone(reports.get(k)), put: async (k,v) => reports.set(k,structuredClone(v)) };
const boards = new Map(); // #1710: the alternative top lists (the DrawingRoom storage in production)
const boardStorage = { get: async (k) => structuredClone(boards.get(k)), put: async (k, v) => boards.set(k, structuredClone(v)), delete: async (k) => boards.delete(k),
  list: async (o = {}) => new Map([...boards].filter(([k]) => k.startsWith(o.prefix ?? '')).map(([k, v]) => [k, structuredClone(v)])) };
const env = { LUNDEN, layoutStorage, reportStorage, boardStorage, REPORT_SESSION_SECRET: process.env.LUNDEN_REPORT_SESSION_SECRET, ADMIN_TOKEN: process.argv[3] ?? 'testtoken', SHARK_TEST: process.env.LUNDEN_SHARK_TEST === '1', ...(Number(process.env.LUNDEN_AWAY_MS) > 0 ? { AWAY_MS: Number(process.env.LUNDEN_AWAY_MS) } : {}) }; // (#1769: the shark's test schedule; #2216: a short away time for peer tests)
env.PLAYERS = fakeNamespace(PlayerRoom, env); // the players' room (#666): ws://localhost:<port>/players

http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;
  const request = new Request(`http://localhost:${port}${req.url}`, { method: req.method, headers: req.headers, body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body });
  let r;
  if (req.url === '/furniture' || req.url.startsWith('/reports')) {
    const pending = layoutGate.then(() => worker.fetch(request, env));
    layoutGate = pending.catch(() => {}); r = await pending;
  } else r = await worker.fetch(request, env);
  res.writeHead(r.status, Object.fromEntries(r.headers));
  res.end(Buffer.from(await r.arrayBuffer()));
}).on('upgrade', async (req, socket) => {
  const request = new Request(`http://localhost:${port}${req.url}`, { headers: req.headers });
  const r = await worker.fetch(request, env);
  if (r.status === 101 && r.webSocket) bridge(req, socket, r.webSocket);
  else { socket.end(`HTTP/1.1 ${r.status} Refused\r\nConnection: close\r\n\r\n`); }
}).listen(port, process.env.LUNDEN_DEV_LOOPBACK === '1' ? '127.0.0.1' : undefined, () => console.log(`lunden worker on http://localhost:${port}`));
