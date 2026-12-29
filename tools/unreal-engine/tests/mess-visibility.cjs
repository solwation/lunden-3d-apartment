// #3414: loose and fixed surfaces, cleaning effects and the dock LED in the real web scene.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '../../..');
const output = path.resolve(process.argv[2] || '/tmp/mess-visibility');
const origin = 'http://127.0.0.1:8414';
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
    await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=1&time=14&at=3.64,9.3,0,0,0', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 240000, polling: 300 });
    await require('../../testkit.cjs').skipNameDialog(page);
    const samples = {};
    for (const state of ['on', 'off', 'restored']) {
      const { png, ...sample } = await page.evaluate(state => {
        const { life, vacuum, camera, renderer, step, detail, world, testMode } = window.__app;
        const mess = life.mess;
        renderer.setAnimationLoop(null);
        if (state === 'on') {
          mess.clear();
          mess.add('crumb', 3.64, 0.484, 10.68, { surf: 'table', amt: 0.25 });
          mess.add('dust', 3.84, 0, 9.45, { amt: 0.8 });
          mess.add('crumb', 3.64, 0, 9.62, { amt: 0.7 });
        } else document.getElementById('furniture-btn').click();
        step(0);
        const png = {};
        testMode.setFull(true);
        mess.redraw();
        camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI;
        camera.updateProjectionMatrix();
        for (const [view, eye, target] of [
          ['table', [3.09, 1.084, 11.11], [3.64, 0.484, 10.56]],
          ['floor', [3.56, 0.95, 9.62], [3.64, 0, 9.62]],
          ['dock', [3.85, 1.03, 5.958], [4.20, 0.78, 6.508]],
        ]) {
          camera.position.set(...eye);
          camera.lookAt(...target);
          camera.updateMatrixWorld(true);
          detail().last.set(1e9, 0, 0);
          detail().update(camera);
          testMode.draw();
          png[view] = renderer.domElement.toDataURL();
        }
        function shown(o) {
          for (; o; o = o.parent) if (!o.visible) return false;
          return true;
        }
        const result = {
          on: world.furnitureOn, led: shown(vacuum.led),
          crumb: shown(mess.meshes.crumb), dust: shown(mess.meshes.dust),
          table: mess.surfaceUnder([3.98, 1, 10.56], .75),
          counter: mess.surfaceUnder([5.25, 1.3, 1.90], .75),
          save: mess.save(), png,
        };
        // Exercise the real bite event without adding its spot to the next comparison.
        const bite = mess.fromEvent({ from: 'bite', pos: [3.98, 1, 10.56], feet: [4.30, 0, 10.56], level: 0 });
        result.bite = bite?.surf;
        result.position = [bite.x, bite.y, bite.z].map(v => +v.toFixed(3));
        mess.load(result.save);
        return result;
      }, state);
      samples[state] = sample;
      console.log(state, JSON.stringify(sample));
      for (const [view, url] of Object.entries(png)) {
        fs.writeFileSync(path.join(output, state + '-' + view + '.png'), Buffer.from(url.split(',')[1], 'base64'));
      }
    }
    fs.writeFileSync(path.join(output, 'web.json'), JSON.stringify(samples, null, 2) + '\n');
    for (const [state, s] of Object.entries(samples)) {
      const on = state !== 'off';
      for (const key of ['on', 'led', 'crumb', 'dust']) assert.equal(s[key], on, state + ' ' + key);
      assert.equal(s.table?.surf ?? null, on ? 'table' : null);
      assert.equal(s.counter?.surf, 'worktop');
      assert.equal(s.bite, on ? 'table' : 'floor');
      assert.deepEqual(s.position, on ? [3.98, 0.484, 10.56] : [4.30, 0, 10.56]);
      assert.deepEqual(s.save, samples.on.save);
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
