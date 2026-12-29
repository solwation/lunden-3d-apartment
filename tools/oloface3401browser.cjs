// #3401: an Olof name keeps his face through the mirror, in the real app. tools/browsertest.sh node tools/oloface3401browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out = 'docs/verification/3401'] = process.argv.slice(2);
const three = path.join(__dirname, '../node_modules/three/');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1000, height: 760 } });
    await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', r => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    const page = await ctx.newPage(), errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/src/avatarpreview.js*', async r => { // expose the preview: its portrait loads after the first draw
      const response = await r.fetch();
      await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; if (canvas.id) window.__preview = this;') });
    });
    await page.goto(origin + '/?test=lazy&time=12&month=1&freeze&cloud=', { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.avatarCustomizer, null, { timeout: 300000 });
    await page.evaluate(() => { __app.renderer.setAnimationLoop(null); __app.showOverlay(false); });
    const look = () => page.evaluate(() => ({ ...__app.ghosts.myLook }));
    const tabs = () => page.locator('[data-category]:visible').allTextContents();
    const face = async () => { // the preview's own portrait, loaded and drawn
      await page.waitForFunction(() => { const a = window.__preview?.avatar; if (a?.portrait) return true; __preview?.renderer.render(__preview.scene, __preview.camera); return false; }, null, { timeout: 60000, polling: 200 });
      assert.equal((await look()).olofPortrait, true);
    };

    // Anyone else: every choice, the ordinary reset.
    assert.equal((await look()).olofPortrait, undefined);
    await page.evaluate(() => __app.openAvatarCustomizer());
    assert.deepEqual(await tabs(), ['Kropp', 'Hår', 'Ansikte', 'Kläder', 'Tillbehör']);
    assert.equal(await page.locator('#avatar-reset-btn').textContent(), 'Återställ');
    await page.locator('[data-category=face]').click();
    await page.locator('[data-preview-view=face]').click();
    const id = (await look()).face === 7 ? 2 : 7;
    await page.locator('[data-shape=face]').fill(String(id));
    assert.equal((await look()).face,id);
    await page.waitForFunction(id=>window.__preview?.avatar?.portrait && __preview.avatar.look.face===id,id,{timeout:90000});
    await page.locator('[data-shape=face]').scrollIntoViewIfNeeded();
    await page.screenshot({path:out+'/mirror.png'});
    await page.locator('[data-category=hair]').click(); // left open: the tab an Olof does not have
    await page.locator('#avatar-save-btn').click();

    assert.equal(await page.evaluate(async()=>{
      const {decodeAvatarLook}=await import('/src/config.js');
      return decodeAvatarLook(localStorage.getItem('lunden.avatar')).face;
    }),id);
    // The anonymous player types the name.
    await page.evaluate(() => { __app.leaderboard.input.value = 'Olof'; __app.leaderboard.confirmName(); });
    const olof = await look();
    assert.equal(olof.olofPortrait, true, 'the face follows a name typed during the session');
    assert.match(await page.evaluate(() => __app.ghosts.avatarCode), /s9/);

    await page.evaluate(() => __app.openAvatarCustomizer());
    assert.deepEqual(await tabs(), ['Kropp', 'Ansikte', 'Kläder', 'Tillbehör']);
    assert.equal(await page.locator('[data-category][aria-selected=true]').textContent(), 'Kropp');
    assert.equal(await page.locator('#avatar-reset-btn').textContent(), 'Återställ till Olof');
    await face();

    // Every choice still offered works and keeps the face.
    await page.locator('#avatar-height').fill('160');
    await page.locator('[data-category=face]').click();
    assert.deepEqual(await page.locator('[data-panel=face] input:visible').evaluateAll(a => a.map(e => e.dataset.shape)), ['neck']);
    await page.locator('[data-shape=neck]').fill('6');
    await page.locator('[data-category=accessories]').click();
    assert.equal(await page.locator('select[data-type=lipstick]:visible').count(), 0);
    await page.locator('select[data-type=glasses]').selectOption('2');
    await page.locator('[data-category=clothes]').click();
    await page.locator('button[data-type=top][data-index="3"]').click();
    const edited = await look();
    assert.deepEqual([edited.height, edited.neck, edited.glasses], [160, 6, 2]);
    assert.notEqual(edited.top, olof.top);
    await page.locator('[data-preview-view=face]').click();
    await face();
    const delta=await page.evaluate(()=>{
      const a=__preview.avatar;
      return a.portrait.root.position.y-a.material.userData.u.uNeck.value;
    });
    assert.ok(Math.abs(delta-.107)<.00001,'Olof follows the neck slider together with his glasses');
    await page.waitForTimeout(400);
    await page.screenshot({ path: out + '/edited-desktop.png' });

    await page.locator('#avatar-random-btn').click();
    const random = await look();
    for (const key of ['skin', 'hair', 'style', 'gender', 'facial', 'age', 'noseSize', 'olofPortrait']) assert.deepEqual(random[key], olof[key], key);

    await page.locator('#avatar-reset-btn').click();
    assert.deepEqual(await look(), olof, 'the whole Olof is back');
    await face();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator('[data-preview-view=body]').click();
    await page.waitForTimeout(400);
    await page.screenshot({ path: out + '/reset-phone.png' });
    const footer = await page.locator('.customizer-footer button').evaluateAll(b => b.map(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && e.scrollWidth <= e.clientWidth; }));
    assert.deepEqual(footer, [true, true, true], 'the footer fits a phone');
    await page.locator('#avatar-save-btn').click();
    assert.equal((await look()).olofPortrait, true);
    assert.doesNotMatch(await page.evaluate(() => localStorage.getItem('lunden.avatar')), /s9/);
    assert.deepEqual(errors, []);
    console.log('PASS #3401');
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
