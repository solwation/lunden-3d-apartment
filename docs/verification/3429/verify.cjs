// #3429. Offline kitchen check. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/mug-after');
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
    const { shelf, phone, side, ...report } = await page.evaluate(async () => {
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
      const size = renderer.getSize(new T.Vector2()), aspect = camera.aspect;
      renderer.setSize(390, 844, false);
      camera.aspect = 390 / 844;
      camera.updateProjectionMatrix();
      testMode.draw();
      const phone = renderer.domElement.toDataURL();
      renderer.setSize(size.x, size.y, false);
      camera.aspect = aspect;
      camera.updateProjectionMatrix();
      const row = cups.cups.filter(c => c.state === 'cabinet').sort((a, b) => a.slot - b.slot);
      const cup = row[1];
      if (target?.kind === 'cup') use(target);
      const held = cup.held;
      if (held) cup.goHome();

      // The four ceramic surfaces only. Leave decoration, contents, steam and stains in the scene.
      // A fresh cup has the original model before any runtime scene optimisation.
      const { Cup } = await import('/src/cups.js');
      const sample = new Cup(new T.Scene(), camera, new T.Vector3(), cup.counter, cup.design);
      sample.setFill(.02);
      const low = sample.coffee.visible && sample.coffee.position.y < .008;
      sample.setFill(1);
      sample.updateSteam(.02);
      const full = low && sample.coffee.visible && sample.steamLevel > 0;
      sample.dirty = true;
      sample.setFill(0);
      const stained = sample.ring.visible && !sample.coffee.visible;
      sample.wash();
      const washed = !sample.ring.visible && !sample.dirty;
      const returned = cup.slot;
      const designs = row.map(c => c.design);
      const distinct = new Set(cups.cups.map(c => c.body.material)).size;
      const shared = new Set(cups.cups.map(c => c.body.geometry)).size;
      cup.shatter();
      cups.refill();
      const restocked = cups.cups.filter(c => c.state === 'cabinet').length;
      const mug = new T.Group();
      for (const part of sample.model.children) {
        if (part !== sample.body && part !== sample.inner && part.material !== sample.plain) continue;
        const copy = new T.Mesh(part.geometry, part.material.clone());
        copy.name = part.name;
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
          // #3457: the gloss is a strip on the second UV channel (Foundry 0.22.4 glaze.js), 0.3 before
          if (m.material?.roughness !== 1 || m.material.roughnessMap?.channel !== 1 || !g.attributes.uv1) throw Error('Unexpected glaze');
          sides.push(m.material.side);
          triangles += (g.index || g.attributes.position).count / 3;
        });
        return { min: bounds.min.toArray(), max: bounds.max.toArray(), triangles, meshes, sides };
      }
      const before = measure(mug);
      const bytes = await new GLTFExporter().parseAsync(mug, { binary: true });
      const raw = measure((await new GLTFLoader().parseAsync(bytes, '')).scene);
      // Exercise the real Windows coffee export, isolating the kitchen from the full
      // level packaging step. Keep UVs and index, substituting only the zone callbacks.
      const { exportCoffee } = await import('/tools/unreal-engine/export-coffee.js');
      const { Moccamaster } = await import('/src/coffee.js');
      const world = window.__app.world;
      const { root, rows } = await exportCoffee(world, new Moccamaster(cup.counter.y), { id: 'tap' }, 1,
        geometry => geometry.clone(), (material, name) => Object.assign(material, { name }));
      root.traverse(m => { // #3457: the Windows cups carry the strip's gloss as one even value
        if (/^coffee-cup-/.test(m.name) && m.material?.roughnessMap) throw Error('A glaze strip left in the Windows export');
      });
      const parts = rows.cups.map(c => {
        const ids = [...c.parts, c.liquid, c.ring];
        const meshes = ids.map(id => root.getObjectByName(id));
        if (!meshes.every(m => m?.isMesh && m.geometry.attributes.uv)) throw Error('Missing cup or UVs');
        if (!meshes[0].material.map || meshes.slice(1).some(m => m.material.map)) throw Error('Misplaced decoration');
        return { ids, design: c.design, pick: c.pick };
      });
      const zone = await new GLTFExporter().parseAsync(root, { binary: true });
      const exported = (await new GLTFLoader().parseAsync(zone, '')).scene;
      for (const { ids } of parts) {
        if (!ids.every(id => exported.getObjectByName(id)?.isMesh)) throw Error('Missing reloaded part');
      }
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
      return { shelf, phone, side, revision: T.REVISION, designs, held, returned, full, stained, washed, distinct, shared, restocked, parts,
        slots: cups.slots.map(p => p.toArray()), grip: cup.grip, before, raw };
    });
    for (const [name, png] of Object.entries({ shelf, phone, side })) {
      fs.writeFileSync(path.join(output, name + '.png'), Buffer.from(png.split(',')[1], 'base64'));
    }
    fs.writeFileSync(path.join(output, 'measurements.json'), JSON.stringify(report, null, 2) + '\n');
    assert.deepEqual(errors, []);
    assert.deepEqual(report.designs, ['blue-stripes', 'mustard-stripes', 'red-dots']);
    assert.ok(report.held && report.returned === 1);
    assert.ok(report.full && report.stained && report.washed);
    assert.deepEqual([report.distinct, report.shared, report.restocked], [11, 1, 3]);
    assert.deepEqual(report.parts.map(c => c.design), report.designs);
    assert.ok(report.parts.every(c => c.ids.length === 6));
    const baseline = JSON.parse(fs.readFileSync(path.join(__dirname, 'measurements.json')));
    assert.deepEqual(report.slots, baseline.slots);
    assert.deepEqual(report.grip, baseline.grip);
    for (const sample of [report.before, report.raw]) {
      assert.deepEqual(sample.sides, [0, 0, 0, 0]);
      assert.equal(sample.meshes, 4);
      assert.equal(sample.triangles, 5856);
      [-.04, 0, -.04, .075, .09, .04].forEach((value, i) =>
        assert.ok(Math.abs([...sample.min, ...sample.max][i] - value) < 1e-6));
    }
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
