// #3096 / #2966. Use the same scene, fish clock and horizontal field of view as river-fish-web.cjs.
// Keep the full app loaded between views, and hide only the target instances in the second exposure.
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base, input, out, mode] = process.argv.slice(2);
if (!['--original', '--corrected', '--selected'].includes(mode)) throw Error('Choose --original, --corrected or --selected');
const { original, views } = JSON.parse(fs.readFileSync(input));
const result = { views: [], errors: [] };
const paths = mode === '--selected' ? views : original;
const shots = [['pike', paths[2]], ['school', paths[0]]];
if (mode !== '--original') shots.push(['bank', views[1]]);
fs.mkdirSync(out, { recursive: true });
const save = () => fs.writeFileSync(path.join(out, 'web.json'), JSON.stringify(result, null, 2) + '\n');

(async () => {
  const browser = await kit.launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    if (process.env.THREE_DIR) {
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', route => route.fulfill({ contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length)) }));
    }
    await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Fisktest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
    const page = await ctx.newPage();
    page.on('pageerror', e => { result.errors.push(e.message); save(); });
    await page.goto(base + '/?test=lazy&shot&cloud=&mp=0&time=13&month=7&weather=clear&freeze&wind=0', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.riverFish && window.__app?.riverFlora, null, { timeout: 600000, polling: 500 });
    await page.evaluate(() => {
      __app.renderer.setAnimationLoop(null);
      document.getElementById('player-skip')?.click();
      document.getElementById('start-touch').click();
    });
    for (const [name, view] of shots) {
      // Compare the same horizontal position even if additional eyes now pass the prefilter.
      if (view.comparison) view.eyeCm = view.comparison[0][mode === '--original' ? 'before' : 'after'];
      console.log('Rendering', name);
      const row = await page.evaluate(async view => {
        const a = __app, F = a.riverFish, { RIVER_FISH } = await import('/src/config.js');
        a.showOverlay(false);
        const ms = (RIVER_FISH.epoch + view.clock) * 1000;
        F.sync.now = () => ms;
        F.sync.offset = 0;
        F.net = null;
        const [ex, ey, ez] = view.eyeCm, [tx, ty, tz] = view.lookCm, cam = a.camera;
        a.day.hour = (44800 + view.clock) / 3600;
        a.day.paused = true;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        cam.fov = 2 * Math.atan(Math.tan(30 * Math.PI / 360) / cam.aspect) * 180 / Math.PI;
        cam.updateProjectionMatrix();
        cam.lookAt(tx / 100, tz / 100, ty / 100);
        cam.updateMatrixWorld(true);
        a.riverFlora.update(0, cam.position, false, false, 7);
        F.sOff.clear();
        F.update(0, false, 1);
        a.testMode?.setFull(true);
        a.testMode?.draw();
        F.sOff.clear();
        F.update(0, false, 1);
        const mesh = F.fish, array = mesh.instanceMatrix.array, backup = array.slice();
        const fish = F.shown.flatMap((f, index) => {
          if (!view.fish.includes(f.id)) return [];
          const xyz = Array.from(array.slice(index * 16 + 12, index * 16 + 15));
          const point = cam.position.clone().fromArray(xyz).project(cam);
          return [{ id: f.id, species: f.species, index, xyz, ndc: point.toArray() }];
        });
        const { width, height } = a.renderer.domElement;
        const canvas = Object.assign(document.createElement('canvas'), { width, height });
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        function capture() {
          a.renderer.render(a.scene, cam);
          ctx.drawImage(a.renderer.domElement, 0, 0);
          return { image: canvas.toDataURL().split(',')[1], pixels: ctx.getImageData(0, 0, width, height).data };
        }
        const shown = capture();
        for (const { index } of fish) array.fill(0, index * 16, index * 16 + 12);
        mesh.instanceMatrix.needsUpdate = true;
        const bare = capture();
        array.set(backup);
        mesh.instanceMatrix.needsUpdate = true;
        let changed = 0;
        const bounds = [width, height, -1, -1];
        for (let i = 0; i < shown.pixels.length; i += 4) {
          if (![0, 1, 2].some(c => Math.abs(shown.pixels[i + c] - bare.pixels[i + c]) > 6)) continue;
          const x = i / 4 % width, y = Math.floor(i / 4 / width);
          bounds[0] = Math.min(bounds[0], x);
          bounds[1] = Math.min(bounds[1], y);
          bounds[2] = Math.max(bounds[2], x);
          bounds[3] = Math.max(bounds[3], y);
          changed++;
        }
        return { t: F.sync.t, hour: a.day.hour, eye: cam.position.toArray(), width, height, fish, changed,
          bounds: changed ? bounds : null, shown: shown.image, bare: bare.image };
      }, view);
      for (const key of ['shown', 'bare']) {
        fs.writeFileSync(path.join(out, name + '-' + key + '.png'), Buffer.from(row[key], 'base64'));
        delete row[key];
      }
      result.views.push({ name, ...row });
      save();
      console.log(name, row.t, row.changed);
      if (row.t !== view.clock || row.fish.length !== view.fish.length ||
          row.eye.some((x, i) => Math.abs(x * 100 - view.eyeCm[[0, 2, 1][i]]) > 0.01) ||
          row.fish.some(f => f.ndc.some(x => Math.abs(x) > 1))) throw Error(name + ' outside view or wrong fish clock');
    }
    // #2664 threshold. Only the fixed pike view at walking height looks straight into the deck.
    for (const { name, changed } of result.views) {
      const hidden = mode === '--corrected' && name === 'pike';
      if ((changed < 12) !== hidden) throw Error(name + ' unexpected fish visibility');
    }
    if (result.errors.length) throw Error(result.errors.join('\n'));
  } finally { save(); await browser.close(); }
})().catch(e => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
