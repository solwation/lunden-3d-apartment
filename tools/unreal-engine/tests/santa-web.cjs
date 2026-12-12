// #2710: the web side of the Christmas Eve comparison: the real game page in the L1007 living room at the times
// test_santa.py visits (the page's own DayCycle set to the civil date and hour), Santa on the sofa, the greeting and the gift
// (main.js use → santa.greet, christmasGifts.give, the gift's use), asleep, and after the visit; and the living-room TV.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/santa-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-*.png and OUT_DIR/web-santa.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

// test_santa.py SOFA: Unreal eye (377, 905, 150), yaw 90, pitch -12; TV: (400, 1100, 150), yaw -90
const SOFA = {x: 3.77, z: 9.05, yaw: 180, pitch: -12}, TV = {x: 4.0, z: 11.0, yaw: 0, pitch: -6};
const SHOTS = [
  ['web-before', [14, 59, 50], SOFA], ['web-sitting', [15, 30, 0], SOFA], ['web-programme', [15, 30, 0], TV],
  ['web-greeting', [15, 30, 0], SOFA, 'greet'], ['web-gift', [15, 30, 0], SOFA, 'gift'], ['web-opened', [15, 30, 0], SOFA, 'open'],
  ['web-sleeping', [18, 0, 0], SOFA], ['web-after', [21, 0, 5], SOFA],
];

async function main() {
  const [base = 'http://localhost:8846', out = '.'] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {};
  try {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) {
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    const page = await ctx.newPage();
    page.on('pageerror', (err) => console.error(err.message));
    const u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: `${SOFA.x},${SOFA.z},${SOFA.yaw},${SOFA.pitch}`, quality: '4', res: 'full', cloud: '',
      time: String(14 + 59 / 60 + 50 / 3600), year: '2026', month: '12', day: '24', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.santa, null, {polling: 500, timeout: 600000});
    await page.waitForTimeout(3000);
    await page.evaluate(() => document.getElementById('player-skip')?.click());
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    for (const [name, [h, mi, s], view, act] of SHOTS) {
      const r = await page.evaluate(async ({h, mi, s, view, act}) => {
        const {day, santa, step, frame, camera, player, use, christmasGifts} = window.__app;
        window.__app.touch.enabled = true;
        const set = () => { day.year = 2026; day.month = 12; day.date = 24; day.hour = h + mi / 60 + s / 3600; };
        const place = () => { player.spawn(view.x, view.z, view.yaw * Math.PI / 180); camera.position.y = player.eyeY - 0.12;
          camera.rotation.order = 'YXZ'; camera.rotation.x = view.pitch * Math.PI / 180; };
        set(); place();
        for (let i = 0; i < 6; i++) { set(); step(1 / 60); }
        if (act === 'greet') { use(santa.interact); for (let i = 0; i < 20; i++) { set(); step(1 / 60); } }
        if (act === 'gift') for (let i = 0; i < 160; i++) { set(); step(1 / 60); }
        if (act === 'open') { christmasGifts.items.at(-1)?.use?.(); for (let i = 0; i < 6; i++) { set(); step(1 / 60); } }
        place(); set(); frame(1 / 60);
        const gift = christmasGifts?.items?.at(-1);
        return { civil: [2026, 12, 24, h, mi, s], state: santa.state, visible: santa.visible, gifts: christmasGifts?.items?.length ?? 0,
          gift: gift ? { kind: gift.giftKind, opened: gift.opened, held: gift.held, name: gift.name } : null,
          prompt: document.getElementById('prompt')?.textContent ?? null };
      }, {h, mi, s, view, act});
      result[name] = r;
      await page.waitForTimeout(300);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(r));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-santa.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
