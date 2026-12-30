// #2362: the web half of tests/surface-views.json. node surface-views-web.cjs BASE_URL OUT_DIR [VIEWS.json] ; writes <name>-web.png and
// (a view file's `hour`, 13 without it) poses.json (the web camera's own eye and turn) for test_surface_views.py. PLAYWRIGHT_MODULE and CHROME_PATH as elsewhere.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs'), path = require('node:path');
const [, , base, out, views = 'surface-views.json'] = process.argv, spec = JSON.parse(fs.readFileSync(path.join(__dirname, views)));
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--mute-audio'] });
  const page = await browser.newPage({ viewport: { width: spec.size[0], height: spec.size[1] } }), poses = [];
  page.on('pageerror', (e) => console.log('page error', e.message));
  await page.goto(`${base}?shot&warm&cloud=&time=${spec.hour ?? 13}&month=7&day=15&freeze&weather=clear&quality=${spec.quality ?? 3}&nobirds&at=3,-12,180`, { waitUntil: 'commit' });
  console.log('loading');
  await page.waitForFunction(() => window.__app?.warm?.done, null, { timeout: 420000 });
  console.log('ready');
  await page.addStyleTag({ content: 'body > *:not(canvas) { visibility: hidden !important }' });
  for (const v of spec.views) {
    const pose = await page.evaluate(({ at, feet, to }) => {
      const a = window.__app, p = a.player;
      p.spawn(at[0], at[1], 0);
      if (feet !== undefined) { p.pos.y = feet; p.eyeY = feet + 1.62; a.camera.position.y = p.eyeY; }
      const c = a.camera, g = p.eyeY - 1.62, dx = to[0] - at[0], dz = to[2] - at[1], dy = (feet === undefined ? g : 0) + to[1] - p.eyeY;
      c.rotation.y = Math.atan2(-dx, -dz); c.rotation.x = Math.atan2(dy, Math.hypot(dx, dz));
      return { yaw: c.rotation.y, pitch: c.rotation.x };
    }, v);
    await page.waitForTimeout(3500);
    Object.assign(pose, await page.evaluate(() => { const c = window.__app.camera; return { eye: c.position.toArray(), fov: c.fov, yaw: c.rotation.y, pitch: c.rotation.x }; }), { name: v.name });
    poses.push(pose); await page.screenshot({ path: path.join(out, `${v.name}-web.png`) }); console.log(v.name, JSON.stringify(pose.eye));
  }
  fs.writeFileSync(path.join(out, 'poses.json'), JSON.stringify({ size: spec.size, hour: spec.hour ?? 13, poses }, null, 1)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
