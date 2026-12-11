import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const root = process.argv[2];
const types = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const page = (ticks) => `<!doctype html><body style="margin:0;background:#000"><canvas id=c width=512 height=299></canvas><script type=module>
const { drawMeteors } = await import('/src/arcadeview.js'); const { MeteorsGame } = await import('/src/meteors.js');
let seed = 2694; const lcg = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const g = new MeteorsGame(lcg); const ticks = ${ticks};
if (ticks) { g.start(); for (let t = 1; t <= ticks; t++) { g.input = { left: t % 240 < 60, right: t % 240 >= 150 && t % 240 < 180, thrust: t % 120 < 30, fire: t % 20 < 2 }; g.tick(1 / 60); } }
drawMeteors(document.getElementById('c'), g, '#94e76b', [{ name: 'Du', score: 20 }], 'Du');
</script>`;
http.createServer((q, r) => {
  const m = q.url.match(/^\/__meteors(\d+)\.html/);
  if (m) { r.writeHead(200, { 'content-type': 'text/html' }); r.end(page(+m[1])); return; }
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'content-type': types[path.extname(f)] ?? 'application/octet-stream' }); r.end(b); });
}).listen(8794, () => console.log('ready'));
