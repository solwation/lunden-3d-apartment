// #3422: browser reference for Windows. tools/browsertest.sh node tools/secretarymove3422.cjs ORIGIN [OUT]
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out = 'docs/verification/3422/web'] = process.argv.slice(2);
const three = path.join(__dirname, '../node_modules/three/');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1120, height: 700 } });
    await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', r => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    const errors = [];
    // Close the first page before creating another in the same profile to release its WebGL context.
    async function open() {
      const page = await ctx.newPage();
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(origin + '/?test=lazy&time=12&month=6&freeze&cloud=&secret=0&at=4.39,9.78,90,0', { waitUntil: 'commit' });
      await page.waitForFunction(() => window.__app?.renderer, null, { timeout: 300000 });
      await page.evaluate(async () => {
        const { renderer, world, things, rearrange: r, scene } = __app;
        renderer.setAnimationLoop(null);
        __app.showOverlay(false);
        if (r.url) throw Error('Expected an offline layout');
        const desk = r.pieces.find(p => p.item.type === 'secretary');
        const flap = world.furnitureTargets.find(t => t.name === 'sekretären');
        const drawers = world.furnitureTargets.filter(t => t !== flap && t.object?.parent === flap.object.parent);
        const items = things.filter(t => drawers.includes(t.drawer));
        const car = items.find(t => t.name === 'leksaksbilen');
        const chalk = items.find(t => t.name === 'kritorna');
        const check = (v, msg) => { if (!v) throw Error(msg); };
        check(drawers.length === 8 && items.filter(t => !t.secret).length === 11, 'drawer inventory');
        const T = await import('three');
        const pos = o => o.getWorldPosition(new T.Vector3());
        function toggle(t) {
          t.toggle(); t.update(1);
          scene.updateMatrixWorld(true);
        }
        function verify(except) {
          scene.updateMatrixWorld(true);
          for (const t of items) {
            if (t === except) continue;
            const expect = t.homeMatrix();
            check(t.model.parent === t.drawer.inside && t.model.matrixWorld.elements.every((v,i) => Math.abs(v - expect.elements[i]) < 1e-6), t.name);
            check(pos(t.backTarget.pickable).distanceTo(pos(t.model)) < 0.04, 'return target ' + t.name);
          }
          check(items.filter(t => t.secret && t.model.visible).length === 1, 'secret visibility');
        }
        window.ref = { desk, flap, drawers, items, car, chalk, T, pos, verify, check, toggle, r };
      });
      return page;
    }
    const moved = [3.15, 0, 8.85];
    let page = await open();
    const count = await page.evaluate(async moved => {
      const { desk, r, items, pos, verify, check, T } = ref;
      verify();
      const old = items.map(t => pos(t.model).applyMatrix4(desk.home.clone().invert()));
      r.unlocked = true;
      check(r.enable(true) && r.begin(desk), r.message);
      r.candidate = new T.Matrix4().makeTranslation(...moved);
      r.valid = true; // Fixed layout fixture, independent of cursor, like rearrangefollowtest.html.
      check(await r.confirm(), r.message);
      verify();
      items.forEach((t,i) => check(old[i].applyMatrix4(r.candidate).distanceTo(pos(t.model)) < 1e-5, 'move ' + t.name));
      return items.length;
    }, moved);
    console.log('Moved and rotated', count, 'drawer items');
    await page.close();
    page = await open();
    await page.evaluate(moved => {
      const { pos, desk, T, verify, check } = ref;
      check(pos(desk.object).distanceTo(new T.Vector3(...moved)) < 1e-5 && desk.object.getWorldQuaternion(new T.Quaternion()).angleTo(new T.Quaternion()) < 1e-5, 'persisted pose');
      verify();
    }, moved);
    const shot = async (name, eye, aim) => {
      const url = await page.evaluate(({eye,aim}) => {
        const { scene, camera, renderer } = __app;
        camera.position.set(...eye); camera.lookAt(...aim);
        camera.updateMatrixWorld(); scene.updateMatrixWorld(true);
        __app.detail()?.update(camera);
        renderer.render(scene, camera);
        return renderer.domElement.toDataURL();
      }, {eye,aim});
      fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(url.split(',')[1], 'base64'));
    };
    await shot('wall', [4.39,.87,9.78], [5.45,.78,9.1]);
    await page.evaluate(() => {
      const { toggle, car, verify, pos, check } = ref;
      const before = pos(car.model);
      toggle(car.drawer); verify();
      check(pos(car.model).z - before.z > .19, 'car followed open drawer');
    });
    await shot('car', [3.13,.91,9.53], [3.18,.58,9.19]);
    await page.evaluate(() => {
      const { toggle, car, chalk, flap, verify, pos, check, T } = ref;
      car.target.toggle();
      check(__app.heldItem() === car, 'picked up car');
      toggle(car.drawer); check(car.target.blocked, 'closed drawer blocks return');
      toggle(car.drawer); check(!car.target.blocked, 'open drawer allows return');
      car.target.toggle(); verify();
      car.target.toggle(); car.placeAt(new T.Vector3(4,0,9), 0);
      ref.outside = pos(car.model);
      toggle(car.drawer); toggle(flap); toggle(chalk.drawer);
      verify(car);
    });
    await shot('crayons', [3.32,1.35,9.27], [3.35,.93,9.15]);
    await page.evaluate(async () => {
      const { toggle, car, drawers, flap, r, desk, verify, check, outside, pos } = ref;
      for (const d of drawers) {
        if (!d.isOpen) toggle(d);
        verify(car); toggle(d);
      }
      toggle(flap);
      r.unlocked = true;
      check(r.enable(true) && await r.restoreOriginal(desk), r.message);
      check(pos(car.model).distanceTo(outside) < 1e-6 && car.placed, 'placed car stayed outside');
      verify(car);
      toggle(car.drawer); car.target.toggle(); car.target.toggle(); verify();
    });
    assert.deepEqual(errors, []);
    console.log('PASS saved layout, eight drawers, pickup, blocked return, placed item and restore');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
