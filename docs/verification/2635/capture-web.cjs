// #2635: the web side of #2606's daylight views (and the L1007 control view), with web isolation variants.
//   PLAYWRIGHT_MODULE=… THREE_DIR=node_modules/three tools/browsertest.sh node docs/verification/2635/capture-web.cjs \
//     http://localhost:PORT OUT_DIR [view,…] [variant,…]
// Views come from the Unreal player cameras of docs/verification/2606/native-after.json (eye in cm, Unreal yaw/pitch),
// shot like the Unreal side: 960 x 540, 90 degrees horizontal, 15 October 2026 14:00, clear, lamps off, clock frozen.
// Variants: `day` (the game), `nowin` (WindowLight off: the even global light indoors), `base` (WindowLight on with its
// sky, bounce and sun-patch sources at 0: only the kept base share, its tint and the fill cut). Writes OUT_DIR/<view>-<variant>.png
// and OUT_DIR/web-capture.json.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const native = require('../2606/native-after.json');

const VIEWS = ['l1004-living', 'l1004-hall', 'l1201-living', 'l1201-hall', 'l1007-control'];
const SIZE = {width: 960, height: 540};
const HFOV = 90;

function webView(id) {
  const v = native.views[id + '-day'];
  // Unreal: X east, Y south, Z up (cm); yaw 0 looks east, 90 south. three: x east, z south, y up; rotation.y 0 looks
  // north (-z) and turns counter-clockwise seen from above, so it looks east at -90 and south at 180.
  return {id, x: v.eye[0] / 100, y: v.eye[2] / 100, z: v.eye[1] / 100, yaw: 270 - v.yaw, pitch: v.pitch};
}

async function capture(page, view, variant, out) {
  const {state, image} = await page.evaluate(async ({view, variant, hfov, size}) => {
    const {camera, player, day, lights, visitLights, weather, renderer, scene, step, frame, windowLight} = window.__app;
    const {WINDOW_LIGHT} = await import('/src/config.js');
    const keep = window.__wl2635 ??= {gain: WINDOW_LIGHT.gain, sunGain: WINDOW_LIGHT.sunGain};
    WINDOW_LIGHT.gain = variant === 'base' ? 0 : keep.gain;
    WINDOW_LIGHT.sunGain = variant === 'base' ? 0 : keep.sunGain;
    windowLight.enabled = variant !== 'nowin';
    const eyeHeight = 1.62; // unreal/Lunden/Tests/views.json standingEyeHeightM
    player.spawn(view.x, view.z, view.yaw * Math.PI / 180);
    player.pos.y = view.y - eyeHeight;
    [day.year, day.month, day.date] = [2026, 10, 15];
    day.hour = 14;
    day.paused = true;
    weather.force = 'clear';
    lights.forced = false;
    lights.setAll(false);
    visitLights.setAll(false);
    const pose = () => {
      camera.position.set(view.x, view.y, view.z);
      camera.rotation.set(view.pitch * Math.PI / 180, view.yaw * Math.PI / 180, 0, 'YXZ');
      camera.fov = 2 * Math.atan(Math.tan(hfov * Math.PI / 360) * size.height / size.width) * 180 / Math.PI;
      camera.aspect = size.width / size.height;
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld(true);
    };
    for (let i = 0; i < 3; i++) { pose(); step(0); }
    pose();
    renderer.shadowMap.needsUpdate = true;
    frame(1 / 60);
    pose();
    renderer.render(scene, camera);
    const state = {eye: camera.position.toArray(), yaw: camera.rotation.y * 180 / Math.PI, pitch: camera.rotation.x * 180 / Math.PI,
      fov: camera.fov, day: [day.year, day.month, day.date, day.hour, day.paused], daylight: day.daylight, overcast: day.overcast,
      exposure: renderer.toneMappingExposure, toneMapping: renderer.toneMapping, windowActive: windowLight.active,
      region: windowLight.region?.id ?? null, winA: Array.from(window.__app.windowLight.u.winA.value),
      lampsOn: lights.slots.filter((slot) => slot.lamp).length};
    return {state, image: renderer.domElement.toDataURL('image/png').split(',')[1]};
  }, {view, variant, hfov: HFOV, size: SIZE});
  const near = (a, b, what) => assert.ok(Math.abs(a - b) < 1e-4, `${view.id} ${what}: ${a} != ${b}`);
  near(state.eye[0], view.x, 'x'); near(state.eye[1], view.y, 'y'); near(state.eye[2], view.z, 'z');
  assert.deepEqual(state.day, [2026, 10, 15, 14, true]);
  const name = `${view.id}-${variant}`;
  await fs.writeFile(path.join(out, name + '.png'), Buffer.from(image, 'base64'));
  console.log(name, JSON.stringify(state));
  return {name, view, variant, ...state};
}

async function main() {
  const [base = 'http://localhost:8635', out = '.', names, variantList = 'day,nowin,base'] = process.argv.slice(2);
  const views = (names ? names.split(',') : VIEWS).map(webView);
  const variants = variantList.split(',');
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  try {
    const ctx = await browser.newContext({viewport: SIZE, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) { // serve three.js from a local copy (same version as the import map)
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', (err) => { errors.push(err.message); console.error(err.message); });
    const v = views[0], u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: [v.x, v.z, v.yaw, v.pitch, 0].join(','), quality: '4', res: 'full', cloud: '',
      time: 14, year: 2026, month: 10, day: 15, weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => {
      const error = document.querySelector('[data-startup-error]');
      if (error && !error.hidden && error.textContent) throw new Error(error.textContent);
      return !!window.__app?.renderer;
    }, null, {polling: 500, timeout: 600000});
    await page.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await page.waitForLoadState('load', {timeout: 120000});
    const rows = [];
    for (const view of views) for (const variant of variants) rows.push(await capture(page, view, variant, out));
    await fs.writeFile(path.join(out, 'web-capture.json'), JSON.stringify({size: SIZE, horizontalFov: HFOV, shots: rows}, null, 2) + '\n');
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}
main().catch((err) => { console.error(err); process.exitCode = 1; });
