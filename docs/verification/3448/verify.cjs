// #3448. Offline December check. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/winter-after');
const origin = 'http://127.0.0.1:8448';
const three = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';

async function main() {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, serviceWorkers: 'block' });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (process.env.WINTER_BASE && url.pathname === '/src/foundry-winter.js')
        return route.fulfill({ path: path.resolve(process.env.WINTER_BASE) });
      const file = url.href.startsWith(three) ? path.join(root, 'node_modules/three', url.pathname.slice(new URL(three).pathname.length))
        : url.origin === origin ? path.join(root, decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname)) : null;
      return file?.startsWith(root + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()
        ? route.fulfill({ path: file }) : route.abort();
    });
    const phone = process.argv[3] === 'phone';
    const mode = phone ? 'phone' : 'desktop';
    const width = phone ? 390 : 1280, height = phone ? 844 : 720;
    await page.setViewportSize({ width, height });
    await page.goto(origin + '/?test=lazy&shot&month=12&day=10&freeze&weather=clear&mess=0&time=18&at=2.6,9.6,0,0,0' + (phone ? '&lowmem' : ''),
      { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.christmas?.tree, null, { timeout: 240000, polling: 300 });
    await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
    const images = await page.evaluate(({ width, height, phone }) => {
      const { player, camera, renderer, touch, testMode, step, christmas } = window.__app;
      renderer.setAnimationLoop(null);
      touch.enabled = true;
      player.spawn(2.6, 9.6, Math.PI);
      step(1 / 60);
      if (!christmas.tree.object.visible) throw Error('Seasonal tree is hidden');
      const images = {};
      testMode.setFull(true);
      renderer.setPixelRatio(1);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      for (const [view, x, y, z, tx, ty, tz] of [
        ['room', 3.04, 1.53, 9.84, .89, 1.3, 8.53],
        ['foot', phone ? 1.98 : 1.73, .36, 8.97, 1.14, .11, 8.63],
      ]) {
        camera.position.set(x, y, z);
        camera.lookAt(tx, ty, tz);
        camera.updateMatrixWorld(true);
        testMode.draw();
        const { calls, triangles } = renderer.info.render;
        images[view] = { calls, triangles, textures: renderer.info.memory.textures,
          image: renderer.domElement.toDataURL(), error: renderer.getContext().getError() };
      }
      testMode.setFull(false);
      return images;
    }, { width, height, phone });
    for (const [name, { image, ...stats }] of Object.entries(images)) {
      console.log(mode, name, stats);
      assert.equal(stats.error, 0);
      fs.writeFileSync(path.join(output, mode + '-' + name + '.png'), Buffer.from(image.split(',')[1], 'base64'));
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
