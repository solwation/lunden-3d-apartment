// #3470, #3478: the new hairstyles in the real editor, and no old face between two figures.
// tools/browsertest.sh node tools/haircut3470browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import * as C from '/src/config.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3470'), style: 0, height: 175 }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => 'Liv', getLook: () => look, setLook: (l) => { look = l; }, getDefault: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { look: () => look, code: () => C.encodeAvatarLook(look), U, ready: true });`;
(async () => {
  if (out) fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), errors = [];
  const run = async (name, options) => {
    const ctx = await browser.newContext({ reducedMotion: 'reduce', ...options }), page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: app }));
    // Every picture that reaches the canvas is noted with whether the figure's head was on.
    await page.route('**/src/avatarpreview.js*', async (r) => { const response = await r.fetch(); await r.fulfill({ response, body: (await response.text())
      .replace('this.canvas = canvas;', 'this.canvas = canvas; window.__preview = this; window.__painted = [];').replace('this.renderer.render(', '__painted.push(!!this.avatar.portrait); this.renderer.render(') }); });
    await page.goto(origin + '/'); await page.waitForFunction(() => window.ready);
    await page.evaluate(() => U.openAvatarCustomizer());
    await page.waitForFunction(() => window.__preview?.avatar?.portrait, null, { timeout: 60000 });
    await page.getByRole('tab', { name: 'Hår', exact: true }).click();
    const shown = async () => { await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))); await page.waitForFunction(() => __preview.avatar.portrait); };
    const pick = async (label) => { await page.getByRole('button', { name: label, exact: true }).click(); await shown(); };
    assert.equal(await page.locator('[data-type=haircut]').count(), 22);
    await pick('Page'); assert.deepEqual(await page.evaluate(() => [look().style, look().haircut, !!__preview.avatar.portrait.hair]), [1, 2, true]);
    assert.equal(await page.locator('[data-type=haircut].sel').count(), 1); assert.equal(await page.locator('[data-type=style]').count(), 1);
    if (out) await page.screenshot({ type: 'jpeg', quality: 88, path: path.join(out, `editor-${name}.jpg`) });
    if (name === 'desktop') {
      const length = page.locator('[data-shape=hairLength]'), drop = () => page.evaluate(() => { const p = __preview.avatar.portrait.hair.geometry; p.computeBoundingBox(); return p.boundingBox.min.y; });
      const long = await drop(); await length.evaluate((e) => { e.value = 1; for (const t of ['input', 'change']) e.dispatchEvent(new Event(t, { bubbles: true })); }); await shown();
      assert(await drop() > long + .02, 'the length slider cuts the new styles');
      await pick('Rakat'); assert.equal(await page.evaluate(() => !!__preview.avatar.portrait.hair), false);
      await pick('Långt'); assert.deepEqual(await page.evaluate(() => [look().style, look().haircut, !!__preview.avatar.portrait.hair]), [1, undefined, true]);
      await pick('Mössa'); assert.deepEqual(await page.evaluate(() => [look().style, !!__preview.avatar.portrait.hair]), [3, false]); await page.getByRole('button', { name: 'Ångra', exact: true }).click();
      await page.getByRole('button', { name: 'Ångra', exact: true }).click(); await shown(); assert.equal(await page.evaluate(() => look().haircut), 8);
    }
    const painted = await page.evaluate(() => __painted); assert(painted.length >= 2 && painted.every(Boolean), `${painted.filter((v) => !v).length} of ${painted.length} pictures without the head`);
    await ctx.close();
  };
  try {
    await Promise.all([run('desktop', { viewport: { width: 1280, height: 800 } }), run('mobil', { viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 })]);
    assert.deepEqual(errors, []); console.log('OK haircut3470browser');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
