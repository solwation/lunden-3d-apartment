// #3409: the web reference for test_furniture_visibility.py. Run via tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '../../..');
const output = path.resolve(process.argv[2] || '/tmp/furniture-visibility');
const origin = 'http://127.0.0.1:8409';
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
      const file = url.href.startsWith(three) ? path.join(root, 'node_modules/three', url.pathname.slice(new URL(three).pathname.length))
        : url.origin === origin ? path.join(root, decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname)) : null;
      return file?.startsWith(root + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()
        ? route.fulfill({ path: file }) : route.abort();
    });
    await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=4.1,8.5,0,0,0', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 240000, polling: 300 });
    await require('../../testkit.cjs').skipNameDialog(page);
    const samples = {};
    for (const state of ['on', 'off', 'restored']) {
      const { png, ...sample } = await page.evaluate(state => {
        const { renderer, world, player, step, camera, detail, testMode } = window.__app;
        renderer.setAnimationLoop(null);
        if (state !== 'on') document.getElementById('furniture-btn').click();
        player.pos.set(4.10, 0, 8.50);
        step(0);
        camera.position.set(4.10, 1.62, 8.50);
        camera.lookAt(4.10, 0.65, 11.30);
        camera.updateMatrixWorld(true);
        testMode.setFull(true);
        detail().last.set(1e9, 0, 0);
        detail().update(camera);
        testMode.draw();
        return { png: renderer.domElement.toDataURL(), on: world.furnitureOn, preference: localStorage.getItem('lunden.furniture'),
          eye: camera.position.toArray(), fov: camera.fov, platforms: world.platforms.length,
          courtyard: world.courtyardTargets.length, footprints: world.levels.map(l => l.footprints.length),
          segments: world.levels.map(l => l.segments.length) };
      }, state);
      samples[state] = sample;
      fs.writeFileSync(path.join(output, 'web-' + state + '.png'), Buffer.from(png.split(',')[1], 'base64'));
      console.log(state, samples[state]);
    }
    const { on, off, restored } = samples;
    assert.equal(on.on, true);
    assert.equal(off.on, false);
    assert.equal(off.preference, '0');
    assert.equal(restored.preference, '1');
    assert.deepEqual(restored, { ...on, preference: '1' });
    assert.ok(on.platforms > off.platforms && off.courtyard > 0 && off.courtyard === on.courtyard);
    for (const k of ['segments', 'footprints']) assert.ok(off[k].every((n, i) => n < on[k][i]));
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(output, 'web.json'), JSON.stringify(samples, null, 2) + '\n');
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
