// #2658: the web side of the pony comparison. Reads the Unreal PIE result (tests/test_paddock_ponies.py result.json), puts
// both web ponies at the same places, headings and states, and renders the same camera (eye, yaw, pitch, 50° horizontal
// field of view at 960 x 600) at the same summer noon.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node docs/verification/2658/capture-web-ponies.cjs http://127.0.0.1:PORT result.json OUTDIR
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const W = 960, H = 600;

async function main() {
  const [base, resultPath, out] = process.argv.slice(2);
  const result = JSON.parse(await fs.readFile(resultPath, 'utf8'));
  await fs.mkdir(out, { recursive: true });
  const first = result.stretches[0];
  const at = [first.camera.eyeCm[0] / 100, first.camera.eyeCm[1] / 100, 0, 0].join(',');
  const url = `${base}/?shot&at=${at}&quality=4&res=full&time=13&year=2026&month=6&day=15&weather=clear&freeze&snow=0`;
  const browser = await chromium.launch({ args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const shots = [];
  try {
    const page = await (await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 })).newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(url, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.paddock?.riggedPonies?.length === 2, null, { polling: 500, timeout: 600000 });
    await page.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    for (const row of result.stretches) {
      const scene = { [row.pony]: [...row.cm, row.yaw, row.state] };
      for (const [name, v] of Object.entries(row.others)) scene[name] = [v[0], v[1], v[2], v[3] + 90, 'idle']; // actor yaw = heading − 90
      const state = await page.evaluate(async ({ scene, cam, W, H }) => {
        const { camera, player, day, step, frame, renderer, paddock } = window.__app;
        const axes = await import('/tools/unreal-engine/coordinates.mjs');
        player.spawn(cam.eyeCm[0] / 100, cam.eyeCm[1] / 100, 0);
        day.hour = 13; day.paused = true;
        step(0);
        const placed = {};
        paddock.ponies.forEach((p) => {
          const [X, Y, , heading, st] = scene[p.name];
          p.x = X / 100; p.z = Y / 100; p.yaw = (90 - heading) * Math.PI / 180; // heading = 90° − rotation.y
          p.state = st === 'feed' ? 'graze' : st; p.left = 999; p.goal = null; p.drift = null;
          p.target = st === 'walk' ? [p.x + Math.sin(p.yaw) * 50, p.z + Math.cos(p.yaw) * 50] : null;
          p.neck = st === 'graze' ? 1.5 : st === 'walk' ? 0.12 : 0.08;
        });
        for (let i = 0; i < 12; i++) paddock.update(1 / 30); // settle the clip pose (a walking pony moves ~0.3 m)
        frame(1 / 60); // before the camera: the game's frame sets its own field of view and pose
        paddock.ponies.forEach((p) => { placed[p.name] = { x: p.x, y: p.y, z: p.z, state: p.state, unreal: axes.webToUnrealRounded([p.x, p.y, p.z]) }; });
        camera.position.set(cam.eyeCm[0] / 100, cam.eyeCm[2] / 100, cam.eyeCm[1] / 100);
        camera.rotation.set(cam.pitch * Math.PI / 180, axes.unrealYawToWebYaw(cam.yaw) * Math.PI / 180, 0, 'YXZ');
        camera.aspect = W / H;
        camera.fov = 2 * Math.atan(Math.tan(cam.horizontalFov * Math.PI / 360) * H / W) * 180 / Math.PI;
        camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
        renderer.shadowMap.needsUpdate = true;
        renderer.render(window.__app.scene, camera);
        return { placed, verticalFov: camera.fov, eye: camera.position.toArray(), image: renderer.domElement.toDataURL('image/png').split(',')[1] };
      }, { scene, cam: row.camera, W, H });
      const name = `web-${row.pony.toLowerCase()}-${row.gait}.png`;
      await fs.writeFile(path.join(out, name), Buffer.from(state.image, 'base64'));
      delete state.image;
      shots.push({ name, pony: row.pony, gait: row.gait, ...state });
      console.log(name, JSON.stringify(state));
    }
    await fs.writeFile(path.join(out, 'web-result.json'), JSON.stringify({ url, shots, errors }, null, 2) + '\n');
    if (errors.length) console.warn('page errors:', errors);
  } finally { await browser.close(); }
}
main().catch((e) => { console.error(e); process.exitCode = 1; });
