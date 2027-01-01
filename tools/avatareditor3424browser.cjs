// #3424: the full-screen avatar editor with the page's own HTML and preview: framing, following views, drag, undo and the three screen shapes.
// tools/browsertest.sh node tools/avatareditor3424browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import * as C from '/src/config.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3424'), style: 1, hairLength: 4, height: 175 }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => innerWidth + innerHeight < 900 ? 'Olof' : 'Liv' /* the longest reset text on the smallest screens */, getLook: () => look, setLook: (l) => { look = { ...l }; }, getDefaultLook: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { look: () => look, U: { ...U, isChild: C.isChildLook }, ready: true });`;

(async () => {
  if (out) fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), errors = [];
  const open = async (name, options) => {
    const ctx = await browser.newContext({ reducedMotion: 'reduce', ...options }), page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: app }));
    await page.route('**/src/avatarpreview.js*', async (r) => { const response = await r.fetch(); await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; window.__preview = this;') }); });
    await page.goto(origin + '/'); await page.waitForFunction(() => window.ready);
    await page.evaluate(() => U.openAvatarCustomizer());
    await page.waitForFunction(() => window.__preview?.avatar?.human?.person, null, { timeout: 60000 });
    const settle = () => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    return { page, settle, tab: async (t) => { await page.getByRole('tab', { name: t, exact: true }).click(); await settle(); }, view: () => page.evaluate(() => __preview.view),
      shot: (n) => out && page.screenshot({ type: 'jpeg', quality: 88, path: path.join(out, `${name}-${n}.jpg`) }), close: () => ctx.close() };
  };
  try {
    { // desktop
      const { page, settle, tab, view, shot, close } = await open('desktop', { viewport: { width: 1280, height: 800 } });
      const look = () => page.evaluate(() => ({ ...look() })), undo = page.getByRole('button', { name: 'Ångra', exact: true });
      const yaw = () => page.locator('#avatar-turn').evaluate((e) => Number(e.value));
      assert.equal(await view(), 'body'); assert(await undo.isDisabled()); await shot('body');
      await tab('Ansikte'); assert.equal(await view(), 'face');
      const head = await page.evaluate(() => { // the bare head's share of the picture: chin … crown about 0.24 m above the head bone
        const c = __preview.camera; return 0.24 * __preview.avatar.bones.head.matrixWorld.elements[5] / (c.top - c.bottom); });
      assert(head > 0.6 && head < 0.8, `the head fills ${Math.round(head * 100)} % of the close-up`); await shot('face');
      // one undo step per change, one per slider pull; Slumpa and Återställ too
      const start = await look(), slider = page.locator('[data-shape=noseSize]');
      await slider.evaluate((e) => { for (const v of [5, 6, 7]) { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); } e.dispatchEvent(new Event('change', { bubbles: true })); });
      assert.equal((await look()).noseSize, 7);
      await page.locator('#avatar-random-btn').click(); await page.locator('#avatar-reset-btn').click();
      await undo.click(); await undo.click(); assert.equal((await look()).noseSize, 7, 'back before Slumpa');
      await page.keyboard.press('Control+z'); assert.deepEqual(await look(), start); assert(await undo.isDisabled());
      await settle(); // Let Undo rebuild the figure before capturing its identity for the drag.
      // drag turns the figure without a new one being built
      const box = await page.locator('#avatar-preview-canvas').boundingBox(), x = box.x + box.width / 2, y = box.y + box.height / 2;
      const same = await page.evaluateHandle(() => __preview.avatar);
      await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + box.width * 0.2, y, { steps: 4 }); await page.mouse.up(); await settle();
      assert(Math.abs(await yaw() - 79) <= 2, 'a drag over a fifth of the picture turns 79°'); assert(await page.evaluate((a) => a === __preview.avatar, same));
      await tab('Hår'); await shot('hair-side');
      { // #3489: Barn or Vuxen: the heights, what a child is not offered, and the grown-up back again
        await undo.isDisabled() || assert.fail('undo'); const grown = await look(), kind = (n) => page.getByRole('button', { name: n, exact: true });
        const offered = async () => { await tab('Hår'); const seen = [await page.locator('[data-group=facial]').isVisible(), await page.locator('#avatar-grey').isVisible()]; await tab('Kropp'); return seen; };
        const range = () => page.locator('#avatar-height').evaluate((e) => [e.min, e.max, e.value].map(Number));
        await tab('Kropp'); assert.deepEqual(await range(), [145, 200, 175]); assert.equal(await kind('Vuxen').getAttribute('aria-pressed'), 'true'); assert.deepEqual(await offered(), [true, true]);
        await kind('Barn').click(); await settle(); assert.deepEqual(await range(), [100, 159, 130]); assert.equal(await kind('Barn').getAttribute('aria-pressed'), 'true');
        assert.deepEqual(await offered(), [false, false]); assert.equal(await page.evaluate(() => U.isChild(look())), true); await shot('barn');
        await kind('Vuxen').click(); await settle(); assert.deepEqual(await range(), [145, 200, 175]);
        await page.locator('#avatar-height').evaluate((e) => { e.value = 150; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); });
        assert.equal((await look()).height, 150); assert.equal(await kind('Vuxen').getAttribute('aria-pressed'), 'true'); await settle(); await shot('vuxen-150');
        await undo.click(); await undo.click(); await undo.click(); assert.deepEqual(JSON.parse(JSON.stringify(await look())), JSON.parse(JSON.stringify(grown))); await tab('Hår');
      }
      // the view follows the change; a hand turns towards the viewer and back
      await tab('Tillbehör'); const pick = async (type, v) => { await page.locator(`select[data-type=${type}]`).first().selectOption(v); await settle(); };
      await pick('watch', '2'); assert.deepEqual([await view(), await yaw()], ['handL', -65]);
      await pick('ring', '8'); assert.deepEqual([await view(), await yaw()], ['handR', 65]);
      await pick('necklace', '3'); assert.equal(await view(), 'bust'); assert(Math.abs(await yaw() - 79) <= 2, 'turned back');
      await pick('glasses', '2'); assert.equal(await view(), 'face'); await shot('accessories');
      await tab('Kläder'); await page.locator('button[data-type=shoeModel][data-index="1"]').click(); await settle(); assert.equal(await view(), 'feet');
      const seen = (g) => page.locator(`[data-group=${g}]`).isVisible(); // choices without a meaning right now are not offered
      assert.deepEqual([await seen('sleeves'), await seen('outerMode')], [true, false]);
      await page.locator('button[data-type=cut][data-index="1"]').click(); await page.locator('button[data-type=outer][data-index="1"]').click();
      assert.deepEqual([await seen('sleeves'), await seen('outerMode')], [false, true]);
      await page.keyboard.press('Control+z'); await page.keyboard.press('Control+z');
      await page.locator('button[data-type=top][data-index="2"]').click(); await settle(); assert.equal(await view(), 'body'); await shot('clothes');
      await page.locator('[data-preview-view=face]').click(); await page.locator('button[data-type=shoeModel][data-index="2"]').click(); await settle();
      assert.equal(await view(), 'face', 'a view the player chose stays');
      const kept = await look(); await page.getByRole('button', { name: 'Klar', exact: true }).click();
      assert(await page.locator('#avatar-customizer').isHidden()); assert.deepEqual(await look(), kept);
      await page.evaluate(() => U.openAvatarCustomizer()); assert(await undo.isDisabled(), 'a new visit starts a new history');
      await close();
    }
    for (const [name, viewport] of [['portrait', { width: 390, height: 844 }], ['landscape', { width: 852, height: 393 }], ['small-portrait', { width: 320, height: 568 }], ['small-landscape', { width: 568, height: 320 }]]) {
      const { page, tab, shot, settle, close } = await open(name, { viewport, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
      for (const t of ['Kropp', 'Ansikte']) { await tab(t); if (!name.startsWith('small')) await shot(t === 'Kropp' ? 'body' : 'face'); }
      const layout = () => page.evaluate(() => {
        const W = innerWidth, H = innerHeight, r = (s) => document.querySelector(s).getBoundingClientRect(), stage = r('.customizer-stage'), c = document.querySelector('#avatar-preview-canvas');
        const cut = [...document.querySelectorAll('.customizer-footer button, .customizer-tabs button, [data-preview-view], #avatar-turn, #avatar-close-btn')].filter((e) => { const b = e.getBoundingClientRect(); return b.left < 0 || b.top < 0 || b.right > W + 0.5 || b.bottom > H + 0.5; }).map((e) => e.id || e.textContent);
        const box = document.querySelector('.customizer-controls'), tab5 = document.querySelector('.customizer-tabs').lastElementChild.getBoundingClientRect(), x = r('#avatar-close-btn');
        return { full: r('.customizer-card').width === W && r('.customizer-card').height === H, cut, aspect: c.width / c.height - stage.width / stage.height, stage: Math.round(stage.width * stage.height / (W * H) * 100), controls: Math.round(box.clientHeight), wide: box.scrollWidth - box.clientWidth,
          overlap: tab5.right > x.left && tab5.bottom > x.top && tab5.top < x.bottom };
      });
      const check = (l) => { assert(l.full && !l.cut.length && !l.overlap && l.wide <= 0 && Math.abs(l.aspect) < 0.03 && l.controls > 100, JSON.stringify(l)); console.log(name, JSON.stringify(l)); };
      check(await layout());
      await page.setViewportSize({ width: viewport.height, height: viewport.width }); await settle(); await page.waitForTimeout(200); check(await layout()); // turned while open
      await close();
    }
    assert.deepEqual(errors, []); console.log('avatareditor3424: OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
