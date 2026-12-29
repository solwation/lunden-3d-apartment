// #3412: front café set, web reference for Windows. Run via tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = path.resolve(__dirname, '../../..');
const output = path.resolve(process.argv[2] || '/tmp/cafe-entrance');
const origin = 'http://127.0.0.1:8412';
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
    await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=3.85,-2.35,0,0,0', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 240000, polling: 300 });
    await require('../../testkit.cjs').skipNameDialog(page);
    const samples = {};
    for (const state of ['on', 'off', 'restored']) {
      const { png, ...sample } = await page.evaluate(state => {
        const { renderer, world, player, step, camera, detail, testMode } = window.__app;
        renderer.setAnimationLoop(null);
        if (state !== 'on') document.getElementById('furniture-btn').click();
        const { rest, standUp, use, focus, touch } = window.__app;
        const pieces = world.furniture.movable.filter(m => /^aborg/.test(m.item.type)).sort((a, b) => a.item.x - b.item.x);
        touch.enabled = true;
        const rows = pieces.map(({ object, item }) => {
          player.spawn(item.x, -1.90, Math.PI);
          camera.rotation.set(0, Math.PI, 0, 'YXZ');
          player.keys.add('KeyW');
          for (let i = 0; i < 100; ++i) player.update(1/60);
          player.keys.delete('KeyW');
          const stop = player.pos.toArray();
          let visible = true;
          for (let o=object; o; o=o.parent) visible = visible && o.visible;
          const { footprint, surfaces } = object.userData;
          const row = { type: item.type, center: object.position.toArray(), visible, footprint, surfaces, stop };
          if (item.type === 'aborgchair') {
            player.spawn(item.x, -1.30, Math.PI);
            camera.position.copy(player.pos);
            camera.position.y = player.eyeY;
            camera.lookAt(item.x, 0.45, -0.29);
            camera.updateMatrixWorld(true);
            step(0);
            const seat = focus().focused;
            row.focused = seat?.name ?? null;
            if (seat?.pickable === object) {
              use(seat);
              row.sat = rest.active && rest.target === seat;
              if (row.sat) {
                row.eye = rest.spot.pos.toArray();
                row.yaw = rest.spot.yaw;
                standUp();
                row.stood = !rest.active;
              }
            }
          }
          if (item.type === 'aborgtable') {
            // Seed the hand directly, including while hidden. Test the normal
            // placement ray and action, without relying on a pickup indoors.
            const { remote } = window.__app;
            player.spawn(item.x, -1.40, Math.PI);
            camera.position.copy(player.pos);
            camera.position.y = player.eyeY;
            camera.lookAt(item.x, 0.71, item.z);
            camera.updateMatrixWorld(true);
            remote.take();
            step(0);
            const target = focus().focused;
            row.place = target?.kind === 'place' && !target.blocked ? target.point.toArray() : null;
            if (row.place && visible) {
              use(target);
              row.placed = remote.placed;
              remote.goHome();
            } else remote.putBack();
          }
          return row;
        });
        player.spawn(3.85, -2.35, Math.PI);
        step(0);
        camera.position.set(3.85, 1.62, -2.35);
        camera.lookAt(3.85, 0.55, -0.33);
        camera.updateMatrixWorld(true);
        testMode.setFull(true);
        detail().last.set(1e9, 0, 0);
        detail().update(camera);
        testMode.draw();
        return { png: renderer.domElement.toDataURL(), on: world.furnitureOn, rows, eye: camera.position.toArray(), fov: camera.fov };
      }, state);
      samples[state] = sample;
      fs.writeFileSync(path.join(output, 'web-' + state + '.png'), Buffer.from(png.split(',')[1], 'base64'));
      console.log(state, JSON.stringify(sample.rows));
    }
    fs.writeFileSync(path.join(output, 'web.json'), JSON.stringify(samples, null, 2) + '\n');
    const { on, off, restored } = samples;
    assert.deepEqual(restored, on);
    assert.deepEqual(on.rows.map(r => r.type), ['aborgchair', 'aborgtable', 'aborgchair']);
    for (const [i, row] of on.rows.entries()) {
      const empty = off.rows[i];
      assert.ok(row.visible && !empty.visible);
      assert.ok(empty.stop[2] > row.stop[2] + 0.40);
      assert.ok(Math.abs(row.stop[2] + (i === 1 ? 0.85 : 0.73)) < 0.005);
      assert.ok(Math.abs(empty.stop[2] + 0.22) < 0.005);
      if (i === 1) {
        assert.equal(row.surfaces[0].y, 0.71);
        assert.ok(Math.abs(row.place[1] - 0.71) < 1e-6);
        assert.ok(row.placed && empty.place === null);
      } else {
        assert.ok(row.sat && row.stood && empty.focused !== 'caféstolen');
        assert.ok(Math.abs(row.eye[1] - 1.17) < 0.001 && Math.abs(row.yaw) < 0.001);
      }
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
