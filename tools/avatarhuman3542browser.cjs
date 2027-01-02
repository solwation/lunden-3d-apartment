// #3542: our own body from above, before (the local figure) and after (Foundry's person), in the running game, and trained arms beside it.
// Serve the checkout with three@0.170.0 in node_modules:
//   BROWSERTEST_MEM=6G tools/browsertest.sh node tools/avatarhuman3542browser.cjs http://127.0.0.1:8542 OUT [desktop,phone,rest,arms]
const { launch } = require('./testkit.cjs');
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const [origin, out, parts = 'desktop,phone,rest,arms'] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');

async function views(foundry) {
  const a = __app, { player, camera, ghosts, renderer, scene, world } = a, C = await import('/src/config.js');
  renderer.setAnimationLoop(null);
  const base = { ...C.avatarLook('3542'), ...C.defaultFaceLook(), style: 0, sleeves: 0, cut: 0, legs: 0, gender: 0, height: 180, facial: 0, hat: 0, bodyBuild: 4, top: 0x2f6db5, pants: 0x2c3140, shoes: 0xe8e8e8, skin: 0xe0ae8a };
  const looks = { plain: base, heavy: { ...base, bodyBuild: 8, sleeves: 1 }, dress: { ...base, gender: 1, style: 1, height: 168, legs: 4, top: 0xb5372f, pants: 0xb5372f, shoeModel: 3 }, coat: { ...base, cut: 4, outer: 2, sleeves: 1, shoeModel: 1 }, apron: { ...base, height: 170, legs: 1, extras: { top: 1, apron: 7 } }, child: { ...base, height: 120, legs: 1, socks: 1 } };
  ghosts.reset = () => {}; a.testMode?.setFull(true);
  const spots = []; for (let x = .5; x < world.size.x; x += .25) for (let z = .5; z < world.size.z; z += .25) if (world.roomAt(0, x, z) === 'Vardagsrum') spots.push([x, z]);
  const x = spots.reduce((s, p) => s + p[0], 0) / spots.length, z = spots.reduce((s, p) => s + p[1], 0) / spots.length;
  const rows = {};
  const measure = () => {
    renderer.info.reset(); const t = performance.now(); renderer.render(scene, camera); renderer.getContext().readPixels(0, 0, 1, 1, 6408, 5121, new Uint8Array(4));
    return { ms: performance.now() - t, calls: renderer.info.render.calls, triangles: renderer.info.render.triangles };
  };
  for (const [name, look] of Object.entries(looks)) {
    ghosts.setMyLook(look);
    const g = ghosts.selfGhost(), tall = C.avatarEyeHeight(look);
    if (foundry) await g.avatar.human.ensure();
    for (const [pose, pitch] of name === 'plain' ? [['stand', -1.2], ['walk', -1.1], ['run', -1.0], ['crouch', -1.1]] : [['stand', -1.2], ['walk', -1.0]]) {
      player.pos.set(x, player.groundAt(x, z, 0), z); const speed = { walk: 1.4, run: 4 }[pose] ?? 0, c = pose === 'crouch', y = player.pos.y;
      const pass = (i, t) => { ghosts.track({ p: [x, y, z - speed * i / 30], r: 0, look: [0, pitch], pose: 0, c, h: '', hi: '' }, t); };
      const real = performance.now; let now = real.call(performance); performance.now = () => now;
      try {
        g.avatar.poseMotion = null;
        for (let i = 0; i < 46; i++) { now += 33.3; pass(i, now); ghosts.showStandBody(); }
      } finally { performance.now = real; }
      camera.position.set(x, y + (c ? .95 * tall / 1.62 : tall), z - speed * 45 / 30); camera.rotation.set(pitch, 0, 0, 'YXZ'); scene.updateMatrixWorld(true);
      const kids = camera.children.filter((o) => o.visible); kids.forEach((o) => { o.visible = false; });
      measure(); measure(); const shown = Array.from({ length: 3 }, measure), image = renderer.domElement.toDataURL('image/jpeg', .9).split(',')[1];
      g.root.visible = false; measure(); const without = Array.from({ length: 3 }, measure); g.root.visible = true; kids.forEach((o) => { o.visible = true; });
      const mid = (list) => list.map((r) => r.ms).sort((p, q) => p - q)[1];
      console.log('view', name, pose, Math.round(performance.now() / 1000)); rows[`${name}-${pose}`] = { calls: shown[0].calls - without[0].calls, triangles: shown[0].triangles - without[0].triangles, ms: +(mid(shown) - mid(without)).toFixed(1), person: !!g.avatar.human?.person, image };
      ghosts.showSelf(false);
    }
    if (foundry && ['plain', 'dress'].includes(name)) { const t = performance.now(); for (let i = 0; i < 100; i++) { g.avatar.bones.thighL.rotateX(.02 * (i % 2 ? 1 : -1)); g.avatar.human.sync(); } rows[`${name}-stand`].syncMs = +((performance.now() - t) / 100).toFixed(2); }
  }
  return rows;
}

async function arms([phone]) {
  const { T, Avatar, renderer: R, scene, camera } = H, { PEOPLE } = await import('/src/avatarhuman.js'), { avatarLook, defaultFaceLook } = await import('/src/config.js');
  H.setLooks([]);
  const base = { ...avatarLook('x'), ...defaultFaceLook(), height: 180, bodyBuild: 4, facial: 0, legs: 0, cut: 1, sleeves: 0, style: 0, gender: 0, skin: 0xe0ae8a, hair: 0x4a3320, top: 0x2f6db5, pants: 0x2c3140, shoes: 0xe8e8e8 };
  const looks = [base, { ...base, cut: 0 }, { ...base, gender: 1, style: 1, height: 168 }, { ...base, height: 125, cut: 0 }], w = 240, h = 480, canvas = document.createElement('canvas'); canvas.width = w * looks.length * 2; canvas.height = h * 2;
  const g = canvas.getContext('2d'), cost = []; R.setPixelRatio(1); R.setSize(w, h);
  for (const on of [false, true]) for (const [i, look] of looks.entries()) for (const pump of [0, 1]) {
    PEOPLE.on = on; const a = new Avatar(look, undefined, { closeUp: !phone }); a.noIdle = true; a.object.rotation.y = .3; scene.add(a.object); a.setPump(pump);
    for (let k = 0; k < 9; k++) a.update(1 / 30, { motionFrame: [0, 0, 0] }); await a.ensurePortrait(); a.human?.sync();
    const k = look.height / 180; Object.assign(camera, { left: -.45 * k, right: .45 * k, top: .9 * k, bottom: -.9 * k }); camera.updateProjectionMatrix(); camera.position.set(0, 1.05 * k, 3); camera.lookAt(0, 1 * k, 0);
    R.info.reset(); R.render(scene, camera); g.drawImage(R.domElement, (2 * i + pump) * w, on * h); cost.push([on ? 'foundry' : 'local', i, 'pump', pump, R.info.render.calls, R.info.render.triangles]);
    a.object.removeFromParent(); a.dispose();
  }
  return { cost, image: canvas.toDataURL('image/jpeg', .9).split(',')[1] };
}

// Settled in the real armchair, on the chaise and in bed, with the real Rest and pose, above: before, below: after.
const restPage = `<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script><script type="module">
import * as T from 'three'; import { armchair, sofa, bed } from '/src/furniture.js'; import { Rest, restTarget } from '/src/rest.js'; import { restState } from '/src/remote-pose.js'; import { Ghosts } from '/src/ghosts.js';
import { PEOPLE } from '/src/avatarhuman.js'; import { avatarBody, avatarLook, defaultFaceLook, REST } from '/src/config.js';
const scene = new T.Scene(), camera = new T.PerspectiveCamera(64, 1.4, .025, 60), R = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); camera.rotation.order = 'YXZ'; scene.background = new T.Color(0xd4dbe0); scene.add(camera); R.setSize(420, 300); R.toneMapping = T.NeutralToneMapping;
scene.add(new T.HemisphereLight(0xffffff, 0x8b8175, 2)); const sun = new T.DirectionalLight(0xfff0dc, 2.5); sun.position.set(3, 5, 2); scene.add(sun);
const floor = new T.Mesh(new T.PlaneGeometry(35, 18), new T.MeshStandardMaterial({ color: 0xb5a18c })); floor.rotation.x = -Math.PI / 2; floor.position.y = -.015; scene.add(floor);
const targets = [armchair(), sofa({ type: 'sofa', chaise: 'right' }), bed({ type: 'bed', w: 1.8, l: 2 })].map((o, i) => { o.position.set(i * 4, 0, 0); o.rotation.y = .43; scene.add(o); return restTarget(o, { x: i * 4, z: 0, level: 0 }, 0); });
const base = { ...avatarLook('3542'), ...defaultFaceLook(), style: 0, sleeves: 0, cut: 0, legs: 0, gender: 0, height: 180, facial: 0, hat: 0, bodyBuild: 4, top: 0x2f6db5, pants: 0x2c3140, shoes: 0xe8e8e8, skin: 0xe0ae8a };
const looks = { plain: base, heavy: { ...base, bodyBuild: 8 }, dress: { ...base, gender: 1, style: 1, height: 168, legs: 4, top: 0xb5372f, pants: 0xb5372f }, coat: { ...base, cut: 4, outer: 2, sleeves: 1 }, child: { ...base, height: 120, legs: 1 } };
window.run = async () => {
  const views = []; for (const [n, l] of Object.entries(looks)) for (const k of [0, 1, 2]) views.push([n, l, k]);
  const c = document.createElement('canvas'); c.width = 420 * 5; c.height = 3 * 640; const g2 = c.getContext('2d'); g2.font = '18px sans-serif';
  for (const on of [false, true]) { PEOPLE.on = on; const rest = new Rest(camera); let code = '';
    const ghosts = new Ghosts({ scene, camera, url: '', name: () => 'Kropp3542', active: () => true, ground: () => 0, mirrored: () => false, state: () => ({ p: [0, 0, 0], r: 0, look: [0, 0], c: false, h: '', hi: '', ...restState(rest, code, 'x') }) });
    for (const [i, [n, l, k]] of views.entries()) { ghosts.setMyLook(l); code = ghosts.avatarCode; rest.scale = avatarBody(l).scale; await (on && ghosts.selfGhost().avatar.human.ensure());
      const t = targets[k], spot = t.spots[k === 1 ? 3 : 0]; rest.end(); camera.position.set(k * 4, 1.62, -2); camera.rotation.set(0, 0, 0); rest.begin(t, spot, { x: 0, y: 0, z: -2, yaw: 0 }); rest.update(REST.move);
      camera.rotation.y = spot.yaw; camera.rotation.x = k === 2 ? .15 : -.85; rest.clampLook(camera); for (let f = 0; f < 12; f++) { ghosts.update(1 / 60); ghosts.showRestBody(rest); } scene.updateMatrixWorld(true); R.render(scene, camera); R.render(scene, camera);
      const x = (i / 3 | 0) * 420, y = k * 640 + (on ? 332 : 24); g2.drawImage(R.domElement, x, y); g2.fillStyle = '#fff'; g2.fillText(n + ' ' + ['armchair', 'chaise', 'bed'][k], x + 6, k * 640 + 18); ghosts.showSelf(false); } ghosts.myGhost.dispose(); }
  return c.toDataURL('image/jpeg', .88).split(',')[1]; }; window.ready = true;
</script>`;

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await launch(), errors = [];
  try {
    for (const tier of parts.split(',')) {
      if (tier === 'rest') {
        const page = await browser.newPage(); page.on('pageerror', (e) => { errors.push(e.message); console.log('page error', e.message); }); page.on('console', (m) => /WebGLProgram|kunde inte/i.test(m.text()) && errors.push(m.text().slice(0, 900)));
        await page.route('**/rest3542.html', (r) => r.fulfill({ contentType: 'text/html', body: restPage })); await page.goto(origin + '/rest3542.html'); await page.waitForFunction(() => window.ready, null, { timeout: 60000 });
        fs.writeFileSync(path.join(out, 'rest.jpg'), Buffer.from(await page.evaluate(() => run()), 'base64')); await page.close(); continue;
      }
      if (tier === 'arms') {
        for (const phone of [false, true]) {
          const page = await browser.newPage({ viewport: { width: 1280, height: 720 } }); page.on('pageerror', (e) => { errors.push(e.message); console.log('page error', e.message); }); page.on('console', (m) => /shader|kunde inte/i.test(m.text()) && errors.push(m.text().slice(0, 900)));
          await page.goto(origin + '/tools/verify-avatar-head.html' + (phone ? '?lowmem' : '')); await page.waitForFunction(() => window.__ready, null, { timeout: 120000 });
          const { cost, image } = await page.evaluate(arms, [phone]); fs.writeFileSync(path.join(out, `arms-${phone ? 'phone' : 'desktop'}.jpg`), Buffer.from(image, 'base64')); for (const row of cost) console.log(row.join(' ')); await page.close();
        }
        continue;
      }
      const phone = tier === 'phone', sheets = [];
      for (const on of [false, true]) {
        const ctx = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } : { viewport: { width: 640, height: 460 }, reducedMotion: 'reduce' });
        await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
        await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
        const page = await ctx.newPage(); page.on('console', (m) => /^view /.test(m.text()) && console.log(tier, on, m.text())); page.on('pageerror', (e) => { errors.push(e.message); console.log('page error', e.message); }); page.on('console', (m) => /THREE.WebGLProgram|kunde inte/.test(m.text()) && errors.push(m.text().slice(0, 900)));
        await page.goto(`${origin}/index.html?shot&test&time=13&month=6&day=15&freeze&weather=clear&quality=1${phone ? '&lowmem&phone' : ''}${on ? '' : '&figur=lokal'}`, { waitUntil: 'domcontentloaded' });
        await page.waitForFunction(() => window.__app?.player && window.__app.ghosts && document.getElementById('overlay')?.hidden !== false, null, { timeout: 240000, polling: 500 });
        await page.waitForTimeout(3000);
        const rows = await page.evaluate(views, on); sheets.push(rows);
        for (const [name, { image, ...n }] of Object.entries(rows)) { console.log(tier, on ? 'foundry' : 'local', name, JSON.stringify(n)); assert.equal(n.person, on); }
        await ctx.close();
      }
      const page = await browser.newPage(); // one sheet: before above after
      const image = await page.evaluate(async (sheets) => {
        const names = Object.keys(sheets[0]), per = 7, w = 300, load = (d) => new Promise((r) => { const i = new Image(); i.onload = () => r(i); i.src = 'data:image/jpeg;base64,' + d; });
        const first = await load(sheets[0][names[0]].image), h = Math.round(w * first.height / first.width), c = document.createElement('canvas'); c.width = w * per; c.height = (2 * h + 24) * Math.ceil(names.length / per); const g = c.getContext('2d'); g.font = '16px sans-serif';
        for (const [i, n] of names.entries()) for (const [k, s] of sheets.entries()) { const y = Math.floor(i / per) * (2 * h + 24); g.fillStyle = '#fff'; g.fillText(n, (i % per) * w + 6, y + 17); g.drawImage(await load(s[n].image), (i % per) * w, y + 24 + k * h, w, h); }
        return c.toDataURL('image/jpeg', .88).split(',')[1];
      }, sheets);
      fs.writeFileSync(path.join(out, `own-body-${tier}.jpg`), Buffer.from(image, 'base64')); await page.close();
    }
    assert.deepEqual(errors, []); console.log('OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
