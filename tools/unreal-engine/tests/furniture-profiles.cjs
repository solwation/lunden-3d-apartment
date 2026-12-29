// #3416. Fresh Chromium storage, A → B → A with real reloads, edit mode and a reset.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '../../..');
const output = path.resolve(process.argv[2] || '/tmp/furniture-profiles');
const origin = 'http://127.0.0.1:8416';
const three = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';

async function main() {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 960, height: 600 }, serviceWorkers: 'block' });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      const file = url.href.startsWith(three) ? path.join(root, 'node_modules/three', url.pathname.slice(new URL(three).pathname.length))
        : url.origin === origin ? path.join(root, decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname)) : null;
      return file?.startsWith(root + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()
        ? route.fulfill({ path: file }) : route.abort();
    });
    const result = {};
    for (const phase of ['a-off', 'b-on', 'a-return', 'a-reset']) {
      if (phase === 'a-off') {
        await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=13&at=4.1,8.5,0,0,0',
          { waitUntil: 'domcontentloaded' });
      } else await page.reload({ waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 240000, polling: 300 });
      await require('../../testkit.cjs').skipNameDialog(page);
      const { png, ...status } = await page.evaluate(async phase => {
        const { profiles } = await import('/src/playerprofiles.js');
        const { renderer, world, step, camera, detail, testMode, rearrange } = window.__app;
        renderer.setAnimationLoop(null);
        const toggle = () => document.getElementById('furniture-btn').click();
        const key = 'lunden.furniture';
        if (phase === 'a-off') {
          profiles.local.setItem('lunden.name', 'Spelare A');
          toggle();
        }
        step(0);
        testMode.setFull(true);
        camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI;
        camera.updateProjectionMatrix();
        camera.position.set(4.10, 1.62, 8.50);
        camera.lookAt(4.10, 0.65, 11.30);
        camera.updateMatrixWorld(true);
        detail().last.set(1e9, 0, 0);
        detail().update(camera);
        testMode.draw();
        const state = { name: profiles.local.getItem('lunden.name'), on: world.furnitureOn,
          key: profiles.local.getItem(key), png: renderer.domElement.toDataURL() };
        if (phase === 'a-off') profiles.select(profiles.create('Spelare B'));
        if (phase === 'b-on') {
          toggle();
          toggle();
          profiles.select(profiles.list().find(p => p.name === 'Spelare A').id);
        }
        if (phase === 'a-return') {
          rearrange.unlocked = true;
          document.getElementById('rearrange-toggle').click();
          state.edit = [rearrange.enabled, world.furnitureOn, profiles.local.getItem(key)];
          rearrange.enable(false);
          toggle();
          const { clearLocalHome } = await import('/src/reset.js');
          state.removed = clearLocalHome().includes(key);
        }
        if (phase === 'a-reset') {
          const b = profiles.list().find(p => p.name === 'Spelare B');
          state.other = localStorage.getItem('lunden.player.' + b.id + '.furniture');
        }
        return state;
      }, phase);
      console.log(phase, status);
      fs.writeFileSync(path.join(output, phase + '.png'), Buffer.from(png.split(',')[1], 'base64'));
      result[phase] = status;
      assert.equal(status.name, phase === 'b-on' ? 'Spelare B' : 'Spelare A');
      const shown = phase === 'b-on' || phase === 'a-reset';
      assert.equal(status.on, shown);
      assert.equal(status.key, shown ? null : '0');
    }
    assert.deepEqual(result['a-return'].edit, [true, true, '1']);
    assert.equal(result['a-return'].removed, true);
    assert.equal(result['a-reset'].other, '1');
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(output, 'web.json'), JSON.stringify(result, null, 2) + '\n');
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
