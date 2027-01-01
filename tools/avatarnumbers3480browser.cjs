// #3480: a number field beside every slider in the avatar editor: it follows the slider, a typed value is one undo step, and it fits 360 px.
// tools/browsertest.sh node tools/avatarnumbers3480browser.cjs ORIGIN [OUT] [desktop|phone]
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
      const { page, settle, tab, shot, close } = await open(name, options), undo = page.getByRole('button', { name: 'Ångra', exact: true });
      const bare = await page.evaluate(() => [...document.querySelectorAll('.customizer-controls input[type=range]')].filter((s) => !document.getElementById(`${s.id}-number`)).map((s) => s.id));
      assert.deepEqual(bare, [], 'every slider has a number');
      const edit = async (label, key, typed, want, shown) => {
        const field = page.getByRole('spinbutton', { name: label, exact: true }), before = await page.evaluate((k) => look()[k], key), old = await field.inputValue();
        assert.equal(await field.getAttribute('inputmode'), 'numeric');
        await field.fill(typed); await field.press('Enter'); await settle();
        assert.equal(await page.evaluate((k) => look()[k], key), want, `${label} ${typed}`); assert.equal(await field.inputValue(), shown, `${label} ${typed} shows`);
        await undo.click(); assert.equal(await page.evaluate((k) => look()[k], key), before, `${label}: one undo step`); assert.equal(await field.inputValue(), old);
      };
      const fits = async () => assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll('.customizer-controls .number-field')].filter((e) => e.offsetParent).filter((e) => {
        const r = e.getBoundingClientRect(), s = e.parentElement.querySelector('input[type=range]')?.getBoundingClientRect(); return r.right > innerWidth || (s && (s.width < 90 || s.right > r.left || r.height < 44)); }).map((e) => e.textContent)), [], 'the fields fit');
      await edit('Längd, centimeter', 'height', '163', 163, '163'); await edit('Längd, centimeter', 'height', '300', 200, '200');
      await edit('Kroppsbyggnad, från 0 till 100', 'bodyBuild', '100', 8, '100'); await fits(); await settle(); await shot('kropp');
      await tab('Hår'); await edit('Hårlängd, från 0 till 100', 'hairLength', '90', 7, '88'); await edit('Grått hår, från 0 till 100', 'grey', '50', 5, '50'); await fits(); await settle(); await shot('har');
      await tab('Ansikte'); await edit('Ögonstorlek, från 0 till 100', 'eyeSize', '0', 0, '0'); await edit('Huvudets längd, från 0 till 100', 'headLength', '-5', 0, '0'); await fits(); await settle(); await shot('ansikte');
      const slider = page.getByRole('slider', { name: 'Ögonstorlek', exact: true }); await slider.fill('6');
      assert.equal(await page.getByRole('spinbutton', { name: 'Ögonstorlek, från 0 till 100' }).inputValue(), '75', 'the field follows the slider');
      await tab('Kropp'); await page.getByRole('button', { name: 'Barn', exact: true }).click(); await edit('Längd, centimeter', 'height', '190', 159, '159');
      await close(); console.log('PASS', name);
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
