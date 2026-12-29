// #3429. Offline baseline. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/mug-baseline');
const origin = 'http://127.0.0.1:8429';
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
    await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=4.1,8.5,0,0,0&cups=0,1,2',
      { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.cups?.slots, null, { timeout: 240000, polling: 300 });
    await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
    const { shelf, side, ...report } = await page.evaluate(async () => {
      const T = await import('three');
      const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
      const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
      const { cups, camera, player, step, focus, use, testMode, renderer, touch } = window.__app;
      renderer.setAnimationLoop(null);
      touch.enabled = true;
      if (!cups.cabinet.isOpen) cups.cabinet.toggle();
      cups.cabinet.update(1);
      const point = cups.slots[1].clone();
      point.y += .045;
      player.spawn(4.3, point.z, 0);
      step(0);
      camera.lookAt(point);
      camera.updateMatrixWorld(true);
      step(0);
      const target = focus().focused;
      testMode.setFull(true);
      testMode.draw();
      const shelf = renderer.domElement.toDataURL();
      const row = cups.cups.filter(c => c.state === 'cabinet').sort((a, b) => a.slot - b.slot);
      const cup = row[1];
      if (target?.kind === 'cup') use(target);
      const held = cup.held;
      if (held) cup.goHome();

      // The four ceramic surfaces only. Leave decoration, contents, steam and stains in the scene.
      // A fresh cup has the original model before any runtime scene optimisation.
      const { Cup } = await import('/src/cups.js');
      const sample = new Cup(new T.Scene(), camera, new T.Vector3(), cup.counter, cup.design);
      const mug = new T.Group();
      for (const part of sample.model.children) {
        if (part !== sample.body && part !== sample.inner && part.material !== sample.plain) continue;
        const copy = new T.Mesh(part.geometry, part.material.clone());
        copy.position.copy(part.position);
        copy.quaternion.copy(part.quaternion);
        copy.scale.copy(part.scale);
        copy.material.map = null;
        copy.material.color.setHex(0xf3f1ec);
        mug.add(copy);
      }
      function measure(object) {
        const bounds = new T.Box3().setFromObject(object, true);
        let triangles = 0, meshes = 0;
        const sides = [];
        object.traverse(m => {
          if (!m.isMesh) return;
          meshes++;
          const g = m.geometry;
          for (const field of ['position', 'normal', 'uv']) {
            if (!g.attributes[field]?.array.every(Number.isFinite)) throw Error('Invalid ' + field);
          }
          if (!m.material || Math.abs(m.material.roughness - .3) > .00001) throw Error('Unexpected glaze');
          sides.push(m.material.side);
          triangles += (g.index || g.attributes.position).count / 3;
        });
        return { min: bounds.min.toArray(), max: bounds.max.toArray(), triangles, meshes, sides };
      }
      const before = measure(mug);
      const handle = mug.children.find(m => m.geometry.parameters?.arc === Math.PI);
      if (!handle) throw Error(JSON.stringify(mug.children.map(m => [m.geometry.type, m.geometry.parameters])));
      const xs = new T.Box3().setFromObject(handle, true);
      const shell = new T.Box3().setFromObject(mug.children[0], true);
      const clearanceX = xs.min.x - shell.max.x;
      async function roundTrip() {
        const glb = await new GLTFExporter().parseAsync(mug, { binary: true });
        return measure((await new GLTFLoader().parseAsync(glb, '')).scene);
      }
      const raw = await roundTrip();
      const inner = mug.children.find(m => m.material.side === T.BackSide);
      inner.material.side = T.DoubleSide; // export-coffee.js works around glTF's missing back-only flag
      const corrected = await roundTrip();
      inner.material.side = T.BackSide;
      const scene = new T.Scene();
      const light = new T.DirectionalLight(0xffffff, 3.2);
      light.position.set(-2, 1, 1);
      scene.add(mug, light, new T.HemisphereLight(0xffffff, 0xc3b59b, 1.1));
      const view = new T.PerspectiveCamera(28, 4 / 3, .01, 2);
      view.position.set(.03, .14, .25);
      view.lookAt(.0175, .045, 0);
      const studio = new T.WebGLRenderer({ antialias: true });
      studio.setSize(800, 600);
      studio.setClearColor(0x415163);
      studio.render(scene, view);
      const side = studio.domElement.toDataURL();
      studio.dispose();
      return { shelf, side, revision: T.REVISION, designs: row.map(c => c.design), held, returned: cup.slot,
        slots: cups.slots.map(p => p.toArray()), grip: cup.grip, clearanceX, before, raw, corrected };
    });
    for (const [name, png] of Object.entries({ shelf, side })) {
      fs.writeFileSync(path.join(output, name + '.png'), Buffer.from(png.split(',')[1], 'base64'));
    }
    fs.writeFileSync(path.join(output, 'measurements.json'), JSON.stringify(report, null, 2) + '\n');
    assert.deepEqual(errors, []);
    assert.deepEqual(report.designs, ['blue-stripes', 'mustard-stripes', 'red-dots']);
    assert.ok(report.held && report.returned === 1);
    assert.ok(Math.abs(report.clearanceX - .002) < 1e-6);
    assert.deepEqual(report.before.sides, [0, 1, 2, 2]);
    assert.deepEqual(report.raw.sides, [0, 0, 2, 2]);
    assert.deepEqual(report.corrected.sides, [0, 2, 2, 2]);
    for (const sample of [report.before, report.raw, report.corrected]) {
      assert.equal(sample.meshes, 4);
      assert.equal(sample.triangles, 372);
      [-.04, 0, -.04, .075, .09, .04].forEach((value, i) =>
        assert.ok(Math.abs([...sample.min, ...sample.max][i] - value) < 1e-6));
    }
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
