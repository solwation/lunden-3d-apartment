// #2715: the web side of the shared Nerf comparison: the real game page, where the Unreal player arrives as the room sends an
// armed player (`{ t: 's', i, p, r, look, h: 'nerf', av }` into src/ghosts.js Ghosts.message) and is drawn by the web's own ghost
// code (ghostprops.js nerf), while we hold a blaster too (a fight: both solid). Then the room's messages as src/combat.js gets
// them: the Unreal player's dart (combat.remote, the launcher's rounding of what test_nerf_shared.py sent), our hit receipt
// (combat.hit) and our hurt (combat.hurt). The camera stands where test_nerf_shared.py put the web player, looking at the Unreal one.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] node tools/unreal-engine/tests/nerf-shared-web.cjs http://localhost:PORT OUT_DIR RESULT_JSON
// RESULT_JSON: test_nerf_shared.py's result.json (its "spot" and "sentHit"). Writes OUT_DIR/web-*.png and OUT_DIR/web-nerf-shared.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177';

async function main() {
  const [base = 'http://localhost:8846', out = '.', resultPath = 'result.json'] = process.argv.slice(2);
  const pie = JSON.parse(await fs.readFile(resultPath, 'utf8'));
  await fs.mkdir(out, {recursive: true});
  const web = (v) => [v[0] / 100, v[2] / 100, v[1] / 100]; // Unreal (x, y, z) cm = the web's (x, z, y) m
  const me = web(pie.spot.webFeet), them = web(pie.spot.unrealFeet);
  const f = pie.sentHit.slice(3, 10).map(Number); // shared a nerf ox oy oz dx dy dz s to (Unreal cm and axes)
  const shot = {t: 'a', i: 'unreal-1', w: 'nerf', o: [f[0] / 100, f[2] / 100, f[1] / 100].map((x) => Math.round(x * 100) / 100),
    d: [f[3], f[5], f[4]].map((x) => Math.round(x * 1000) / 1000), s: f[6]};
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {spot: pie.spot, shot};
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
    u.search = new URLSearchParams({shot: '', at: `${me[0].toFixed(2)},${me[2].toFixed(2)},0,0,${me[1].toFixed(2)}`, quality: '4', res: 'full', cloud: '',
      time: '13', year: '2026', month: '12', day: '12', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts && !!window.__app?.combat, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click({timeout: 5000}).catch(() => {});
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async ({ what, LOOK, them, me, shot }) => {
      const {step, ghosts, camera, combat} = window.__app;
      ghosts.connect = () => {}; ghosts.on = true; ghosts.weapon = () => 'nerf'; // (we hold a blaster: a fight)
      combat.weapon = () => 'nerf';
      const ry = Math.atan2(-(me[0] - them[0]), -(me[2] - them[2])); // the Unreal player faces us
      const send = () => ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Unreal', av: LOOK, p: them, r: ry, look: [0, 0], h: 'nerf' }));
      for (let t = 0; t < 1.6; t += 0.2) {
        send();
        for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); }
        await new Promise((r) => setTimeout(r, 200));
      }
      const g = ghosts.others.get('unreal-1');
      const e = camera.position, dx = them[0] - e.x, dz = them[2] - e.z;
      camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(them[1] + 1.1 - e.y, Math.hypot(dx, dz));
      if (what === 'dart') { combat.remote(shot, g); for (let i = 0; i < 4; i++) { step(1 / 60); combat.update?.(1 / 60); } }
      if (what === 'hit') combat.hit({ t: 'hit', to: 'unreal-1', w: 'nerf', l: 9, dead: false }, g);
      if (what === 'hurt') combat.hurt({ t: 'hurt', by: 'unreal-1', w: 'nerf', l: 9, dead: false }, 'unreal-1');
      window.__app.frame(1 / 60);
      return { ghost: !!g, h: g?.h ?? null, solid: !!g?.solid, prop: !!g?.prop?.visible, seen: combat.seen ?? null, lastSeen: combat.lastSeen ?? null,
        hits: combat.hits ?? null, lives: combat.lives ?? null, marker: document.getElementById('hit-marker')?.textContent ?? null, eye: camera.position.toArray() };
    }, { what, LOOK, them, me, shot });
    for (const name of ['armed', 'dart', 'hit', 'hurt']) {
      result[name] = await run(name);
      await page.screenshot({path: path.join(out, `web-sees-unreal-${name}.png`), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-nerf-shared.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
