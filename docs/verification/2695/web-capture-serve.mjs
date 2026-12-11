// #2695: the web's own onlooker picture (decodeMeteors → drawMeteors, drawBlocks) at Lime's canvas size, for the side-by-side.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const [root, casesFile] = process.argv.slice(2);
const cases = JSON.parse(fs.readFileSync(casesFile, 'utf8'));
const types = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const page = (f, top) => `<!doctype html><body style="margin:0;background:#000"><canvas id=c width=512 height=299></canvas><script type=module>
const { drawMeteors } = await import('/src/arcadeview.js'); const { decodeMeteors } = await import('/src/screenshare.js');
drawMeteors(document.getElementById('c'), decodeMeteors(${JSON.stringify(f)}), '#94e76b', ${JSON.stringify(top)}, 'Klara');
</script>`;
const top = [{ name: 'Webb', score: 720 }, { name: 'Klara', score: 500, me: true }];
http.createServer((q, r) => {
  const m = q.url.match(/^\/__case(\d+)\.html/);
  if (m) { r.writeHead(200, { 'content-type': 'text/html' }); r.end(page(cases[+m[1]].f, top)); return; }
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'content-type': types[path.extname(f)] ?? 'application/octet-stream' }); r.end(b); });
}).listen(8795, () => console.log('ready'));
