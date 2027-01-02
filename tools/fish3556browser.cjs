// #3556: the river's fish caught, at the surface and from under the water. Serve the checkout (an older one shows the earlier model), then:
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/fish3556browser.cjs http://127.0.0.1:8137 OUT.jpg [phone]
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out, phone] = process.argv.slice(2);
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url())) errors.push(`${r.status()} ${r.url()}`); });
    await page.goto(origin + '/tools/fishvisualtest.html' + (phone ? '?lowmem' : '')); await page.waitForFunction(() => window.fishVisual?.ready, null, { timeout: 90000 });
    const r = await page.evaluate(() => {
      const { show, renderer: R, camera } = fishVisual, w = 480, h = 300, c = document.createElement('canvas'), g = c.getContext('2d'), cost = {};
      const views = [['caught'], ['caught', 'abborre', true], ['caught', 'gädda', true], ['caught', 'öring', true], ['river', 'abborre'], ['river', 'gädda'], ['under', 'braxen'], ['under', 'ål']];
      c.width = 4 * w; c.height = 2 * h; R.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
      views.forEach((v, i) => { show(...v); cost[v.join(' ')] = [R.info.render.calls, R.info.render.triangles]; g.drawImage(R.domElement, (i % 4) * w, Math.floor(i / 4) * h, w, h); });
      return { image: c.toDataURL('image/jpeg', .9).split(',')[1], cost };
    });
    fs.writeFileSync(out, Buffer.from(r.image, 'base64')); console.log(JSON.stringify(r.cost));
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
