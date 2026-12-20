// #3078: the web player's pictures of the spray cans' round: the real game page, given the spots the web player received from
// the local room in unreal/Launcher.Tests SprayCansTests (LUNDEN_SPRAY_WEB_OUT: the web's wire records, the Unreal game's
// paint) as the room's `gf` message through the web's own ghosts.onGraffiti -> GraffitiSync.receive, and the electrical
// cabinet shut or open, seen from the eyes of tests/test_spray.py's pictures (its result.json "shots").
//   PLAYWRIGHT_MODULE=… [CHROME_PATH=…] node tools/unreal-engine/tests/spray-web.cjs http://localhost:PORT OUT_DIR RESULT_JSON SPOTS_JSON
// Writes OUT_DIR/web-<shot>.png and OUT_DIR/web-spray.json.
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const VIEWS = { '01-cabinet-shut': { open: false }, '02-cabinet-open': { open: true }, '04-two-strokes': { open: false } };

(async () => {
  const [base, out, resultPath, spotsPath] = process.argv.slice(2);
  const pie = JSON.parse(fs.readFileSync(resultPath, 'utf8')), spots = JSON.parse(fs.readFileSync(spotsPath, 'utf8'));
  fs.mkdirSync(out, { recursive: true });
  const web = (v) => [v[0] / 100, v[2] / 100, v[1] / 100]; // Unreal (x, y, z) cm = the web's (x, z, y) m
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=d3d11'] });
  const report = { spots: spots.length, views: {} };
  try {
    const [w, h] = Object.values(pie.shots)[0]?.size ?? [1280, 720]; // (the Unreal pictures' size, so the views match)
    const page = await browser.newPage({ viewport: { width: w, height: h } });
    page.on('pageerror', (e) => console.error('pageerror', e.message));
    const first = web(Object.values(pie.shots)[0].eye); // (start there: the street's detail is loaded round the start)
    await page.goto(`${base}/?shot&quality=4&res=full&time=14&year=2026&month=6&day=15&weather=clear&freeze&at=${first[0]},${first[2]},0,0,${first[1] - 1.62}`, { waitUntil: 'commit' });
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__graffitiSync && !!window.__elCabinet, null, { polling: 500, timeout: 600000 });
    await page.waitForLoadState('load', { timeout: 120000 });
    await page.waitForTimeout(8000);
    report.merged = await page.evaluate((s) => { const before = window.__graffiti.count; window.__ghosts.onGraffiti({ t: 'gf', s }); window.__graffiti.update(0); return window.__graffiti.count - before; }, spots);
    await page.addStyleTag({ content: '* { visibility: hidden !important } canvas { visibility: visible !important }' });
    await page.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    for (const [name, v] of Object.entries(VIEWS)) {
      const shot = pie.shots[name];
      if (!shot) continue;
      const eye = web(shot.eye), look = web(shot.look);
      report.views[name] = await page.evaluate(({ eye, look, fov, open }) => {
        const a = window.__app, c = a.camera, cab = window.__elCabinet;
        const aim = () => { c.layers.enableAll(); c.aspect = innerWidth / innerHeight; c.fov = 2 * Math.atan(Math.tan(fov * Math.PI / 360) / c.aspect) * 180 / Math.PI; // (Unreal's FOV is horizontal)
          c.position.set(...eye); c.lookAt(...look); c.updateProjectionMatrix(); c.updateMatrixWorld(true); };
        a.player.pos.set(eye[0], eye[1] - 1.62, eye[2]);
        if (open !== cab.lid.isOpen) cab.lid.toggle();
        for (let i = 0; i < 40; i++) { a.frame(0.05); aim(); }
        for (const can of cab.cans) can.idle();
        aim();
        a.detail?.()?.update(c);
        a.scene.updateMatrixWorld(true);
        a.renderer.render(a.scene, c);
        return { open: cab.lid.isOpen, cans: cab.cans.map((k) => k.model.visible), painted: window.__graffiti.count, at: c.position.toArray().map((x) => +x.toFixed(2)) };
      }, { eye, look, fov: shot.fov, open: v.open });
      await page.waitForTimeout(500);
      await page.evaluate(() => { const a = window.__app; a.renderer.render(a.scene, a.camera); });
      await page.screenshot({ path: path.join(out, `web-${name}.png`), timeout: 180000, animations: 'disabled' });
    }
    fs.writeFileSync(path.join(out, 'web-spray.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify(report));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
