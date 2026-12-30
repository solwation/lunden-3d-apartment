// #3440. Serve the checkout with three@0.170.0 in node_modules. Use tools/browsertest.sh.
const { launch } = require('./testkit.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [origin, out] = process.argv.slice(2);

async function compare() {
  const { AvatarPreview } = await import('/src/avatarpreview.js');
  const { chooseFace } = await import('/src/olofname.js');
  const { updatePortrait } = await import('/src/olofportrait.js');
  const { faceOf } = await import('/src/config.js');
  const canvas = document.createElement('canvas'), preview = new AvatarPreview(canvas);
  preview.resize(280, 330);
  const strip = document.createElement('canvas');
  const ctx = strip.getContext('2d');
  const results = [];
  for (const [i, face] of [1, 3, 8].entries()) {
    const look = chooseFace('Prov', { ...H.looks[i], age: i * 5, bodyBuild: i * 4 }, face);
    const view = { view: 'face', yaw: i * .35, glide: false };
    preview.show(look, view);
    const a = preview.avatar;
    await a.ensurePortrait();
    if (!a.portrait || a.portrait.face.name === 'OlofFace' || faceOf(a.look) !== face) throw Error('Wrong portrait');
    a.greetingSmile = i === 1 ? 1 : 0;
    a.material.userData.u.uMouth.value = i === 2 ? .7 : 0;
    updatePortrait(a);
    preview.show(look, view);
    if (preview.avatar !== a) throw Error('Changed avatar');
    const mesh = a.portrait.face;
    const weight = k => mesh.morphTargetInfluences[mesh.morphTargetDictionary[k]];
    results.push([face, weight('smile'), weight('speech'), mesh.geometry.index.count / 3]);
    if (!i) { strip.width = canvas.width * 3; strip.height = canvas.height; }
    ctx.drawImage(canvas, i * canvas.width, 0);
  }
  preview.dispose();
  return { results, image: strip.toDataURL().split(',')[1] };
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await launch();
  try {
    for (const tier of ['desktop', 'phone']) {
      const phone = tier === 'phone', errors = [], files = new Set();
      const page = await browser.newPage(phone ? {
        viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2,
      } : { viewport: { width: 1280, height: 720 } });
      await page.route('**/*', route => {
        const u = new URL(route.request().url());
        if (u.origin !== origin) { errors.push('External request'); return route.abort(); }
        if (/avatar-head-.*bin/.test(u.pathname)) files.add(u.pathname);
        return route.continue();
      });
      page.on('pageerror', e => errors.push(e.message));
      await page.addInitScript(() => {
        let seed = 3440;
        Math.random = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
      });
      await page.goto(origin + '/tools/verify-avatar-head.html' + (phone ? '?lowmem' : ''));
      await page.waitForFunction(() => window.__ready);
      const { results, image } = await page.evaluate(compare);
      console.log(tier, results);
      assert.equal(results[1][1], 1);
      assert.ok(results[2][2] > .6);
      assert.deepEqual([...files], ['/models/avatar-head-' + tier + '.bin']);
      assert.deepEqual(errors, []);
      fs.writeFileSync(out + '/' + tier + '.png', Buffer.from(image, 'base64'));
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
