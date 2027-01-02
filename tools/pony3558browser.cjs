// #3558: the two ponies close up, in every state and in their winter rugs. Serve the checkout (an older one shows the earlier model), then:
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/pony3558browser.cjs http://127.0.0.1:8137 OUT.jpg [low: as a phone draws them]
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out, low] = process.argv.slice(2);
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url())) errors.push(`${r.status()} ${r.url()}`); });
    page.on('console', (m) => { if (m.type() === 'error' && !/favicon|404/.test(m.text())) errors.push(m.text().slice(0, 600)); });
    await page.goto(origin + '/tools/ponyvisualtest.html' + (low ? '?low' : '')); await page.waitForFunction(() => window.ponyVisual?.ready, null, { timeout: 90000 });
    const r = await page.evaluate(() => {
      const { near, renderer: R, camera, scene, p } = ponyVisual, w = 480, h = 340, c = document.createElement('canvas'), g = c.getContext('2d'), cost = {};
      const views = [[0, 'idle', false], [1, 'idle', false], [1, 'walk', false, 2.8, 1.5], [0, 'graze', false, 2.8, 1.3, true], [1, 'pet', false, 1.5, .35], [0, 'watch', true], [1, 'idle', true, 2.8, 2.2], [0, 'walk', false, 20, 1]];
      c.width = 4 * w; c.height = 2 * h; R.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
      views.forEach((v, i) => { near(...v); g.drawImage(R.domElement, (i % 4) * w, Math.floor(i / 4) * h, w, h); });
      for (const [name, away, winter] of [['near', 2.6, false], ['far', 20, false], ['near winter', 2.6, true]]) {
        near(1, 'idle', winter, away); const all = { ...R.info.render }, shown = []; scene.traverse((o) => { if (o.isSkinnedMesh || /Blanket|blankets/.test(o.name)) { shown.push([o, o.visible]); o.visible = false; } });
        R.render(scene, camera); cost[name] = [all.calls - R.info.render.calls, all.triangles - R.info.render.triangles]; for (const [o, v] of shown) o.visible = v;
      }
      return { image: c.toDataURL('image/jpeg', .9).split(',')[1], cost };
    });
    fs.writeFileSync(out, Buffer.from(r.image, 'base64')); console.log(JSON.stringify(r.cost));
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
