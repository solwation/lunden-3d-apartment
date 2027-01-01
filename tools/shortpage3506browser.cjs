// #3506: the iPhone home-screen app laid out one status bar short (a made-up iPhone: its screen size, navigator.standalone and a shorter page).
// The start page, the loading view, the menu, the game surface and the lower buttons reach the screen's bottom edge, upright, turned and back.
//   tools/browsertest.sh node tools/shortpage3506browser.cjs ORIGIN
const assert = require('node:assert/strict'), kit = require('./testkit.cjs'), origin = process.argv[2];
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.0 Mobile/15E148 Safari/604.1';
(async () => {
  const browser = await kit.launch(), errors = [];
  const open = async (app, userAgent, viewport) => {
    const ctx = await browser.newContext({ viewport, userAgent, screen: { width: 393, height: 852 }, isMobile: true, hasTouch: true, deviceScaleFactor: 1 }), page = await ctx.newPage();
    page.on('pageerror', e => errors.push(e.message));
    await ctx.addInitScript(app => { Object.defineProperty(navigator, 'standalone', { value: app }); for (const [k, v] of [['width', 393], ['height', 852]]) Object.defineProperty(screen, k, { get: () => v }); }, app);
    await page.route('**/src/bootstrap.js*', r => r.fulfill({ contentType: 'text/javascript', body: '' })); // the page itself, not the game
    await page.goto(origin + '/?splash');
    await page.evaluate(() => { if (!document.getElementById('game-canvas')) { const c = document.createElement('canvas'); c.id = 'game-canvas'; document.body.prepend(c); } });
    return page;
  };
  const look = (page) => page.evaluate(() => {
    const box = (el, show) => { const was = [el.hidden, el.className]; if (show) { el.hidden = false; el.classList.add('welcome'); } const r = el.getBoundingClientRect(); [el.hidden, el.className] = was; return [r.top, r.bottom].map(Math.round); };
    const $ = id => document.getElementById(id), splash = document.documentElement.classList.contains('splash');
    const button = document.createElement('div'); button.style.cssText = 'position:fixed;right:0;bottom:0;width:9px;height:9px'; document.body.append(button);
    const made = { gap: window.__lundenPageGap ?? null, splash: splash && box($('splash')), canvas: box($('game-canvas')), button: box(button)[1] };
    document.documentElement.classList.remove('splash'); Object.assign(made, { loading: box($('loading'), true), menu: box($('overlay'), true) }); if (splash) document.documentElement.classList.add('splash');
    button.remove(); return { ...made, scrolled: scrollY };
  });
  const filled = (h, gap) => ({ gap, splash: [0, h], canvas: [0, h], button: h, loading: [0, h], menu: [0, h], scrolled: 0 });
  try {
    const page = await open(true, UA, { width: 393, height: 793 });
    assert.deepEqual(await look(page), filled(852, 59));
    const log = await page.evaluate(async () => { // the crash log: no false fault, and one line that tells it happened
      const { crashlog: c } = await import('/src/crashlog.js'), sent = []; c.report = (...a) => sent.push(a); const fault = c.layoutFault(c.layoutMeasure(false, true));
      c.shortPageCheck(); c.shortPageCheck(); return { fault, sent: sent.map(([typ, kind, d]) => [typ, kind, d.msg, d.layout.short]) };
    });
    assert.equal(log.fault, ''); assert.equal(log.sent.length, 1); assert.deepEqual(log.sent[0].slice(0, 2), ['layout', 'short-page']); assert.match(log.sent[0][2], /^page 393x793 of 393x852, lvh \d+, canvas 393x852, scroll 852$/);
    const turn = async (width, height) => { await page.setViewportSize({ width, height }); await page.waitForTimeout(200); return look(page); };
    assert.deepEqual(await turn(852, 334), filled(393, 59));
    assert.deepEqual(await turn(852, 393), filled(393, 0), 'iOS has it right again');
    assert.deepEqual(await turn(393, 852), filled(852, 0));
    assert.deepEqual(await turn(393, 430), filled(430, 0), 'far too short is something else (a keyboard)');
    for (const [name, app, ua] of [['Safari', false, UA], ['Android', true, UA.replace(/iPhone/g, 'Android')]]) assert.deepEqual(await look(await open(app, ua, { width: 393, height: 793 })), filled(793, null), name);
    assert.deepEqual(errors, []); console.log('PASS short page');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
