// Mirror sharpness and coverage (#3138): the real app, the camera 1 m in front of a mirror, one image per quality level
// and the mirror pass's numbers (target size, the screen rectangle and pixels it renders, whether the looked-at mirror is
// active, also on the first frame after switching from another mirror). `&test=lazy` only so the loop does not render
// every frame under SwiftShader (a 1920×1080 frame took > 30 s under load); the frames compared are drawn explicitly
// with shadows on (`testMode.setFull`) at the pinned level, the same way before and after. No antialiasing (test mode).
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/mirrorsharp3138.cjs BASE OUT [mirror=nissedal] [levels=3,1] [dpr=1.5]
// EXTRA_QS: more game URL parameters (e.g. `&lowmem` for the phone path). The `perf` numbers: the mirror pass alone (median of 5 draws) between two gl.finish() calls, its draw calls, and the whole
// frame. SwiftShader rasterises on the CPU: the times compare before / after on this machine, not a GPU's cost.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE);
const fs = require('fs');
const [base, out, name = 'nissedal', levelsArg = '3,1', dprArg = '1.5'] = process.argv.slice(2);
const levels = levelsArg.split(',').map(Number), dpr = +dprArg;
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  let pass = true;
  for (const q of levels) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: dpr });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => console.log('pageerror', e.message));
    await page.goto(`${base}/index.html?cloud=&shot&test=lazy&time=12&month=7&day=1&freeze&weather=clear&mess=0&quality=${q}&at=2.8,9,180,0${process.env.EXTRA_QS || ''}`);
    await page.waitForFunction(() => window.__app?.reflectors && window.__app?.testMode, null, { timeout: 900000, polling: 1000 });
    const info = await page.evaluate(async ({ name, q }) => {
      const { player, camera, reflectors, scene, renderer, quality, testMode } = window.__app;
      const V = camera.position.constructor;
      const tick = () => new Promise((r) => requestAnimationFrame(r)); // a logic frame (the loop runs updateReflections)
      testMode.setFull(true); quality.set(q, 'testmode'); // shadows on, the level under test
      scene.updateMatrixWorld(true);
      const list = reflectors().map((m) => ({ name: m.name, level: m.level, p: m.r.getWorldPosition(new V()).toArray().map((v) => +v.toFixed(2)) }));
      const stand = (m, dist, side = 0.25) => { // `dist` m in front of the glass, a little to the side, looking at its middle
        const p = m.r.getWorldPosition(new V()), n = new V(0, 0, 1).transformDirection(m.r.matrixWorld).setY(0).normalize();
        const s = new V(-n.z, 0, n.x), eye = p.clone().addScaledVector(n, dist).addScaledVector(s, side);
        const floor = m.level === 1 ? 3.25 : 0, yaw = Math.atan2(n.x, n.z);
        player.spawn(eye.x, eye.z, yaw); player.pos.y = floor;
        camera.rotation.set(Math.atan2(p.y - (floor + 1.62), dist), yaw, 0, 'YXZ');
      };
      const active = () => reflectors().find((x) => x.r.visible)?.name ?? null;
      const target = reflectors()[0].r.getRenderTarget();
      const m = reflectors().find((x) => x.name === name), other = reflectors().find((x) => x.name !== name && x.level === m.level);
      stand(other, 1); for (let i = 0; i < 3; i++) await tick();
      const before = active();
      stand(m, 1); await tick();
      const firstAfterSwitch = active();
      for (let i = 0; i < 3; i++) await tick();
      const gl = renderer.getContext(), rbd = renderer.renderBufferDirect, own = m.r.onBeforeRender, pass = [], calls = [], whole = [];
      let n = 0;
      renderer.renderBufferDirect = function (...a) { n++; return rbd.apply(this, a); };
      m.r.onBeforeRender = function (...a) { gl.finish(); const t = performance.now(), n0 = n; own.apply(this, a); gl.finish(); if (n > n0) { pass.push(performance.now() - t); calls.push(n - n0); } };
      let png = null;
      for (let i = 0; i < 5; i++) {
        for (const x of reflectors()) x.r.hold = false; // every explicit draw redraws the mirror (the loop's cadence is not under test)
        gl.finish(); const t = performance.now(); testMode.draw(); gl.finish(); whole.push(performance.now() - t);
        if (i === 4) png = renderer.domElement.toDataURL('image/png');
      }
      renderer.renderBufferDirect = rbd; m.r.onBeforeRender = own;
      const med = (a) => { const s = [...a].sort((x, y) => x - y); return s.length ? +s[s.length >> 1].toFixed(1) : null; };
      return { level: quality.level, mirrors: list, before, active: active(), firstAfterSwitch, target: [target.width, target.height],
        rect: m.r.rect ? m.r.rect.toArray().map((v) => +v.toFixed(3)) : null, px: m.r.userData.mirrorPx ?? null,
        perf: { passes: pass.length, passMs: med(pass), passCalls: med(calls), frameMs: med(whole) },
        buffer: [renderer.domElement.width, renderer.domElement.height], pixelRatio: renderer.getPixelRatio(), png };
    }, { name, q });
    fs.writeFileSync(`${out}/${name}-q${q}.png`, Buffer.from(info.png.split(',')[1], 'base64'));
    delete info.png;
    console.log(JSON.stringify({ q, ...info }));
    const ok = q === 0 ? true : info.active === name && info.firstAfterSwitch === name && info.perf.passes > 0;
    console.log(`${ok ? 'PASS' : 'FAIL'} quality ${q}: ${name} active ${info.active}, first frame after switching ${info.firstAfterSwitch}, ${info.perf.passes} mirror passes`);
    pass &&= ok;
    await ctx.close();
  }
  await browser.close();
  process.exit(pass ? 0 : 1);
})().catch((e) => { console.log('ERROR', e.message); process.exit(1); });
