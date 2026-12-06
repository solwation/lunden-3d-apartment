// #2638: a fresh browser (a second, restarted client) reads the drawings on the fridge and freezer doors from the
// isolated local Worker that test_drawings.py used (cloudflare/dev.mjs on loopback): the two the test put up through
// the Worker and the one the native player taped on the fridge door. It photographs them from the same pose as the
// native pictures (test_drawings.py DOOR_EYE / DOOR_LOOK), door shut and open, and reports where each one is in the
// world (Unreal cm) to compare with the native placements.
//   node tools/drawingdoors2638browser.cjs <site base> <worker url> <keep.json from test_drawings.py> <out dir>
const kit = require('./testkit.cjs'), fs = require('node:fs'), path = require('node:path');
const [base = 'http://localhost:8137', worker, keepFile, out = '/tmp/drawing2638'] = process.argv.slice(2);
const keep = JSON.parse(fs.readFileSync(keepFile, 'utf8'));
if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+\/?$/.test(worker || '')) throw new Error('A loopback Worker is required');
const ids = Object.values(keep.doors ?? {});
if (ids.length < 3) throw new Error('keep.json has no door drawings (run test_drawings.py with LUNDEN_DRAWINGS_TEST_KEEP)');
(async () => {
  const browser = await kit.launch(), result = { ids, errors: [] };
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => result.errors.push(e.message));
    const at = '4.05,3.45,180,-6,0'; // x, z, yaw (south), pitch, feet: the eye 1.62 m up (PLAYER.eye)
    await page.goto(`${base}/?shot&cloud=${encodeURIComponent(worker.replace(/\/$/, ''))}&at=${at}&time=13&freeze&weather=clear&test=lazy`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.renderer, null, { timeout: 600000, polling: 200 }); await kit.skipNameDialog(page);
    await page.waitForFunction((list) => list.every((id) => __app.posters.byId(id)?.mesh.material.map.image?.width > 300), ids, { timeout: 120000, polling: 500 });
    const measure = () => page.evaluate((list) => {
      const v = new __app.posters.group.position.constructor();
      const cam = __app.camera.getWorldPosition(v.clone());
      return { eyeCm: [cam.x * 100, cam.z * 100, cam.y * 100].map((n) => +n.toFixed(2)),
        drawings: Object.fromEntries(list.map((id) => {
          const p = __app.posters.byId(id), w = p.mesh.getWorldPosition(v.clone());
          const n = v.clone().set(0, 0, 1).applyQuaternion(p.mesh.getWorldQuaternion(new p.mesh.quaternion.constructor()));
          return [id, { surface: p.rec.surface, pos: p.rec.pos, worldCm: [w.x * 100, w.z * 100, w.y * 100].map((n) => +n.toFixed(2)),
            facing: [n.x, n.z, n.y].map((k) => +k.toFixed(4)) }];
        })) };
    }, ids);
    for (let i = 0; i < 4; i++) await page.evaluate(() => __app.step(0));
    fs.mkdirSync(out, { recursive: true });
    result.closed = await measure();
    await kit.shot(page, path.join(out, 'web-doors-closed.png'));
    await page.evaluate(() => { for (const l of __app.world.lids) if (l.kind === 'fridge' && !l.isOpen) { l.toggle(); for (let i = 0; i < 30; i++) l.update(0.1); } });
    for (let i = 0; i < 4; i++) await page.evaluate(() => __app.step(0));
    result.open = await measure();
    await kit.shot(page, path.join(out, 'web-doors-open.png'));
    await ctx.close();
  } finally { await browser.close(); }
  // compare with the native placements (test_drawings.py door_poses)
  const native = keep.unreal ?? {}, gap = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
  result.compare = {};
  for (const state of ['closed', 'open']) for (const [surface, id] of Object.entries(keep.doors)) {
    const n = native[state]?.[surface], w = result[state].drawings[id];
    if (n && w) result.compare[`${surface}-${state}`] = { gapCm: +gap(n.worldCm, w.worldCm).toFixed(3), facingDot: +n.facing.reduce((s, v, i) => s + v * w.facing[i], 0).toFixed(5) };
  }
  fs.writeFileSync(path.join(out, 'web-doors.json'), JSON.stringify(result, null, 1)); console.log(JSON.stringify(result, null, 1));
  const bad = Object.values(result.compare).some((c) => c.gapCm > 1 || c.facingDot < 0.999);
  if (result.errors.length || bad || Object.keys(result.compare).length < 4) process.exitCode = 1;
})().catch((e) => { console.error(e); process.exitCode = 1; });
