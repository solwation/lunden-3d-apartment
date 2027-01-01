// #3470: the editor's further choices with the page's own HTML and preview, on a computer and a 360 px wide phone: what shows when, what is saved,
// that the figure wears it, undo, and that nothing sticks out sideways.
//   tools/browsertest.sh node tools/avatarextras3470browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import * as C from '/src/config.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3470'), ...C.defaultFaceLook(), style: 0, haircut: 0, height: 180, gender: 0, facial: 3, legs: 0, cut: 0, hat: 0, glasses: 0, outer: 0, shoeModel: 0, adult: true }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => 'Liv', getLook: () => look, setLook: (l) => { look = { ...l }; }, getDefaultLook: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { look: () => look, code: () => C.encodeAvatarLook(look), U, ready: true });`;
(async () => {
  if (out) fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), errors = [];
  try {
    for (const [name, options] of [['dator', { viewport: { width: 1280, height: 800 } }], ['telefon', { viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true }]]) {
      const ctx = await browser.newContext({ reducedMotion: 'reduce', ...options }), page = await ctx.newPage();
      page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`)); page.on('console', (m) => /kunde inte/i.test(m.text()) && errors.push(m.text()));
      await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
      await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: app }));
      await page.route('**/src/avatarpreview.js*', async (r) => { const response = await r.fetch(); await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; window.__preview = this;') }); });
      await page.goto(origin + '/'); await page.waitForFunction(() => window.ready); await page.evaluate(() => U.openAvatarCustomizer());
      const tab = (t) => page.getByRole('tab', { name: t, exact: true }).click(), field = (key) => page.locator(`#avatar-extra-${key}`), seen = (key) => field(key).isVisible();
      const extras = () => page.evaluate(() => look().extras ?? {}), choose = async (key, label) => { // a list, or (#3574) a field with swatches or pictures
        if (await field(key).evaluate((e) => e.tagName) === 'SELECT') return field(key).selectOption({ label });
        if (await field(key).getAttribute('aria-expanded') !== 'true') await field(key).click();
        await page.locator(`#avatar-extra-${key}-list`).getByRole('button', { name: label, exact: true }).click();
      };
      const slide = (key, v) => field(key).evaluate((e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }, String(v));
      const worn = async () => { await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))); await page.waitForFunction(() => window.__preview?.avatar && !__preview.avatar.headPending && __preview.avatar.human?.person, null, { timeout: 90000 }); await page.waitForTimeout(150); };
      const shot = async (n) => { if (!out) return; await worn(); await page.screenshot({ type: 'jpeg', quality: 88, path: path.join(out, `${name}-${n}.jpg`) }); };
      const fits = () => page.evaluate(() => { const c = document.querySelector('.customizer-controls'); return c.scrollWidth <= c.clientWidth + 1; });
      await worn();
      await tab('Kropp'); assert.equal(await field('figure').inputValue(), '8'); await slide('muscle', 8); await slide('figure', 6);
      assert.deepEqual(await extras(), { muscle: 8, figure: 6 }); assert(await fits());
      await page.getByRole('button', { name: 'Kvinna', exact: true }).click().catch(() => page.locator('button[data-type=gender][data-index="1"]').click());
      assert.deepEqual([await extras(), await field('figure').inputValue()], [{ muscle: 8 }, '0']); await page.locator('button[data-type=gender][data-index="0"]').click();
      await tab('Kläder'); assert.deepEqual(await Promise.all(['tie', 'sleeves', 'waistcoat', 'tights', 'heelRise'].map(seen)), [false, false, false, false, false]);
      await choose('top', 'Skjorta'); await choose('tie', 'Slips'); await choose('tieColour', 'Vinröd'); await choose('jacket', 'Ja'); await choose('waistcoat', 'Grå'); await choose('lapelFlower', 'Vit');
      assert(await seen('sleeves') && await seen('pocketSquare') && !await seen('pocketSquareColour')); assert(await fits()); assert.equal(await page.locator('button[data-type=cut][aria-pressed=true]').count(), 0); await field('top').scrollIntoViewIfNeeded(); await shot('kavaj');
      const code = await page.evaluate(() => code()); assert(code.endsWith('_B8J1O0PdU0XhYx'.slice(0, 11)) || code.includes('_B8J1O0PdU0'), code);
      await page.getByRole('button', { name: 'Ångra', exact: true }).click(); assert.equal((await extras()).lapelFlower, undefined);
      await page.locator('button[data-type=cut][data-index="0"]').click(); assert.equal((await extras()).top, undefined); assert.equal(await seen('tie'), false); // the older field takes over
      await tab('Tillbehör'); await choose('hat', 'Partyhatt'); await choose('partyPattern', 'Stjärnor'); await choose('hatColour', 'Lila'); assert(await fits()); await field('hat').scrollIntoViewIfNeeded(); await shot('partyhatt');
      await page.locator('select[data-type=hat]').selectOption('1'); assert.equal((await extras()).hat, undefined);
      await tab('Ansikte'); await choose('complexion', 'Fräknig'); await slide('noseTip', 8); await field('moles').scrollIntoViewIfNeeded(); await shot('ansikte'); assert(await fits());
      // #3574: colours as swatches, patterns as pictures of the cloth, and the nearest of the look's own beneath
      await tab('Kläder'); const seenNow = (key) => page.locator(`.swatches button[data-extra=${key}]:visible`).count();
      assert(await seenNow('shirt') > 14 && await seenNow('bottomColour') > 18 && await seenNow('shoes') > 20);
      await page.getByRole('button', { name: 'Lavendel (tröjans färg)' }).click(); assert.equal(await page.locator('button[data-type=top][aria-pressed=true]').count(), 0);
      assert.equal(await seen('shirtAccent'), false); await choose('pattern', 'Blommor'); assert(await seen('shirtAccent'));
      await page.waitForFunction(() => [...document.querySelectorAll('#avatar-extra-pattern-list button')].filter((b) => /url|gradient/.test(b.style.background)).length === 15);
      await page.locator('[data-group=top]').scrollIntoViewIfNeeded(); await shot('monster'); assert(await fits());
      await choose('shirtAccent', 'Gul'); assert.equal(await page.locator('#avatar-extra-pattern-list').isHidden(), true); // one open at a time
      await page.getByRole('button', { name: 'Gräddvit (byxornas eller kjolens färg)' }).click(); await choose('trouserPattern', 'Skotskrutor'); await choose('trouserAccent', 'Röd');
      await page.getByRole('button', { name: 'Mintgrön (skornas färg)' }).click(); await choose('shoePattern', 'Prickar'); await field('shoePattern').scrollIntoViewIfNeeded(); await shot('farger'); assert(await fits());
      const worn2 = await page.evaluate(() => { const l = look(); return [l.extras, l.pattern]; }); assert.equal(worn2[1], 0); assert.deepEqual(['shirt', 'pattern', 'shirtAccent', 'trouserPattern', 'shoePattern'].filter((k) => worn2[0][k] === undefined), []);
      await choose('pattern', 'Randig'); assert.equal((await extras()).pattern, undefined); await page.locator('button[data-type=top][data-index="1"]').click(); assert.equal((await extras()).shirt, undefined);
      // v0.29.0: make-up no longer puts the local figure back, and its fields are for grown-ups
      await tab('Tillbehör'); await page.locator('select[data-type=lipstick]').selectOption('1'); await tab('Ansikte');
      assert(await page.locator('#avatar-panel-face [data-extras] [role=status]').isHidden());
      await tab('Kläder'); assert.equal(await seen('apron'), false); await field('jacket').selectOption({ index: 0 }); assert.equal(await seen('apronLength'), false); await choose('apron', 'Grå'); await choose('apronLength', 'Kort'); assert(await fits()); await field('apron').scrollIntoViewIfNeeded(); await shot('forklade');
      await tab('Kropp'); await page.getByRole('button', { name: 'Barn', exact: true }).click(); assert.equal(await seen('muscle'), false);
      await tab('Tillbehör'); assert(await page.locator('[data-makeup-section=lipstick]').isHidden());
      await tab('Kläder'); assert.equal(await seen('tights'), false); assert.equal(await field('top').evaluate((e) => e.options[1].disabled), true); await choose('top', 'Skjorta'); await field('top').scrollIntoViewIfNeeded(); await shot('barn');
      await ctx.close(); console.log('OK', name);
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
