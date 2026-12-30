// #3096. Offline matched surface views. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/copper-rack');
const origin = 'http://127.0.0.1:8396';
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
    await page.goto(origin + '/?test=lazy&shot&month=7&day=15&freeze&weather=clear&mess=0&time=14&at=1.2,9.52,0,0,0',
      { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.things?.length, null, { timeout: 240000, polling: 300 });
    await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
    const { images, poses } = await page.evaluate(async () => {
      const { player, camera, renderer, touch, testMode, step } = window.__app;
      renderer.setAnimationLoop(null);
      touch.enabled = true;
      const { lights } = window.__app;
      const kitchen = lights.copper.find(item => item.room.name === 'Kök / matplats').room;
      testMode.setFull(true);
      renderer.setSize(1280, 720, false);
      camera.aspect = 1280 / 720;
      camera.updateProjectionMatrix();
      const poses = [], images = {};
      for (const [name, eye, target, lit] of [
        ['rack', [.862, 1.71, 9.52], [.312, 1.65, 9.52], false], // as #3438
        ['rack-full', [1.052, 1.65, 9.52], [.312, 1.65, 9.52], false],
        ['pendants', [4.23, 1.62, 1.41], [3.5, 1.64, 1.41], false],
        ['oblique', [4.08, 1.62, 2.07], [3.5, 1.64, 1.41], false],
        ['switched', [4.23, 1.62, 1.41], [3.5, 1.64, 1.41], true],
      ]) {
        if (kitchen.on !== lit) kitchen.toggle();
        player.spawn(eye[0], eye[2], 0);
        step(0);
        camera.position.set(...eye);
        camera.lookAt(...target);
        camera.updateMatrixWorld(true);
        testMode.draw();
        poses.push({ name, eye, yaw: camera.rotation.y, pitch: camera.rotation.x, fov: camera.fov, lit });
        images[name] = renderer.domElement.toDataURL();
      }
      return { images, poses };
    });
    if (errors.length) throw Error(errors.join('\n'));
    for (const [key, url] of Object.entries(images)) {
      fs.writeFileSync(path.join(output, key + '-web.png'), Buffer.from(url.split(',')[1], 'base64'));
    }
    if (process.argv.includes('--originals')) {
      for (const [original, view] of [['rack', 'rack-full'], ['lamp', 'pendants']]) {
        poses.push({ ...poses.find(p => p.name === view), name: 'original-' + view, original });
      }
    }
    const data = { size: [1280, 720], hour: 14, copperRack: true, poses };
    fs.writeFileSync(path.join(output, 'poses.json'), JSON.stringify(data, null, 2) + '\n');
    console.log(poses);
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
