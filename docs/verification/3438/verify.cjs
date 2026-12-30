// #3438. Offline living room check. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/bottles-after');
const origin = 'http://127.0.0.1:8438';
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
    await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=1.2,9.52,0,0,0',
      { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.things?.length, null, { timeout: 240000, polling: 300 });
    await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
    const images = await page.evaluate(async () => {
      const { player, camera, renderer, touch, testMode, step } = window.__app;
      renderer.setAnimationLoop(null);
      touch.enabled = true;
      player.spawn(1.3, 9.52, 0);
      step(0);
      const images = {};
      testMode.setFull(true);
      for (const [view, width, height, distance] of [['desktop', 1280, 720, .55], ['phone', 390, 844, .95]]) {
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        for (const [place, x, y, z] of [['rack', .312, 1.65, 9.52], ['cabinet', .422, 1.15, 10.91]]) {
          camera.position.set(x + distance, y + .06, z);
          camera.lookAt(x, y, z);
          camera.updateMatrixWorld(true);
          testMode.draw();
          images[view + '-' + place] = renderer.domElement.toDataURL();
        }
      }
      testMode.setFull(false);
      return images;
    });
    for (const [name, png] of Object.entries(images)) {
      fs.writeFileSync(path.join(output, name + '.png'), Buffer.from(png.split(',')[1], 'base64'));
    }
    const report = await page.evaluate(async () => {
      const T = await import('three');
      const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
      const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
      const { things, use, heldItem, step, toggleFurniture } = window.__app;
      const { WHISKIES, WINES, buildWhiskyBottle, buildWineBottle } = await import('/src/bottles.js');
      const products = new Set([...WHISKIES, ...WINES].map(s => s.name));
      const bottles = things.filter(t => products.has(t.name)); // the picnic has a separate bottle
      const check = (v, msg) => { if (!v) throw Error(msg); };
      const tick = () => step(1 / 60);
      const home = bottles.map(b => [b.name, ...b.home.pos.toArray(), b.kind]);
      // Exercise the same transform and return points as a furniture update.
      const { rearrange } = window.__app;
      const supports = rearrange.pieces.filter(p => ['besta', 'winerack'].includes(p.item.type) &&
        rearrange.looseOn(p).some(b => bottles.includes(b)));
      check(supports.length === 2, 'cabinet and rack');
      for (const dx of [.1, 0]) {
        const revision = rearrange.state.revision + 1;
        const pieces = {...rearrange.state.pieces};
        for (const p of supports) {
          const pos = new T.Vector3(), q = new T.Quaternion();
          p.home.decompose(pos, q, new T.Vector3());
          pos.x += dx;
          pieces[p.id] = {revision, pos:pos.toArray(), quat:q.toArray()};
        }
        rearrange.apply({...rearrange.state, revision, pieces});
        tick();
        bottles.forEach((b, i) => {
          const expected = new T.Vector3().fromArray(home[i], 1);
          expected.x += dx;
          check(b.model.position.distanceTo(expected) < .0001 && b.home.pos.distanceTo(expected) < .0001,
            b.name + ' did not follow its furniture by ' + dx);
        });
      }
      for (const b of bottles) {
        use(b.target); tick();
        check(heldItem() === b, b.name + ' take');
        b.placeAt(new T.Vector3(3.6, .47, 10.4)); tick();
        check(b.placed && Math.abs(b.model.position.y - .471) < .0001, b.name + ' contact');
        use(b.target); tick();
        use(b.backTarget); tick();
        check(!b.held && !b.placed && b.model.position.distanceTo(b.home.pos) < .0001, b.name + ' return');
      }
      const pours = {};
      for (const [kind, name] of [['whisky', 'whiskyglaset'], ['wine', 'vinglaset'], ['champagne', 'champagneglaset']]) {
        const glass = things.find(t => t.name === name), b = bottles.find(t => t.kind === kind);
        use(glass.target); tick(); glass.placeAt(new T.Vector3(3.6, .47, 10.4)); tick();
        use(b.target); tick(); use(glass.target);
        for (let i = 0; i < 45; i++) step(1 / 30);
        check(glass.fill > .1 && glass.contents.main === kind, kind + ' pour');
        pours[kind] = glass.fill;
        use(b.backTarget); tick();
        use(glass.target); tick(); use(glass.backTarget); tick();
      }
      use(bottles[0].target); tick();
      toggleFurniture(false); tick(); toggleFurniture(true); tick();
      check(!heldItem() && !bottles[0].held, 'furniture reset');
      const fresh = new T.Group();
      for (const [list, build] of [[WHISKIES, buildWhiskyBottle], [WINES, buildWineBottle]]) {
        list.forEach((s, i) => fresh.add(build(i).model));
      }
      const binary = await new GLTFExporter().parseAsync(fresh, {binary:true});
      const reloaded = (await new GLTFLoader().parseAsync(binary, '')).scene;
      const measures = fresh.children.map(model => {
        const out = reloaded.getObjectByName(model.name);
        const box = new T.Box3().setFromObject(model, true), copy = new T.Box3().setFromObject(out, true);
        check(Math.abs(box.min.y) < .00001 && box.min.distanceTo(copy.min) < 1e-5 && box.max.distanceTo(copy.max) < 1e-5, model.name + ' export');
        let triangles = 0, maps = 0, meshes = 0;
        out.traverse(part => {
          if (!part.isMesh) return;
          meshes++;
          if (part.material.map) maps++;
          triangles += (part.geometry.index ?? part.geometry.attributes.position).count / 3;
        });
        check(maps === 1, model.name + ' label');
        return {id:model.name, triangles, meshes, min:box.min.toArray(), max:box.max.toArray()};
      });
      // Exercise the real Unreal household adapter after the gameplay test.
      // Use unrendered geometry, as the game can release CPU arrays after drawing.
      const { world } = window.__app;
      const { exportHomeThings } = await import('/tools/unreal-engine/export-home-things.js');
      const furniture = world.things.map(entry => {
        if (!products.has(entry.name)) return entry;
        const model = fresh.getObjectByName(entry.model.name);
        model.position.copy(entry.model.position);
        model.quaternion.copy(entry.model.quaternion);
        return {...entry, model};
      });
      const exported = await exportHomeThings({...world, things: furniture});
      const ids = exported.filter(row => row.type === 'bottle' && products.has(row.name)).map(row => row.id);
      check(new Set(ids).size === 14, 'Unreal carry IDs');
      return {home, pours, measures, ids, bytes:binary.byteLength};
    });
    fs.writeFileSync(path.join(output, 'measurements.json'), JSON.stringify(report, null, 2) + '\n');
    assert.deepEqual(errors, []);
    assert.equal(report.home.length, 14);
    assert.equal(report.measures.length, 14);
    console.log(report.pours, report.bytes);
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
