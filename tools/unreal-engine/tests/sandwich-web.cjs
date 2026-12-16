// #2916: the web half of the sandwich comparison. Reads test_sandwich.py's result.json (where the Unreal sandwich lay, in
// Unreal cm), lays the web's own butter, cheese and two-cucumber sandwich (src/cooking.js parts) on the web's cutting board
// and renders it from test_sandwich.py's view (the eye 45 cm west and 35 cm south of the bread, standing height) as
// web-sandwich-on-board.png.
//   tools/browsertest.sh node tools/unreal-engine/tests/sandwich-web.cjs http://localhost:PORT OUT RESULT.json
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultPath] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultPath, 'utf8'));
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=14&year=2026&month=6&day=21&quality=4&res=full&weather=clear&mess=0`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app.life?.items, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const r = await p.evaluate(() => {
      const A = __app, { camera, player, renderer, scene, step, frame } = A, I = A.life.items;
      const board = [...I.items.values()].find((it) => it.type === 'board');
      // the board stands in its rack: laid flat on the worktop in front of it first (cooking.js stationReason), as the Unreal test
      const at = A.life.view(board).where();
      let flat = null;
      for (const [dx, dz] of [[0, 0.15], [0.15, 0], [0, -0.15], [-0.15, 0], [0, 0.25], [0.25, 0], [0, -0.25], [-0.25, 0]]) {
        for (let y = 0.8; y < 1.05 && !flat; y += 0.002) if (A.life.worktopAt([at.x + dx, y, at.z + dz])) flat = [at.x + dx, y + 0.01, at.z + dz];
        if (flat) break;
      }
      if (!flat) throw new Error('No worktop by the board');
      I.move(board, { at: 'world', pos: flat, yaw: 0 }, { force: true });
      for (let i = 0; i < 3; i++) frame(1 / 60);
      const slot = I.freeSpot(board, { type: 'breadSlice' });
      const parts = [{ type: 'butter', amount: 8 }, { type: 'cheeseSlice', amount: 12 }, { type: 'cucumberSlice', amount: 10 }, { type: 'cucumberSlice', amount: 10 }];
      const bread = I.create('breadSlice', { at: 'on', parent: board.id, slot }, { parts, prep: 'assembled' });
      for (let i = 0; i < 3; i++) frame(1 / 60);
      const V = camera.position.constructor;
      const target = A.life.view(bread).where().clone();
      const eye = target.clone().add(new V(-0.45, 0, 0.35)); eye.y = 1.6;
      player.spawn(eye.x, eye.z, 0); step(0); step(0);
      const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.updateProjectionMatrix(); };
      look(); frame(1 / 60); frame(1 / 60); look();
      renderer.render(scene, camera);
      return { png: renderer.domElement.toDataURL('image/png').split(',')[1], board: flat, eye: eye.toArray(), target: target.toArray(), name: I.name(bread) };
    });
    fs.writeFileSync(`${out}/web-sandwich-on-board.png`, Buffer.from(r.png, 'base64'));
    delete r.png;
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify({ unrealSandwichAt: result.sandwichAt, ...r }, null, 2) + '\n');
    console.log('SANDWICH_WEB_OK ' + JSON.stringify(r));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
