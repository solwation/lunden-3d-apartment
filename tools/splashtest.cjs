// #2802: the splash before the web game. Checks, on the real index.html with ?splash (a plain visit shows it too; any
// other URL parameter goes straight to loading): nothing of the game (main.js, config.js) is fetched before
// "Spela online". Only Windows offers a download (#3420), matching the stable setup in README and Settings.
// The graphics choice is saved in src/quality.js's keys and preselected on the next
// visit; another URL parameter goes straight to loading. Optional OUTDIR gets screenshots. Usage:
//   tools/browsertest.sh node tools/splashtest.cjs [http://localhost:8137 | http://lunden.test (served from disk)] [OUTDIR]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const base = process.argv[2] || 'http://lunden.test', out = process.argv[3];
// Without a server URL the repository is served from disk through Playwright routing (http://lunden.test).
const ROOT = path.join(__dirname, '..'), TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.webp': 'image/webp', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
async function serve(context) {
  if (!base.startsWith('http://lunden.test')) return;
  await context.route('http://lunden.test/**', r => {
    const file = path.join(ROOT, decodeURIComponent(new URL(r.request().url()).pathname).replace(/\/$/, '/index.html'));
    if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return r.fulfill({ status: 404, body: '' });
    r.fulfill({ status: 200, contentType: TYPES[path.extname(file)] || 'application/octet-stream', body: fs.readFileSync(file) });
  });
}
const UA = {
  windows: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36',
  linux: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36',
  mac: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15',
};
(async () => {
  if (out) fs.mkdirSync(out, { recursive: true });
  const readme = fs.readFileSync(path.join(__dirname, '..', 'README.md'), 'utf8');
  const setup = readme.match(/\]\((https:\/\/github\.com\/solwation\/lunden-3d-apartment\/releases\/download\/[^)]+-win-x64\.exe)\)/)?.[1];
  assert.ok(setup, 'README links to the stable Windows setup');
  assert.doesNotMatch(readme, /Lunden-linux-x64|#linuxversionen-av-lunden/i);
  const browser = await kit.launch();
  try {
    for (const os of ['windows', 'linux', 'mac']) {
      const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, userAgent: UA[os] });
      await serve(context);
      const page = await context.newPage(), errors = [], game = [];
      page.on('pageerror', e => errors.push(e.message));
      page.on('request', r => { if (/src\/(main|config)\.js/.test(r.url())) game.push(r.url()); });
      await page.goto(`${base}/?splash`);
      await page.waitForTimeout(600);
      assert.ok(await page.isVisible('#splash'), `${os}: splash visible`);
      assert.deepEqual(game, [], `${os}: no game module before Spela online`);
      assert.ok(await page.isVisible('[data-splash-play]'), os + ': Spela online');
      assert.equal(await page.getAttribute('[data-q="auto"]', 'aria-checked'), 'true', 'Auto by default');
      assert.equal(await page.isVisible('.splash-dl'), os === 'windows', os + ': Windows-only download');
      assert.equal(await page.locator('a[href*="linux" i]').count(), 0, 'no Linux download or help link');
      assert.doesNotMatch(await page.innerText('#splash'), /Linux/i);
      if (out) await page.screenshot({ path: `${out}/splash-${os}.png` });
      if (os === 'windows') {
        const get = page.locator('[data-splash-get]');
        assert.equal(await get.getAttribute('href'), setup);
        assert.equal(await page.getAttribute('a.menu-btn.windows-only', 'href'), setup);
        assert.match(await get.innerText(), /Windows/);
        const help = page.locator('[data-splash-help]');
        assert.equal(await help.getAttribute('href'), 'https://github.com/solwation/lunden-3d-apartment#windowsversionen-av-lunden');
        assert.equal(await help.getAttribute('target'), '_blank');
        assert.match(await help.getAttribute('rel'), /\bnoopener\b/);
        await page.click('[data-q="1"]');
        await page.click('[data-splash-play]');
        await page.waitForFunction(() => !document.documentElement.classList.contains('splash'));
        await page.waitForTimeout(1500);
        assert.ok(game.some(u => /config\.js/.test(u)), 'loading starts after Spela online');
        if (out) await page.screenshot({ path: `${out}/after-play.png` });
        assert.deepEqual(await page.evaluate(() => [localStorage.getItem('lunden.quality.mode'), localStorage.getItem('lunden.quality.manual')]), ['manual', '1']);
        await page.goto(`${base}/?splash`);
        assert.equal(await page.getAttribute('[data-q="1"]', 'aria-checked'), 'true', 'Låg preselected next time');
        game.length = 0;
        await page.goto(`${base}/?test`);
        assert.equal(await page.evaluate(() => document.documentElement.classList.contains('splash')), false, 'a URL parameter goes straight to loading');
        await page.waitForFunction(() => window.__lundenLoading?.steps.some(s => s.name !== 'Startar'), null, { timeout: 15000 });
        assert.ok(game.some(u => /config\.js/.test(u)), 'a URL parameter loads the game without a click');
        await page.goto(base);
        assert.equal(await page.evaluate(() => document.documentElement.classList.contains('splash')), true, 'a plain visit shows the splash');
        // iOS home-screen app: sessionStorage's running record survives a relaunch (a navigation, no reload)
        const record = () => sessionStorage.setItem('lunden.session', JSON.stringify({ mode: 'mouse', ts: Date.now(), x: 0, z: 0, feetY: 0, yaw: 0, pitch: 0 }));
        await page.evaluate(record);
        await page.goto(base);
        assert.deepEqual(await page.evaluate(() => ['splash', 'resuming'].map(c => document.documentElement.classList.contains(c))), [true, false], 'a relaunch with a kept session record shows the splash');
        await page.evaluate(record);
        await page.reload();
        assert.deepEqual(await page.evaluate(() => ['splash', 'resuming'].map(c => document.documentElement.classList.contains(c))), [false, true], 'F5 mid-visit carries on without the splash');
        // the same reload in a home-screen app (navigator.standalone) shows the splash: no F5 there
        const app = await context.newPage();
        await app.addInitScript(() => Object.defineProperty(navigator, 'standalone', { value: true }));
        await app.goto(base);
        await app.evaluate(record);
        await app.reload();
        assert.equal(await app.evaluate(() => document.documentElement.classList.contains('splash')), true, 'home-screen app: a kept session record shows the splash');
        await app.close();
        await page.evaluate(() => sessionStorage.clear());
        await page.goto(`${base}/?v=abc1234&_update=1`);
        assert.equal(await page.evaluate(() => document.documentElement.classList.contains('splash')), true, 'the update reload (?v=&_update=) still shows the splash');
      } else {
        assert.doesNotMatch(await page.innerText('#splash'), /ladda ned|Windows/i);
        assert.equal(await page.locator('#splash a[href]').count(), 0);
        const loading = page.waitForRequest(r => /src\/config\.js/.test(r.url()));
        await page.click('[data-splash-play]');
        await loading;
        assert.equal(await page.isVisible('#splash'), false, os + ': online play starts');
      }
      assert.deepEqual(errors, [], `${os}: page errors`);
      await context.close();
    }
    const phone = await browser.newContext({ viewport: { width: 412, height: 860 }, hasTouch: true, isMobile: true,
      userAgent: 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Mobile Safari/537.36' });
    await serve(phone);
    const p = await phone.newPage();
    await p.goto(`${base}/?splash&phone`);
    await p.waitForTimeout(500);
    assert.equal(await p.isVisible('.splash-dl'), false, 'phone: no download');
    assert.ok(await p.isVisible('[data-splash-play]'), 'phone: Spela online');
    if (out) await p.screenshot({ path: `${out}/splash-phone.png` });
    assert.doesNotMatch(await p.innerText('#splash'), /ladda ned|Windows|Linux/i);
    assert.equal(await p.locator('#splash a[href]').count(), 0);
    const loading = p.waitForRequest(r => /src\/config\.js/.test(r.url()));
    await p.tap('[data-splash-play]');
    await loading;
    await phone.close();
    // #2806: an iPhone gets no Hög on the splash, and a saved Hög is lowered to Medel on Spela online
    const iphone = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true,
      userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148' });
    await serve(iphone);
    await iphone.addInitScript(() => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('lunden.quality.mode', 'manual'); localStorage.setItem('lunden.quality.manual', '3'); sessionStorage.setItem('seeded', '1'); } });
    const ip = await iphone.newPage();
    await ip.goto(`${base}/?splash`);
    assert.equal(await ip.$('[data-q="3"]'), null, 'iPhone: no Hög');
    assert.equal(await ip.getAttribute('[data-q="2"]', 'aria-checked'), 'true', 'iPhone: a saved Hög shows as Medel');
    await ip.click('[data-splash-play]');
    assert.equal(await ip.evaluate(() => localStorage.getItem('lunden.quality.manual')), '2', 'iPhone: the saved Hög is lowered to Medel');
    console.log('splash ok');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
