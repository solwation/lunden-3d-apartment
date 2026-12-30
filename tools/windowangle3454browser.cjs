// #3454: the neighbours' lit windows seen at a shallow angle, with the light's depth offset off (as before) and on, in one page.
//   node tools/windowangle3454browser.cjs BASE_URL OUTDIR   (PLAYWRIGHT_MODULE and CHROME_PATH as elsewhere)
const { chromium, devices } = require(process.env.PLAYWRIGHT_MODULE || 'playwright'), fs = require('node:fs'), path = require('node:path');
const [, , base, out] = process.argv, PROFILES = { desktop: { viewport: { width: 1440, height: 810 } }, phone: { ...devices['Pixel 7'], viewport: { width: 780, height: 360 } } };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--mute-audio'] });
  const result = {}; let bad = 0;
  for (const [name, profile] of Object.entries(PROFILES)) {
    const context = await browser.newContext(profile), page = await context.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error' && /shader|program|WebGL/i.test(m.text())) errors.push(m.text()); });
    await page.goto(`${base}?shot&warm&cloud=&time=18.25&month=11&day=12&freeze&weather=clear&quality=${name === 'phone' ? 1 : 2}&nobirds&at=0,-12,180`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.warm?.done, null, { timeout: 420000 });
    await page.addStyleTag({ content: 'body > *:not(canvas) { visibility: hidden !important }' });
    result[name] = { errors, hours: {} };
    for (const hour of [18.25, 13]) {
      const rows = await page.evaluate((hour) => {
        const a = window.__app, o = a.world.windowLights.object, r = a.renderer, c = a.camera, gl = r.getContext(), V = c.position.constructor, M = c.matrix.constructor;
        a.day.paused = true; a.day.hour = hour; a.step(0); a.step(0);
        const size = [gl.drawingBufferWidth, gl.drawingBufferHeight];
        const read = (x, y) => { const p = new Uint8Array(4 * 9); gl.readPixels(Math.round(x) - 1, Math.round(y) - 1, 3, 3, gl.RGBA, gl.UNSIGNED_BYTE, p); let s = 0; for (let i = 0; i < 36; i += 4) s += p[i] + p[i + 1] + p[i + 2]; return s / 27; };
        const m = new M(), at = new V(), n = new V(), eye = new V(), col = o.instanceColor.array, found = [];
        for (let i = 0; i < o.count; i++) {
          o.getMatrixAt(i, m); at.setFromMatrixPosition(m); n.set(m.elements[8], 0, m.elements[10]).normalize();
          const level = Math.max(col[i * 3], col[i * 3 + 1], col[i * 3 + 2]); found.push({ i, level, at: at.toArray(), n: n.toArray() });
        }
        const near = found.filter((f) => Math.hypot(f.at[0], f.at[2]) < 110), pick = [...near.filter((f) => f.level > 0.3).slice(0, 400).filter((_, k) => k % 10 === 0), ...near.filter((f) => f.level < 0.01).filter((_, k) => k % 40 === 0)];
        const keep = [c.position.clone(), c.quaternion.clone()], out = [];
        for (const f of pick) for (const deg of [8, 45]) {
          const s = Math.sin(deg * Math.PI / 180), k = Math.cos(deg * Math.PI / 180), d = 22;
          eye.set(f.at[0] + (f.n[0] * s - f.n[2] * k) * d, f.at[1], f.at[2] + (f.n[2] * s + f.n[0] * k) * d);
          c.position.copy(eye); at.fromArray(f.at); c.lookAt(at); c.updateMatrixWorld();
          const v = [];
          for (const on of [false, true, null]) { o.visible = on !== null; o.material.polygonOffset = !!on; r.render(a.scene, c); v.push(read(size[0] / 2, size[1] / 2)); }
          o.visible = true; o.material.polygonOffset = true; out.push({ i: f.i, level: +f.level.toFixed(2), deg, before: v[0] - v[2], after: v[1] - v[2] });
        }
        c.position.copy(keep[0]); c.quaternion.copy(keep[1]); return out;
      }, hour);
      const sum = (f) => ({ n: rows.filter(f).length, litBefore: rows.filter((r) => f(r) && r.before > 4).length, litAfter: rows.filter((r) => f(r) && r.after > 4).length });
      const h = result[name].hours[hour] = { shallowLit: sum((r) => r.level > .3 && r.deg === 8), steepLit: sum((r) => r.level > .3 && r.deg === 45), dark: sum((r) => r.level < .01) };
      console.log(name, hour, JSON.stringify(h));
      if (hour === 18.25 && (h.shallowLit.litAfter <= h.shallowLit.litBefore || h.steepLit.litAfter < h.steepLit.litBefore || h.dark.litAfter > h.dark.litBefore)) bad++; // (another lit window can stand in line with a dark one)
      if (hour === 13 && h.dark.litAfter > h.dark.litBefore) bad++;
    }
    for (const on of [false, true]) { // Hus B's lit windows from the side
      await page.evaluate(async (on) => {
        const { SITE } = await import(new URL('src/config.js', location.href).href), b = SITE.blocks.find((x) => x.name === 'Hus B'), a = window.__app, o = a.world.windowLights.object, c = a.camera, col = o.instanceColor.array, faces = {};
        a.day.hour = 18.25; a.step(0); a.step(0);
        const m = new c.matrix.constructor(), at = new c.position.constructor();
        for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, m); at.setFromMatrixPosition(m); if (at.x > b.x0 - 1 && at.x < b.x1 + 1 && at.z > b.z0 - 1 && at.z < b.z1 + 1 && Math.max(col[i * 3], col[i * 3 + 1], col[i * 3 + 2]) > .3) (faces[[Math.round(m.elements[8]), Math.round(m.elements[10])]] ??= []).push(at.toArray()); }
        const [key, list] = Object.entries(faces).sort((p, q) => q[1].length - p[1].length)[0], n = key.split(',').map(Number), mid = [0, 1, 2].map((k) => list.reduce((s, v) => s + v[k], 0) / list.length);
        c.position.set(mid[0] + n[0] * 14 - n[1] * 22, mid[1] - 1, mid[2] + n[1] * 14 + n[0] * 22); at.fromArray(mid); c.lookAt(at); c.updateMatrixWorld();
        o.material.polygonOffset = on; a.renderer.render(a.scene, c);
        document.querySelector('#shot3454')?.remove(); const i = new Image(); i.id = 'shot3454'; i.src = a.renderer.domElement.toDataURL('image/png'); await i.decode(); window.__shot = i.src;
      }, on);
      fs.writeFileSync(path.join(out, `${name}-${on ? 'after' : 'before'}.png`), Buffer.from((await page.evaluate(() => window.__shot)).split(',')[1], 'base64'));
    }
    if (errors.length) { bad++; console.log(errors.slice(0, 3)); }
    await context.close();
  }
  await browser.close(); fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(result, null, 1)); console.log(bad ? 'FEL' : 'OK'); process.exit(bad ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
