// #2649: a loopback relay in front of cloudflare/dev.mjs for the Unreal client's launcher bridge only.
//   node proxy.mjs <listen port> <worker port>
// Forwards /players (WebSocket) and /furniture unchanged. POST /__hold makes GET /furniture keep answering with the
// last snapshot it relayed (a client that has not seen another client's newer revision yet), POST /__release ends
// that. Writes always reach the Worker, so a write from the held client carries its old base revision.
import http from 'node:http';
import net from 'node:net';

const [listen = 8650, target = 8649] = process.argv.slice(2).map(Number);
let held = false, last = null;
const log = (...a) => console.log(new Date().toISOString(), ...a);

http.createServer(async (req, res) => {
  if (req.method === 'POST' && (req.url === '/__hold' || req.url === '/__release')) {
    held = req.url === '/__hold'; log(held ? 'hold' : 'release', last ? `revision ${JSON.parse(last.body).revision}` : '');
    res.writeHead(204); return res.end();
  }
  if (held && req.method === 'GET' && req.url === '/furniture' && last) {
    res.writeHead(200, last.headers); return res.end(last.body);
  }
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const upstream = await fetch(`http://127.0.0.1:${target}${req.url}`, {
    method: req.method, headers: { 'content-type': req.headers['content-type'] ?? 'application/json' },
    body: chunks.length ? Buffer.concat(chunks) : undefined,
  });
  const body = Buffer.from(await upstream.arrayBuffer());
  const headers = { 'content-type': upstream.headers.get('content-type') ?? 'application/json' };
  if (req.url === '/furniture') {
    if (req.method === 'GET' && upstream.ok) last = { headers, body };
    if (req.method === 'PUT') log('PUT', upstream.status, body.toString().slice(0, 300));
  }
  res.writeHead(upstream.status, headers); res.end(body);
}).on('upgrade', (req, socket, head) => {
  const up = net.connect(target, '127.0.0.1', () => {
    up.write(`${req.method} ${req.url} HTTP/1.1\r\n` + Object.entries(req.headers).map(([k, v]) => `${k}: ${v}`).join('\r\n') + '\r\n\r\n');
    if (head?.length) up.write(head);
    socket.pipe(up).pipe(socket);
  });
  up.on('error', () => socket.destroy()); socket.on('error', () => up.destroy());
}).listen(listen, '127.0.0.1', () => log(`relay ${listen} -> ${target}`));
