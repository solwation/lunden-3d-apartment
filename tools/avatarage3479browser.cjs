// #3479: the age in years in the avatar editor: typed and by the buttons, within the limits of Barn or Vuxen, one undo each, on a desktop and a narrow phone.
// tools/browsertest.sh node tools/avatarage3479browser.cjs ORIGIN [OUT] [desktop|phone]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out, only] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import * as C from '/src/config.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3424'), style: 1, hairLength: 4, height: 175 }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => innerWidth + innerHeight < 900 ? 'Olof' : 'Liv' /* the longest reset text on the smallest screens */, getLook: () => look, setLook: (l) => { look = { ...l }; }, getDefaultLook: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { look: () => look, U: { ...U, isChild: C.isChildLook, years: C.ageYears }, ready: true });`;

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
    for (const [name, options] of [['desktop', { viewport: { width: 1280, height: 800 } }], ['phone', { viewport: { width: 360, height: 740 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }]].filter(([n]) => !only || n === only)) {
      const { page, settle, tab, shot, close } = await open(name, options);
      const field = page.getByRole('spinbutton', { name: 'Ålder, år' }), older = page.getByRole('button', { name: 'Ett år äldre' }), younger = page.getByRole('button', { name: 'Ett år yngre' });
      const years = () => page.evaluate(() => U.years(look())), undo = page.getByRole('button', { name: 'Ångra', exact: true });
      assert.equal(await field.inputValue(), String(await years()));
      assert.equal(await field.getAttribute('inputmode'), 'numeric');
      const from = await years(); await older.click(); assert.equal(await years(), from + 1); await undo.click(); assert.equal(await years(), from); assert.equal(await field.inputValue(), String(from));
      await field.fill('45'); await field.press('Enter'); assert.equal(await years(), 45); await undo.click(); assert.equal(await years(), from, 'one undo step for a typed age');
      await field.fill('200'); await field.press('Enter'); assert.equal(await field.inputValue(), '90'); assert(await older.isDisabled());
      await field.fill(''); await field.press('Tab'); assert.equal(await field.inputValue(), '90', 'an empty field keeps the age');
      const row = await page.locator('.customizer-age').evaluate((e) => { const r = e.getBoundingClientRect(); return r.right <= innerWidth && e.scrollWidth <= e.clientWidth; }); assert(row, 'it fits');
      await shot('kropp-90');
      await page.getByRole('button', { name: 'Barn', exact: true }).click(); assert(await years() < 18); assert.equal(await page.evaluate(() => U.isChild(look())), true);
      await field.fill('45'); await field.press('Enter'); assert.equal(await years(), 17); assert.equal(await page.evaluate(() => U.isChild(look())), true);
      await field.fill('7'); await field.press('Enter'); await settle(); await shot('barn-7');
      await page.getByRole('button', { name: 'Vuxen', exact: true }).click(); assert.equal(await years(), 90, 'the grown-up is back');
      if (name === 'desktop') for (const y of [25, 45, 65, 90]) { await tab('Kropp'); await field.fill(String(y)); await field.press('Enter'); await tab('Ansikte'); await settle(); await page.locator('#avatar-preview-canvas').screenshot({ path: path.join(out || require('node:os').tmpdir(), `ansikte-${y}.png`) }); }
      await close(); console.log('PASS', name);
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
