// #3451. Offline loft bed check. Run at repository root with tools/browsertest.sh.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const root = process.cwd();
const output = path.resolve(process.argv[2] || '/tmp/loft-bed');
const origin = 'http://127.0.0.1:8451';
const three = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';

async function main() {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const phone = process.argv[3] === 'phone';
    const mode = phone ? 'phone' : 'desktop';
    const width = phone ? 844 : 1280, height = phone ? 390 : 720;
    const page = await browser.newPage({ viewport: { width, height }, hasTouch: phone, isMobile: phone, serviceWorkers: 'block' });
    const errors = [];
    page.on('pageerror', e => console.error(e.message) || errors.push(e.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      const file = url.href.startsWith(three) ? path.join(root, 'node_modules/three', url.pathname.slice(new URL(three).pathname.length))
        : url.origin === origin ? path.join(root, decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname)) : null;
      return file?.startsWith(root + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()
        ? route.fulfill({ path: file, contentType: file.endsWith('.mjs') ? 'text/javascript' : undefined }) : route.abort();
    });
    page.on('console', m => { if (m.text().startsWith('CHECK')) console.log(m.text()); });
    const load = async () => {
      await page.goto(origin + '/?test=lazy&shot&cloud=&freeze&weather=clear&mess=0&time=13' + (phone ? '&lowmem' : ''), { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.__app, null, { timeout: 180000, polling: 300 });
      await require(path.join(root, 'tools/testkit.cjs')).skipNameDialog(page);
      await page.evaluate(async () => {
        const a = window.__app;
        document.documentElement.requestFullscreen = undefined;
        document.getElementById('start-touch').click();
        a.renderer.setAnimationLoop(null);
        a.touch.enabled = true;
        await a.rearrange.ready;
        window.beds = a.rearrange.pieces.filter(p => p.item.type === 'bunk');
        window.bed = beds[0];
        window.check = (ok, text) => { if (!ok) throw Error(text); console.log('CHECK', text); };
        window.look = (x, y, z) => {
          const obj = bed.object, T = obj.position.constructor;
          const eye = obj.localToWorld(new T(.82, 0, z));
          a.player.spawn(eye.x, eye.z, 0);
          a.player.pos.y = eye.y;
          a.camera.position.y = a.player.eyeY = eye.y + 1.62;
          a.step(1/60);
          a.camera.lookAt(obj.localToWorld(new T(x,y,z)));
          a.camera.updateMatrixWorld(true);
          a.step(1/60);
          return a.focus().focused;
        };
      });
    };
    const shot = async (label, near = false) => {
      if (process.env.NO_DRAW) return;
      const result = await page.evaluate(({ width, height, near }) => {
        const { renderer, camera, testMode } = window.__app;
        const obj = bed.object, T = obj.position.constructor;
        const point = (...a) => obj.localToWorld(new T(...a));
        testMode.setFull(true);
        renderer.setPixelRatio(1);
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        camera.fov = near ? 53 : 80;
        camera.updateProjectionMatrix();
        camera.position.copy(near ? point(.99,1.21,.04) : point(1.78,1.12,.40));
        camera.lookAt(near ? point(-.28,.97,.12) : point(0,.88,.12));
        camera.updateMatrixWorld(true);
        testMode.draw();
        const data = { image: renderer.domElement.toDataURL(), error: renderer.getContext().getError() };
        testMode.setFull(false);
        return data;
      }, { width, height, near });
      assert.equal(result.error, 0);
      fs.writeFileSync(path.join(output, mode + '-' + label + '.png'), Buffer.from(result.image.split(',')[1], 'base64'));
    };
    await load();
    await page.evaluate(async () => {
      const a = window.__app, r = a.rearrange;
      check(!r.url && beds.length === 2 && a.bedCare.units.length === 6, 'local original and six berths');
      const { bedCareRows } = await import('/tools/unreal-engine/export-bedcare.js');
      const movable = r.pieces.map(p => ({...p})), nodeIds = new Map();
      for (const p of movable) p.object.traverse(o => { if (o.isMesh) nodeIds.set(o, o.uuid); });
      const { units } = bedCareRows({ world: { furniture: { movable } }, nodeIds,
        idOf: o => movable.find(p => p.object === o).id });
      check(units.length === 6 && units.every(u => u.rumpled[0]?.triangles.length), 'six default Unreal duvet rows');
      look(0,1.1,0);
      r.unlocked = true;
      check(r.enable(true), 'rearrange');
      for (const p of beds) check(r.fits(p, p.object.userData.variant.footprintFor('loft-none-0')), p.id + ' wall clearance');
    });
    if (!phone) await shot('bunk');
    await page.evaluate(async () => {
      const a = window.__app, r = a.rearrange;
      for (const p of beds) {
        check(!await r.toggleVariant(p) && r.message.includes('byrån'), 'obstruction ' + r.message);
      }
      const chest = bed.object.userData.variant.obstruction('loft-none-0');
      const lower = a.bedCare.units.find(u => u.piece === bed && u.index === 0);
      lower.apply(false);
      check(!lower.made, 'original lower bunk rumpled');
      check(r.begin(chest), 'select chest');
      const y = chest.object.position.y;
      a.camera.position.set(1.7,y+1.6,2.1);
      a.camera.lookAt(.7,y,3.8);
      r.update();
      check(r.valid && await r.confirm(), 'make space at the foot ' + [r.message,a.player.level,r.candidate?.elements]);
      check(!await r.toggleVariant(bed) && r.message.includes('vägglampan'), 'reading lamp ' + r.message);
      check(r.begin(bed), 'move away from wall lamps');
      a.camera.lookAt(.8,y,2.2);
      r.update();
      check(r.valid && await r.confirm(), 'clear of both lamps ' + [r.message,a.player.level,r.candidate?.elements]);
      check(r.begin(bed), 'select bed');
      a.showTerminal(true);
      document.getElementById('terminal-variant').click();
      await new Promise(resolve => setTimeout(resolve, 5));
      check(bed.object.userData.variant.choice === 'loft-none-0', 'empty desk ' + r.message);
      check(a.bedCare.units.length === 5 && bed.object.userData.interact.spots.length === 1, 'one loft berth');
      a.showTerminal(false);
    });
    if (!phone) await shot('empty');
    await page.evaluate(async () => {
      const a = window.__app, r = a.rearrange;
      r.begin(bed);
      a.showTerminal(true);
      const desk = document.getElementById('terminal-loft');
      check(!desk.hidden, 'desk controls');
      desk.querySelector('select').value = 'desktop';
      for (const box of desk.querySelectorAll('input')) box.click();
      document.getElementById('loft-apply').click();
      await new Promise(resolve => setTimeout(resolve, 5));
      check(bed.object.userData.variant.choice === 'loft-desktop-7', 'computer and all accessories');
      a.showTerminal(false);
      r.enable(false);
      const cup = a.cups.cups[0];
      cup.take();
      for (const [x, z] of [[-.25,.2],[-.26,-1],[.02,-.2]]) {
        const hit = look(x,.73,z);
        check(hit?.kind !== 'place' || Math.abs(hit.point.y - bed.object.position.y - .73) > .01, 'no desk support at ' + [x,z]);
      }
      const hit = look(-.25,.73,-.2);
      check(hit?.kind === 'place' && Math.abs(hit.point.y - bed.object.position.y - .73) < .001, 'cup beside computer ' + [hit?.kind,hit?.name,hit?.point?.toArray()]);
      a.use(hit);
      check(!cup.held && r.looseOn(bed).includes(cup), 'cup on desk');
      const other = a.cups.cups[1];
      other.take();
      check(look(-.25,.73,-.2)?.kind !== 'place', 'second cup blocked');
      other.goHome();
    });
    await shot('room');
    await shot('desk',true);
    const expected = await page.evaluate(async () => {
      const a = window.__app, r = a.rearrange, cup = a.cups.cups[0], obj = bed.object;
      const { BED_CARE } = await import('/src/config.js');
      const u = a.bedCare.units.find(u => u.piece === bed), duvet = u.duvet;
      const vertices = duvet.geometry.attributes.position.array.slice(), initial = cup.model.position.clone();
      check(obj.userData.bedCareCount === 1 && duvet.geometry.attributes.bedCare.array.every(x => x === 1), 'one marked quilt');
      const lie = () => {
        a.rest.begin(u.restTarget, u.restTarget.spots[0], { ...a.player.pos, yaw: 0 });
        a.rest.end();
      };
      lie();
      check(!u.made && duvet.morphTargetInfluences[0] === 1, 'lie down');
      const make = a.life.options(u.target).find(o => o.id === 'makeBed');
      make.run();
      a.life.runner.update(BED_CARE.seconds / 2);
      check(duvet.morphTargetInfluences[0] > 0 && duvet.morphTargetInfluences[0] < 1 &&
        vertices.every((v,i) => duvet.geometry.attributes.position.array[i] === v), 'one deformation');
      a.life.runner.update(BED_CARE.seconds);
      check(u.made && duvet.morphTargetInfluences[0] === 0 && initial.equals(cup.model.position), 'made without moving cup');
      r.enable(true);
      check(!await r.toggleVariant(bed), 'refuse to remove occupied desk');
      const local = obj.worldToLocal(initial.clone());
      check(r.begin(bed) && r.selected.loose.includes(cup), 'move including cup');
      for (let i=0; i<4; i++) r.rotate();
      a.camera.position.set(1.7, obj.position.y+1.6, 2.8);
      a.camera.lookAt(1.8, obj.position.y, 2.9);
      r.update();
      check(r.valid && await r.confirm(), 'confirm rotated bed ' + [r.message,a.player.level,r.candidate?.elements]);
      r.enable(false);
      check(obj.localToWorld(local).distanceTo(cup.model.position)<.001 && initial.distanceTo(cup.model.position)>.25, 'same relative pose');
      lie();
      a.player.spawn(1,1.3,0);
      a.player.pos.y = 0;
      a.player.eyeY = 1.62;
      a.step(0);
      window.dispatchEvent(new Event('pagehide'));
      check(!!JSON.parse(localStorage.getItem('lunden.playerWorld'))?.world, 'world persisted');
      return { position: cup.model.position.toArray(), matrix: obj.matrixWorld.toArray() };
    });
    await page.goto('about:blank');
    await load();
    await page.evaluate(async ({ position, matrix }) => {
      const a = window.__app, r = a.rearrange, cup = a.cups.cups[0], obj = bed.object;
      const unit = a.bedCare.units.find(u => u.piece === bed);
      check(obj.userData.variant.choice === 'loft-desktop-7' && unit.duvet.morphTargetInfluences[0] === 1, 'desk and bedding after reload');
      check(obj.matrixWorld.toArray().every((n,i) => Math.abs(n-matrix[i])<.001), 'bed pose after reload');
      const pillow = obj.worldToLocal(unit.restTarget.spots[0].pos.clone());
      check(Math.abs(pillow.x)<.001 && Math.abs(pillow.z+.507)<.001, 'same head end after reload');
      check(cup.model.position.toArray().every((n,i) => Math.abs(n-position[i])<.001), 'cup pose after reload ' + cup.model.position.toArray());
      const hit = look(-.25, .79, -.2);
      check(hit === cup.target, 'aim after reload ' + [hit?.kind,hit?.name]);
      a.use(hit);
      check(cup.held && a.heldItem() === cup, 'pick up after reload');
      cup.goHome();
      r.unlocked = true;
      r.enable(true);
      check(await r.toggleVariant(bed, 'loft-laptop-0'), 'laptop');
      check(obj.getObjectByName('DeskItems').children.some(m => m.name === 'Laptop'), 'laptop model');
      check(await r.restoreOriginal(bed) && a.bedCare.units.length === 6 && !obj.getObjectByName('LoftBed'), 'restore original bunk');
      const [lower, upper] = a.bedCare.units.filter(u => u.piece === bed);
      check(!lower.made && upper.made && obj.userData.interact.spots.length === 2, 'independent original berth states');
      check(!a.world.cupSurfaces.some(m => m.userData.loftDesk), 'no stray desk surfaces');
    }, expected);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
