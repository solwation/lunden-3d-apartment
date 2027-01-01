// #3553: the squirrels close up and far away, in every movement and in the winter coat. Serve the checkout (an older one shows the earlier model), then:
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/squirrel3553browser.cjs http://127.0.0.1:8137 OUT.jpg [phone]
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out, phone] = process.argv.slice(2);
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url())) errors.push(r.url()); }); page.on('console', (m) => m.type() === 'error' && !/status of 404/.test(m.text()) && errors.push(m.text().slice(0, 300)));
    await page.goto(origin + '/tools/squirrelvisualtest.html' + (phone ? '?lowmem' : '')); await page.waitForFunction(() => window.squirrelVisual?.ready, null, { timeout: 90000 });
    const r = await page.evaluate(async () => {
      const { squirrels: s, scene, camera, renderer: R, arrange, constructionMs } = squirrelVisual, w = 480, h = 300, c = document.createElement('canvas'), g = c.getContext('2d'), cost = {};
      const views = [['idle', .7, .4, 1.3], ['idle', 1.5, .3, .1], ['run', .9, .35, 1.1], ['climb', .9, .35, 1.1], ['eat', .5, .4, 1.3], ['flick', -1, .4, -1], ['idle', 2, 1, 5.5, true], ['idle', .7, .4, 1.3, false, 11]];
      c.width = 4 * w; c.height = 2 * h; R.setSize(w, h); camera.aspect = w / h;
      for (const [i, [state, x, y, z, far = false, month = 7]] of views.entries()) {
        arrange(state, far, month); camera.fov = far ? 14 : 40; camera.position.set(x, y, z); camera.lookAt(0, .15, 0); camera.updateProjectionMatrix(); camera.updateMatrixWorld(); R.render(scene, camera); g.drawImage(R.domElement, i % 4 * w, (i >> 2) * h);
        if (!i || far) { const shown = s.animals.filter((a) => a.group.visible), all = { ...R.info.render }; shown.forEach((a) => { a.group.visible = false; }); R.render(scene, camera); cost[far ? 'far' : 'near'] = [(all.calls - R.info.render.calls) / shown.length, Math.round((all.triangles - R.info.render.triangles) / shown.length)]; }
      }
      return { image: c.toDataURL('image/jpeg', .9).split(',')[1], cost, constructionMs: Math.round(constructionMs) };
    });
    fs.writeFileSync(out, Buffer.from(r.image, 'base64')); console.log(JSON.stringify({ perAnimal: r.cost, constructionMs: r.constructionMs }));
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
