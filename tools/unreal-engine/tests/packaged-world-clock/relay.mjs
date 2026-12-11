// #2673: loopback HTTP + WebSocket observer sitting in front of unmodified cloudflare/dev.mjs.
// Logs every connect, welcome (w), shared time (tm), join (j), leave (x), away toggle (aw), and close code.
// Exposes:
//   GET  /__trace   JSON trace + live authoritative timeline projection from last observed Worker tm
//   POST /__dup-tm  injects an exact duplicate of the last broadcast tm frame to all open clients
import http from 'node:http';
import { createHash } from 'node:crypto';
import { bridge } from '../../../../cloudflare/devws.mjs';
import { timelineAt } from '../../../../src/worldtime.js';

const [listen = 8794, target = 8793] = process.argv.slice(2).map(Number);

const trace = [];
const clients = new Set();
let nextConnId = 1;
let lastTmState = null; // { v, q, stamp, at, p, s }
let lastTmWire = null;  // raw JSON string of last broadcast tm
let dupInjections = [];

function record(ev) {
  const entry = { at: Date.now(), iso: new Date().toISOString(), ...ev };
  trace.push(entry);
  return entry;
}

function tokenHash(tok) {
  return tok ? createHash('sha256').update(tok).digest('hex').slice(0, 10) : null;
}

function updateAuthoritative(tm, now) {
  if (!tm || tm.v !== 2 || !Number.isSafeInteger(tm.q) || !Number.isSafeInteger(tm.stamp)) return;
  lastTmState = { v: tm.v, q: tm.q, stamp: tm.stamp, at: now, p: tm.p, s: tm.s };
}

function createRelayPair(req) {
  const url = new URL(req.url, `http://127.0.0.1:${listen}`);
  const connId = nextConnId++;
  const name = url.searchParams.get('n') ?? '';
  const tokHash = tokenHash(url.searchParams.get('a'));
  const origin = req.headers.origin ?? null;
  let playerId = null;
  let closed = false;
  const listeners = { message: [], close: [] };

  const clientEndpoint = {
    addEventListener(type, fn) { (listeners[type] ??= []).push(fn); },
    send(data) {
      // client -> worker
      const text = String(data);
      if (text !== 'p' && text.startsWith('{')) {
        try {
          const m = JSON.parse(text);
          if (m.t === 'tm') record({ connId, dir: 'c->w', name, id: playerId, type: 'tm', m });
        } catch { /* ignore */ }
      }
      if (upstream.readyState === WebSocket.OPEN) upstream.send(text);
      else pendingUp.push(text);
    },
    close(code = 1000, reason = '') {
      if (closed) return;
      closed = true;
      record({ connId, dir: 'c->w', name, id: playerId, type: 'close', code, reason });
      try {
        if (upstream.readyState === WebSocket.OPEN || upstream.readyState === WebSocket.CONNECTING) {
          upstream.close(code === 1005 || code === 1006 ? 1000 : code, reason);
        }
      } catch { /* ignore */ }
      clients.delete(entry);
    },
  };

  function deliverDown(text) {
    if (closed) return;
    for (const fn of listeners.message) fn({ data: text });
  }
  function closeDown(code = 1000, reason = '') {
    if (closed) return;
    closed = true;
    clients.delete(entry);
    for (const fn of listeners.close) fn({ code, reason });
  }

  const pendingUp = [];
  const upstreamUrl = `ws://127.0.0.1:${target}${req.url}`;
  const upstream = new WebSocket(upstreamUrl);
  const entry = { connId, name, tokHash, origin, get id() { return playerId; }, deliverDown };
  clients.add(entry);
  record({ connId, dir: 'c->w', type: 'connect', name, tokHash, origin });

  upstream.addEventListener('open', () => {
    while (pendingUp.length) upstream.send(pendingUp.shift());
  });
  upstream.addEventListener('message', (ev) => {
    const text = String(ev.data);
    const now = Date.now();
    if (text !== 'q' && text.startsWith('{')) {
      try {
        const m = JSON.parse(text);
        if (m.t === 'w') {
          playerId = m.i;
          if (m.tm) updateAuthoritative(m.tm, now);
          record({
            connId, dir: 'w->c', name, id: playerId, tokHash, type: 'w',
            tm: m.tm ?? null, peerCount: m.ps?.length ?? 0,
            peers: (m.ps ?? []).map((p) => ({ i: p.i, n: p.n, aw: p.aw ?? 0 })),
          });
        } else if (m.t === 'tm') {
          if (!m.why) {
            updateAuthoritative(m, now);
            lastTmWire = text;
          }
          record({ connId, dir: 'w->c', name, id: playerId, type: 'tm', m });
        } else if (m.t === 'j' || m.t === 'x') {
          record({ connId, dir: 'w->c', name, id: playerId, type: m.t, peerId: m.i, peerName: m.n ?? null, aw: m.aw ?? null });
        } else if (m.t === 's' && m.aw === 1) {
          record({ connId, dir: 'w->c', name, id: playerId, type: 'away', peerId: m.i, aw: 1 });
        }
      } catch { /* ignore */ }
    }
    deliverDown(text);
  });
  upstream.addEventListener('close', (ev) => {
    record({ connId, dir: 'w->c', name, id: playerId, type: 'close', code: ev.code, reason: ev.reason });
    closeDown(ev.code || 1000, ev.reason || '');
  });
  upstream.addEventListener('error', () => {
    record({ connId, dir: 'w->c', name, id: playerId, type: 'error' });
    closeDown(1006, 'upstream error');
  });

  return clientEndpoint;
}

const server = http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/__trace') {
    const now = Date.now();
    const projected = lastTmState ? { ...lastTmState, now, projectedStamp: timelineAt(lastTmState, now) } : null;
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      now,
      openClients: [...clients].map((c) => ({ connId: c.connId, name: c.name, id: c.id, tokHash: c.tokHash })),
      authoritative: projected,
      dupInjections,
      trace,
    }, null, 2));
    return;
  }
  if (req.method === 'POST' && req.url === '/__dup-tm') {
    if (!lastTmWire) {
      res.writeHead(409, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'no broadcast tm observed yet' }));
      return;
    }
    const targets = [...clients].map((c) => ({ connId: c.connId, name: c.name, id: c.id }));
    for (const c of clients) c.deliverDown(lastTmWire);
    const ev = record({ dir: 'relay->c', type: 'dup-tm', m: JSON.parse(lastTmWire), targets });
    dupInjections.push(ev);
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ injected: JSON.parse(lastTmWire), targets }));
    return;
  }
  // Proxy ordinary HTTP endpoints (e.g. /presence, /furniture, /scores) to cloudflare/dev.mjs
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const hop = new Set(['host', 'connection', 'keep-alive', 'transfer-encoding', 'content-length']);
  const headers = {};
  for (const [k, v] of Object.entries(req.headers)) {
    if (!hop.has(k.toLowerCase()) && typeof v === 'string') headers[k] = v;
  }
  const upstream = await fetch(`http://127.0.0.1:${target}${req.url}`, {
    method: req.method,
    headers,
    body: req.method === 'GET' || req.method === 'HEAD' || !chunks.length ? undefined : Buffer.concat(chunks),
  });
  const body = Buffer.from(await upstream.arrayBuffer());
  res.writeHead(upstream.status, Object.fromEntries(upstream.headers));
  res.end(body);
});

server.on('upgrade', (req, socket) => {
  const endpoint = createRelayPair(req);
  bridge(req, socket, endpoint);
});

server.listen(listen, '127.0.0.1', () => console.log(`world-clock relay http://127.0.0.1:${listen} -> 127.0.0.1:${target}`));
