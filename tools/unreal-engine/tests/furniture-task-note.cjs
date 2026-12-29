// #3415. Compare the web cup cupboard with test_furniture_task_note.py.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/furniture-task-note');
const origin = 'http://127.0.0.1:8415';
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
    const results = [], shelf = [];
    for (const phase of ['start', 'off', 'restart', 'on']) {
      if (phase === 'start' || phase === 'restart') {
        await page.goto(origin + '/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=4.1,8.5,0,0,0', { waitUntil: 'domcontentloaded' });
        await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 240000, polling: 300 });
        await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
      }
      const { png, ...info } = await page.evaluate(phase => {
        const { cups, tasks, renderer, focus, camera, player, step, testMode, touch, world, use, showTaskNote } = window.__app;
        renderer.setAnimationLoop(null);
        touch.enabled = true;
        const cab = cups.cabinet, mesh = tasks.card.object;
        if (phase === 'off' || phase === 'on') document.getElementById('furniture-btn').click();
        if (!cab.isOpen) cab.toggle();
        cab.update(1);
        mesh.updateWorldMatrix(true, false);
        const point = mesh.getWorldPosition(camera.position.clone());
        const normal = mesh.getWorldDirection(camera.position.clone());
        const eye = point.clone().addScaledVector(normal, .85);
        player.spawn(eye.x, eye.z, 0);
        step(0);
        camera.lookAt(point);
        camera.updateMatrixWorld(true);
        step(0);
        const target = focus().focused;
        testMode.setFull(true);
        testMode.draw();
        const png = renderer.domElement.toDataURL();
        if (!world.furnitureOn) use(tasks.card); // stale focus just after the menu switch
        if (target) use(target);
        const modal = !tasks.modalEl.hidden;
        if (modal) showTaskNote(false);
        return { phase, point: point.toArray(), eye: camera.position.toArray(), visible: mesh.visible,
          focus: target?.kind, modal, open: cab.isOpen, furniture: world.furnitureOn, preference: localStorage.getItem('lunden.furniture'), png };
      }, phase);
      fs.writeFileSync(path.join(output, 'web-' + phase + '.png'), Buffer.from(png.split(',')[1], 'base64'));
      results.push(info);
      console.log(info);
      // #3419. A door cycle with the furniture already off must leave the shelf empty.
      const cupView = await page.evaluate(phase => {
        const { cups, camera, player, step, focus, use, testMode, renderer } = window.__app;
        const door = cups.cabinet;
        if (!door.isOpen) door.toggle();
        door.update(1);
        const row = cups.cups.filter(c => c.state === 'cabinet');
        const point = cups.slots[1].clone();
        point.y += .045;
        player.spawn(4.3, point.z, 0);
        step(0);
        camera.lookAt(point);
        camera.updateMatrixWorld(true);
        step(0);
        const target = focus().focused;
        testMode.draw();
        const png = renderer.domElement.toDataURL();
        const visible = row.filter(c => c.model.visible).length;
        if (target?.kind === 'cup') use(target);
        const held = cups.cups.find(c => c.held);
        if (held) held.goHome();
        return { phase, visible, slots: row.map(c => c.slot).sort(), focus: target?.kind, held: !!held, png };
      }, phase);
      const { png: cupPng, ...sample } = cupView;
      fs.writeFileSync(path.join(output, 'cups-' + phase + '.png'), Buffer.from(cupPng.split(',')[1], 'base64'));
      shelf.push(sample);
      console.log(sample);
    }
    fs.writeFileSync(path.join(output, 'web.json'), JSON.stringify(results, null, 2) + '\n');
    for (const key of ['visible', 'modal', 'open', 'furniture']) assert.deepEqual(results.map(r => r[key]), [true, false, false, true], key);
    assert.deepEqual(results.map(r => r.focus), ['taskNote', 'appliance', 'appliance', 'taskNote']);
    assert.deepEqual(results.slice(1).map(r => r.preference), ['0', '0', '1']);
    fs.writeFileSync(path.join(output, 'cups.json'), JSON.stringify(shelf, null, 2) + '\n');
    for (const phase of shelf) assert.deepEqual(phase.slots, [0, 1, 2]);
    assert.deepEqual(shelf.map(s => s.visible), [3, 0, 0, 3]);
    assert.deepEqual(shelf.map(s => s.focus === 'cup'), [true, false, false, true]);
    assert.deepEqual(shelf.map(s => s.held), [true, false, false, true]);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
