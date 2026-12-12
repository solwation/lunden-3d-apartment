// #2711: a loopback recorder in front of the local Worker (cloudflare/dev.mjs) for the launcher's crash reports: every
// request is passed on unchanged (plain HTTP and WebSocket upgrades), and each POST /crash is written to a JSON-lines
// receipt with its exact body, header names and the Worker's answer, so the test shows what leaves the client.
//   node tools/unreal-engine/tests/crash-receipt-proxy.mjs LISTEN_PORT WORKER_PORT RECEIPT.jsonl
import http from 'node:http';
import net from 'node:net';
import fs from 'node:fs';

const [listen, target, receipt] = process.argv.slice(2);
const log = (o) => fs.appendFileSync(receipt, JSON.stringify(o) + '\n');
const server = http.createServer((req, res) => {
  const chunks = [];
  req.on('data', (c) => chunks.push(c));
  req.on('end', () => {
    const body = Buffer.concat(chunks);
    const out = http.request({ host: '127.0.0.1', port: Number(target), method: req.method, path: req.url, headers: req.headers }, (answer) => {
      const back = [];
      answer.on('data', (c) => back.push(c));
      answer.on('end', () => {
        const text = Buffer.concat(back);
        if (req.method === 'POST' && req.url.startsWith('/crash')) {
          log({ at: new Date().toISOString(), path: req.url, headers: Object.keys(req.headers).sort(), contentType: req.headers['content-type'] ?? null,
            userAgent: req.headers['user-agent'] ?? null, body: body.toString('utf8'), status: answer.statusCode, answer: text.toString('utf8') });
        }
        res.writeHead(answer.statusCode, answer.headers);
        res.end(text);
      });
    });
    out.on('error', () => { res.writeHead(502); res.end(); });
    out.end(body);
  });
});
server.on('upgrade', (req, socket, head) => { // the game's room socket: raw passthrough
  const up = net.connect(Number(target), '127.0.0.1', () => {
    up.write(`${req.method} ${req.url} HTTP/1.1\r\n` + Object.entries(req.headers).map(([k, v]) => `${k}: ${v}`).join('\r\n') + '\r\n\r\n');
    if (head?.length) up.write(head);
    socket.pipe(up).pipe(socket);
  });
  up.on('error', () => socket.destroy());
  socket.on('error', () => up.destroy());
});
server.listen(Number(listen), '127.0.0.1', () => console.log(`crash receipt proxy on http://127.0.0.1:${listen} -> ${target}`));
