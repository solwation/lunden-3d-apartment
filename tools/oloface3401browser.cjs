// #3401/#3421: choose faces in the real mirror, reload on a touch phone. tools/browsertest.sh node tools/oloface3401browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out = 'docs/verification/3421/web'] = process.argv.slice(2);
const three = path.join(__dirname, '../node_modules/three/');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const errors = [];
    let page;
    const start = async options => {
      const ctx = await browser.newContext(options);
      await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', r => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
      page = await ctx.newPage();
      page.setDefaultTimeout(90000); // SwiftShader may need longer than 30s for the first new materials.
      page.on('pageerror', e => errors.push(e.message));
      await page.route('**/src/avatarpreview.js*', async r => { // expose the preview: its portrait loads after the first draw
        const response = await r.fetch();
        await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; if (canvas.id) window.__preview = this;') });
      });
      await page.goto(origin + '/?test=lazy&time=12&month=1&freeze&cloud=', { waitUntil: 'commit' });
      await page.waitForFunction(() => window.__app?.avatarCustomizer, null, { timeout: 300000 });
      await page.evaluate(() => { __app.renderer.setAnimationLoop(null); __app.showOverlay(false); });
    };
    await start({ viewport: { width: 1000, height: 760 } });
    const look = () => page.evaluate(() => ({ ...__app.ghosts.myLook }));
    const tabs = () => page.locator('[data-category]:visible').allTextContents();
    const face = async () => { // the preview's own portrait, loaded and drawn
      await page.waitForFunction(() => { const a = window.__preview?.avatar; if (a?.human ? a.human.person : a?.portrait) return true; __preview?.renderer.render(__preview.scene, __preview.camera); return false; }, null, { timeout: 60000, polling: 200 });
      assert.equal((await look()).olofPortrait, true);
    };

    const names = ['Neutral', 'Smalt', 'Brett', 'Markerad käke', 'Spetsig haka', 'Kantigt', 'Avlångt', 'Kort', 'Hjärtformat'];
    const options = () => page.locator('#avatar-faces label').allTextContents();
    const choice = i => page.locator('#avatar-faces input[value="' + i + '"]');
    const selected = async () => Number(await page.locator('#avatar-faces :checked').inputValue());
    const randomFaceButton = page.getByRole('button', { name: 'Slumpa nytt ansikte' });
    const checkPreview = async id => {
      assert.equal(await selected(), id);
      await page.waitForFunction(id => {
        const a = window.__preview?.avatar;
        return (a?.human ? a.human.person : a?.portrait) && (a.look.olofPortrait ? 9 : a.look.face ?? 0) === id;
      }, id, { timeout: 90000 });
    };
    const otherChoices = ({ faceChoice, face, ...rest }) => rest;
    const checkShuffle = async () => {
      const was = await selected(), previous = await look();
      await randomFaceButton.click();
      const next = await selected();
      assert.notEqual(next, was);
      assert(next >= 0 && next < names.length);
      assert.deepEqual(otherChoices(await look()), otherChoices(previous));
      return next;
    };
    // Anonymous player. Keyboard, pointer, shuffle and the preview use the same face.
    assert.equal((await look()).olofPortrait, undefined);
    await page.evaluate(() => __app.openAvatarCustomizer());
    assert.deepEqual(await tabs(), ['Kropp', 'Hår', 'Ansikte', 'Kläder', 'Tillbehör', 'Röst']);
    assert.equal(await page.locator('#avatar-reset-btn').textContent(), 'Återställ');
    await page.locator('[data-category=face]').click();
    assert.deepEqual(await options(), names);
    assert.equal(await selected(), (await look()).face ?? 0);
    await choice(1).check();
    await choice(1).press('ArrowRight');
    await checkPreview(2);
    const before = await page.locator('#avatar-preview-canvas').screenshot();
    await checkPreview(await checkShuffle());
    assert(!before.equals(await page.locator('#avatar-preview-canvas').screenshot()));
    const id = await checkShuffle();
    await checkPreview(id);
    await page.screenshot({path:out+'/mirror.png'});
    await page.locator('[data-category=hair]').click(); // left open: the tab an Olof does not have
    await page.locator('#avatar-save-btn').click();

    assert.equal(await page.evaluate(async () => {
      const { decodeAvatarLook, faceOf } = await import('/src/config.js');
      return faceOf(decodeAvatarLook(localStorage.getItem('lunden.avatar')));
    }), id);
    // The anonymous player types the name.
    await page.evaluate(() => { __app.leaderboard.input.value = 'Olof'; __app.leaderboard.confirmName(); });
    const olof = await look();
    assert.equal(olof.olofPortrait, true, 'the face follows a name typed during the session');
    assert.match(await page.evaluate(() => __app.ghosts.avatarCode), /s9/);

    await page.evaluate(() => __app.openAvatarCustomizer());
    assert.deepEqual(await tabs(), ['Kropp', 'Ansikte', 'Kläder', 'Tillbehör', 'Röst']);
    assert.equal(await page.locator('[data-category][aria-selected=true]').textContent(), 'Kropp');
    assert.equal(await page.locator('#avatar-reset-btn').textContent(), 'Återställ till Olof');
    await face();

    // Every choice still offered works and keeps the face.
    await page.locator('#avatar-height').fill('160');
    await page.locator('[data-category=face]').click();
    assert.deepEqual(await page.locator('[data-panel=face] input[type=range]:visible').evaluateAll(a => a.map(e => e.dataset.shape)), ['neck']);
    assert.deepEqual(await options(), [...names, 'Olof']);
    await checkPreview(9);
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
    assert.ok(await page.evaluate(() => { // #3440: his head is on the shared person's neck, and his are the only eyes
      const { person, head } = __preview.avatar.human;
      return head.root.parent === person.getObjectByName('head') && !person.getObjectByName('Eyes') && head.face.visible;
    }));
    await page.locator('#avatar-random-btn').click();
    const random = await look();
    for (const key of ['skin', 'hair', 'style', 'gender', 'facial', 'age', 'noseSize', 'olofPortrait']) assert.deepEqual(random[key], olof[key], key);

    await page.locator('#avatar-reset-btn').click();
    assert.deepEqual(await look(), olof, 'the whole Olof is back');
    await face();
    await page.locator('[data-category=face]').click();
    await page.screenshot({ path: out + '/portrait.png' });
    await randomFaceButton.click();
    assert((await selected()) < 9);
    assert.equal((await look()).olofPortrait, undefined);
    assert((await tabs()).includes('Hår'));
    await page.locator('#avatar-random-btn').click();
    assert.equal((await selected()), (await look()).face);
    assert.equal((await look()).olofPortrait, undefined);
    await page.locator('[data-shape=neck]').fill('6');
    await choice(8).check();
    // Return the list to its top after the neck control scrolled into view.
    await page.locator('[data-category=face]').click();
    await checkPreview(8);
    await page.locator('#avatar-save-btn').click();

    // Restart in the same isolated storage with a phone viewport and touch input.
    const storageState = await page.context().storageState();
    await page.context().close();
    await start({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, storageState });
    assert.deepEqual(await page.evaluate(() => [innerWidth, innerHeight, navigator.maxTouchPoints > 0]), [390, 844, true]);
    assert.deepEqual([(await look()).face, (await look()).neck], [8, 6]);
    await page.evaluate(() => __app.openAvatarCustomizer());
    await page.locator('[data-category=face]').tap();
    assert.deepEqual(await options(), [...names, 'Olof']);
    await checkPreview(8);
    await page.screenshot({ path: out + '/saved-phone.png' });
    await choice(9).tap();
    await checkPreview(9);
    assert(!(await tabs()).includes('Hår'));
    assert.equal((await look()).neck, 6);
    await page.screenshot({ path: out + '/portrait-phone.png' });
    const fit = await page.locator('.customizer-footer button, #avatar-face-random, #avatar-faces label').evaluateAll(items =>
      items.every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.height >= 44 && e.scrollWidth <= e.clientWidth; }));
    assert(fit, 'the footer and face controls fit a phone');
    await page.locator('#avatar-save-btn').tap();
    assert.equal((await look()).olofPortrait, true);
    assert.doesNotMatch(await page.evaluate(() => localStorage.getItem('lunden.avatar')), /s9/);
    assert.deepEqual(errors, []);
    console.log('PASS #3401 #3421');
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
