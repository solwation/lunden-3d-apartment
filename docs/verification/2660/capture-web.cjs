// #2660: the web side of the dry / rain / winter pictures. Reads the Unreal PIE result (tests/test_paddock_weather.py
// result.json), puts both web ponies where Unreal had them (place, heading, standing or walking), and renders the same
// camera (eye, yaw, pitch, horizontal field of view at 960 x 600) in the same weather: a clear June noon, rain, and
// December with snow lying (the web then shows the rugs and the shelter's straw, garland and bulbs itself).
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node docs/verification/2660/capture-web.cjs http://127.0.0.1:PORT result.json OUTDIR
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const W = 960, H = 600;
const SCENES = {
  'unreal-torrt': { web: 'web-torrt', query: 'month=6&day=15&time=13&weather=clear&snow=0' },
  'unreal-regn': { web: 'web-regn', query: 'month=6&day=15&time=13&weather=rain&snow=0' },
  'unreal-vinter': { web: 'web-vinter', query: 'month=12&day=15&time=13&weather=clear&snow=1' },
};
const GAIT = ['idle', 'walk', 'graze', 'pet'];

async function main() {
  const [base, resultPath, out] = process.argv.slice(2);
  const result = JSON.parse(await fs.readFile(resultPath, 'utf8'));
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const shots = [];
  try {
    for (const [name, shot] of Object.entries(result.shots)) {
      const scene = SCENES[name];
      if (!scene) continue;
      const at = [shot.eyeCm[0] / 100, shot.eyeCm[1] / 100, 0, 0].join(',');
      const url = `${base}/?shot&at=${at}&quality=4&res=full&year=2026&${scene.query}&freeze`;
      const page = await (await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 })).newPage();
      const errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      await page.goto(url, { waitUntil: 'commit' });
      await page.waitForFunction(() => window.__app?.paddock?.riggedPonies?.length === 2, null, { polling: 500, timeout: 600000 });
      await page.evaluate(() => window.__app.renderer.setAnimationLoop(null));
      const state = await page.evaluate(async ({ shot, W, H, GAIT }) => {
        const { camera, player, day, step, frame, renderer, paddock } = window.__app;
        const axes = await import('/tools/unreal-engine/coordinates.mjs');
        player.spawn(shot.eyeCm[0] / 100, shot.eyeCm[1] / 100, 0);
        day.hour = 13; day.paused = true;
        step(0);
        for (let i = 0; i < 30; i++) paddock.update(1 / 30); // the web's own shelter / winter decisions first
        paddock.ponies.forEach((p) => {
          const [X, Y, , yaw, gait] = shot.ponies[p.name];
          const heading = yaw + 90; // actor yaw = heading − 90 (Interchange: the nose is local +Y)
          p.x = X / 100; p.z = Y / 100; p.yaw = (90 - heading) * Math.PI / 180;
          const g = GAIT[gait] ?? 'idle';
          p.state = g === 'walk' ? 'walk' : g === 'graze' ? 'graze' : 'idle'; p.left = 999; p.goal = null; p.drift = null;
          p.target = p.state === 'walk' ? [p.x + Math.sin(p.yaw) * 50, p.z + Math.cos(p.yaw) * 50] : null;
          p.neck = p.state === 'graze' ? 1.5 : p.state === 'walk' ? 0.12 : 0.08;
        });
        for (let i = 0; i < 12; i++) paddock.update(1 / 30);
        frame(1 / 60);
        const placed = {};
        paddock.ponies.forEach((p) => { placed[p.name] = { unreal: axes.webToUnrealRounded([p.x, p.y, p.z]), state: p.state }; });
        camera.position.set(shot.eyeCm[0] / 100, shot.eyeCm[2] / 100, shot.eyeCm[1] / 100);
        camera.rotation.set(shot.pitch * Math.PI / 180, axes.unrealYawToWebYaw(shot.yaw) * Math.PI / 180, 0, 'YXZ');
        camera.aspect = W / H;
        camera.fov = 2 * Math.atan(Math.tan(shot.fov * Math.PI / 360) * H / W) * 180 / Math.PI;
        camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
        renderer.shadowMap.needsUpdate = true;
        renderer.render(window.__app.scene, camera);
        return { placed, winter: paddock.winter, rainy: paddock.rainy, rugs: paddock.blankets?.visible ?? null,
          image: renderer.domElement.toDataURL('image/png').split(',')[1] };
      }, { shot, W, H, GAIT });
      const file = `${scene.web}.png`;
      await fs.writeFile(path.join(out, file), Buffer.from(state.image, 'base64'));
      delete state.image;
      shots.push({ file, url, ...state, errors });
      console.log(file, JSON.stringify(state));
      await page.context().close();
    }
    await fs.writeFile(path.join(out, 'web-result.json'), JSON.stringify({ shots }, null, 2) + '\n');
  } finally { await browser.close(); }
}
main().catch((e) => { console.error(e); process.exitCode = 1; });
