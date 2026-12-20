// #3079: the web side of the other weapons' shared fight (as #2715's nerf-shared-web.cjs): the real game page, where the Unreal
// player arrives as the room sends an armed player (`{ t: 's', i, p, r, look, h: weapon, av }` into src/ghosts.js Ghosts.message)
// and is drawn by the web's own ghost code (ghostprops.js), while we hold the same weapon (a fight: both solid). For each weapon
// the room's copy of the shot test_weapons_shared.py sent (the launcher's rounding) goes to src/combat.js remote, so the page draws
// it as it draws any player's; then our hurt (combat.hurt). The camera stands where test_weapons_shared.py put the web player
// (nearer for the saber), looking at the Unreal one.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] node tools/unreal-engine/tests/weapons-shared-web.cjs http://localhost:PORT OUT_DIR RESULT_JSON
// RESULT_JSON: test_weapons_shared.py's result.json ("spot", "sent"). Writes OUT_DIR/web-*.png and OUT_DIR/web-weapons-shared.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177';

async function main() {
  const [base = 'http://localhost:8846', out = '.', resultPath = 'result.json'] = process.argv.slice(2);
  const pie = JSON.parse(await fs.readFile(resultPath, 'utf8'));
  await fs.mkdir(out, {recursive: true});
  const web = (v) => [v[0] / 100, v[2] / 100, v[1] / 100]; // Unreal (x, y, z) cm = the web's (x, z, y) m
  const far = web(pie.spot.webFeet), near = web(pie.spot.webNear), them = web(pie.spot.unrealFeet);
  const shotOf = (f) => ({t: 'a', i: 'unreal-1', w: f[2], o: [f[3] / 100, f[5] / 100, f[4] / 100].map((x) => Math.round(x * 100) / 100),
    d: [Number(f[6]), Number(f[8]), Number(f[7])].map((x) => Math.round(x * 1000) / 1000), ...(Number(f[9]) > 0 ? {s: Number(f[9])} : {})});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {spot: pie.spot};
  try {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) {
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Webb'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
    const page = await ctx.newPage();
    page.on('pageerror', (err) => console.error(err.message));
    const u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: `${far[0].toFixed(2)},${far[2].toFixed(2)},0,0,${far[1].toFixed(2)}`, quality: '4', res: 'full', cloud: '',
      time: '13', year: '2026', month: '12', day: '12', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts && !!window.__app?.combat, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click({timeout: 5000}).catch(() => {});
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (w, what, me, shot) => page.evaluate(async ({ w, what, LOOK, them, me, shot }) => {
      const {step, ghosts, camera, combat, player} = window.__app;
      window.__app.renderer.setAnimationLoop(window.__app.frame ?? null);
      ghosts.connect = () => {}; ghosts.on = true; ghosts.weapon = () => w; // (we hold the same weapon: a fight)
      combat.weapon = () => w;
      player.pos.set(me[0], me[1], me[2]);
      const ry = Math.atan2(-(me[0] - them[0]), -(me[2] - them[2])); // the Unreal player faces us
      const send = () => ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Unreal', av: LOOK, p: them, r: ry, look: [0, 0], h: w }));
      for (let t = 0; t < 1.6; t += 0.2) {
        send();
        for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); }
        await new Promise((r) => setTimeout(r, 200));
      }
      const g = ghosts.others.get('unreal-1');
      const e = camera.position, dx = them[0] - e.x, dz = them[2] - e.z;
      camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(them[1] + 1.1 - e.y, Math.hypot(dx, dz));
      if (what === 'shot') { combat.remote(shot, g); for (let i = 0; i < 6; i++) { step(1 / 60); combat.update?.(1 / 60); ghosts.update(1 / 60); } }
      if (what === 'hurt') combat.hurt({ t: 'hurt', by: 'unreal-1', w, l: 9, dead: false }, 'unreal-1');
      window.__app.frame(1 / 60);
      // (Windows Chrome: the screenshot waits for an idle frame; stop the loop and render this one, #3013)
      window.__app.renderer.setAnimationLoop(null); window.__app.renderer.render(window.__app.scene, camera);
      return { ghost: !!g, h: g?.h ?? null, solid: !!g?.solid, prop: !!g?.prop?.visible, seen: combat.seen ?? null, lastSeen: combat.lastSeen ?? null,
        lives: combat.lives ?? null, eye: camera.position.toArray() };
    }, { w, what, LOOK, them, me, shot });
    for (const w of ['wand', 'saber', 'bow', 'ball', 'rifle']) {
      const me = w === 'saber' ? near : far, shot = shotOf(pie.sent[w]);
      for (const what of ['armed', 'shot']) {
        result[`${w}-${what}`] = { shot: what === 'shot' ? shot : undefined, ...(await run(w, what, me, shot)) };
        await page.screenshot({path: path.join(out, `web-sees-unreal-${w}-${what}.png`), timeout: 240000});
        console.log(w, what, JSON.stringify(result[`${w}-${what}`]));
      }
    }
    result.hurt = await run('wand', 'hurt', far, null);
    await page.screenshot({path: path.join(out, 'web-hurt-by-unreal-wand.png'), timeout: 240000});
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-weapons-shared.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
