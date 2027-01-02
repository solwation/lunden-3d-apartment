// #3555: gulls, corvids and sparrows standing, walking, pecking, flying and far away. Serve the checkout (an older one shows the earlier models), then:
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/bird3555browser.cjs http://127.0.0.1:8137 OUT.jpg
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out] = process.argv.slice(2);
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url())) errors.push(`${r.status()} ${r.url()}`); });
    page.on('console', (m) => { if (m.type() === 'error' && !/favicon|404/.test(m.text())) errors.push(m.text().slice(0, 600)); });
    await page.goto(origin + '/tools/birdvisualtest.html'); await page.waitForFunction(() => window.birdVisual?.ready, null, { timeout: 90000 });
    const r = await page.evaluate(() => {
      const { show, renderer: R, camera } = birdVisual, w = 320, h = 220, c = document.createElement('canvas'), g = c.getContext('2d'), cost = {}, poses = [['sit'], ['walk'], ['peck'], ['fly'], ['glide'], ['sit', 12]], kinds = ['gull', 'crow', 'jackdaw', 'magpie', 'sparrow'];
      c.width = poses.length * w; c.height = kinds.length * h; R.setSize(w, h); camera.aspect = w / h;
      kinds.forEach((kind, y) => poses.forEach((p, x) => { show(kind, ...p); g.drawImage(R.domElement, x * w, y * h, w, h); cost[kind + (p[1] ? ' far' : '')] = [R.info.render.calls - 1, R.info.render.triangles - 2]; }));
      return { image: c.toDataURL('image/jpeg', .9).split(',')[1], cost };
    });
    fs.writeFileSync(out, Buffer.from(r.image, 'base64')); console.log(JSON.stringify(r.cost));
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
