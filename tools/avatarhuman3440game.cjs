// #3440: the shared person in the running game, before and after: another player in the living room and our own image in the hall mirror, on a
// computer and a phone-sized screen, and the real editor. Needs three@0.170.0 in node_modules.
//   BROWSERTEST_MEM=6G tools/browsertest.sh node tools/avatarhuman3440game.cjs http://127.0.0.1:8540 OUT [desktop,phone,editor]
const { launch } = require('./testkit.cjs');
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const [origin, out, parts = 'desktop,phone,editor'] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const editor = `import * as C from '/src/config.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3440'), ...C.defaultFaceLook(), style: 1, sleeves: 0, cut: 0, legs: 0, gender: 1, height: 170 }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => 'Liv', getLook: () => look, setLook: (l) => { look = { ...l }; }, getDefaultLook: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { look: () => look, U, ready: true });`;

async function views() {
  const a = __app, { player, camera, ghosts, renderer, scene, world } = a, C = await import('/src/config.js');
  renderer.setAnimationLoop(null);
  const mine = { ...C.avatarLook('3440'), ...C.defaultFaceLook(), style: 0, sleeves: 0, cut: 0, legs: 0, gender: 0, height: 180, facial: 0, hat: 0 }, theirs = { ...mine, gender: 1, style: 1, height: 168, legs: 3, top: C.TOPS[3] };
  ghosts.reset = () => {}; // there is no server here, and losing it would take the other player away
  ghosts.setMyLook(mine);
  const settle = async (n = 60) => { for (let i = 0; i < n; i++) { a.step(1 / 60); ghosts.update(1 / 60); if (!(i % 20)) await new Promise((r) => setTimeout(r)); } };
  const ready = async (av) => { await av.ensurePortrait(); await settle(20); return !!av.human?.person; };
  const draw = () => { renderer.info.reset(); renderer.render(scene, camera); return { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, image: renderer.domElement.toDataURL('image/jpeg', .9).split(',')[1] }; };
  a.testMode?.setFull(true);
  const result = {};
  { // another player, 1.9 m away
    const spots = []; for (let x = .5; x < world.size.x; x += .25) for (let z = .5; z < world.size.z; z += .25) if (world.roomAt(0, x, z) === 'Vardagsrum') spots.push([x, z]);
    const x = spots.reduce((s, p) => s + p[0], 0) / spots.length, z = spots.reduce((s, p) => s + p[1], 0) / spots.length, y = player.groundAt(x, z, 0);
    player.pos.set(x, y, z); ghosts.on = true; ghosts.capped = true;
    const g = ghosts.add('p3440', 'Spelare'); g.setAvatarLook(theirs); ghosts.light && (g.lightSt = {});
    const t0 = performance.now() - 3000; g.snaps.length = 0; for (const dt of [0, 100, 200]) g.push({ p: [x, y, z - 1.9], r: Math.PI - .35, look: [0, 0] }, t0 + dt);
    await settle(); camera.position.set(x, y + 1.35, z); camera.rotation.set(-.2, 0, 0, 'YXZ'); g.root.visible = true; if (g.tag) g.tag.visible = false;
    const person = await ready(g.avatar); camera.position.set(x, y + 1.35, z); camera.rotation.set(-.2, 0, 0, 'YXZ'); camera.updateMatrixWorld(); g.root.visible = true; if (g.tag) g.tag.visible = false;
    draw(); const shown = draw(); g.root.visible = false; const without = draw(); g.root.visible = true;
    result.player = { ...shown, person,  own: [shown.calls - without.calls, shown.triangles - without.triangles] }; g.root.visible = false;
  }
  { // our own image
    const T = { V: camera.position.constructor }, mirror = a.reflectors().find((m) => m.name === 'nissedal'); scene.updateMatrixWorld(true);
    const p = mirror.r.getWorldPosition(new T.V()), n = new T.V(0, 0, 1).transformDirection(mirror.r.matrixWorld), e = p.clone().addScaledVector(n, 1.35); e.y = 1.62;
    player.spawn(e.x, e.z, 0); player.pos.y = 0; player.eyeY = 1.62; await settle(30);
    camera.position.copy(e); camera.lookAt(p.x, 1.3, p.z); camera.updateMatrixWorld(); for (const m of a.reflectors()) m.r.hold = false;
    a.updateReflections(camera, 0, true, false); draw(); const g = ghosts.myGhost, person = g ? await ready(g.avatar) : null;
    camera.position.copy(e); camera.lookAt(p.x, 1.3, p.z); camera.updateMatrixWorld(); for (const m of a.reflectors()) m.r.hold = false; a.updateReflections(camera, 0, true, false); draw(); a.updateReflections(camera, 0, true, false);
    result.mirror = { ...draw(), person };
  }
  return result;
}

const failed = [];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await launch();
  try {
    for (const tier of parts.split(',')) for (const on of [false, true]) {
      const phone = tier === 'phone', tag = `${tier}-${on ? 'foundry' : 'local'}`;
      const ctx = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } : { viewport: { width: 1100, height: 760 }, reducedMotion: 'reduce' });
      await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
      await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      const page = await ctx.newPage(); let people = 0;
      page.on('request', (r) => { if (/foundry-people/.test(r.url())) people++; });
      page.on('requestfailed', (r) => console.log(tag, 'failed', r.url()));
      page.on('pageerror', (e) => failed.push(`${tag}: ${e.message}`)); page.on('console', (m) => /THREE.WebGLProgram|kunde inte/.test(m.text()) && failed.push(`${tag}: ${m.text().slice(0, 800)}`));
      const flag = on ? '&figur=foundry' : '';
      if (tier === 'editor') {
        await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: editor }));
        await page.route('**/src/avatarpreview.js*', async (r) => { const response = await r.fetch(); await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; window.__preview = this;') }); });
        await page.goto(origin + '/?x' + flag); await page.waitForFunction(() => window.ready);
        await page.evaluate(() => U.openAvatarCustomizer());
        const shown = async () => { await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))); await page.waitForFunction(() => window.__preview?.avatar && !__preview.avatar.headless(), null, { timeout: 90000 }); };
        await shown(); await page.screenshot({ type: 'jpeg', quality: 88, path: path.join(out, `${tag}.jpg`) });
        if (on) {
          const kind = () => page.evaluate(() => [!!__preview.avatar.human?.person, __preview.avatar.humanGaps ?? []]);
          assert.deepEqual(await kind(), [true, []]);
          await page.getByRole('tab', { name: 'Hår', exact: true }).click(); await page.getByRole('button', { name: 'Mössa', exact: true }).click(); await shown();
          assert.deepEqual(await kind(), [false, ['knitted cap']]); // the local figure, whole
          await page.getByRole('button', { name: 'Fläta', exact: true }).click(); await shown(); assert.deepEqual(await kind(), [true, []]);
          await page.getByRole('tab', { name: 'Kropp', exact: true }).click(); await page.getByRole('button', { name: 'Barn', exact: true }).click(); await shown(); assert.equal((await kind())[0], true);
          await page.screenshot({ type: 'jpeg', quality: 88, path: path.join(out, `${tag}-barn.jpg`) });
        }
      } else {
        await page.goto(`${origin}/index.html?shot&test&time=13&month=6&day=15&freeze&weather=clear&quality=${phone ? 1 : 2}${phone ? '&lowmem&phone' : ''}${flag}`, { waitUntil: 'domcontentloaded' });
        await page.waitForFunction(() => window.__app?.player && window.__app.ghosts && document.getElementById('overlay')?.hidden !== false, null, { timeout: 240000, polling: 500 });
        await page.waitForTimeout(3000);
        for (const [name, { image, ...numbers }] of Object.entries(await page.evaluate(views))) {
          fs.writeFileSync(path.join(out, `${tag}-${name}.jpg`), Buffer.from(image, 'base64'));
          console.log(tag, name, JSON.stringify(numbers)); assert.equal(numbers.person, on, `${tag} ${name}`);
        }
      }
      assert.equal(people > 0, on, 'the shared person is fetched only when it is used'); console.log('OK', tag);
      await ctx.close();
    }
    assert.deepEqual(failed, []);
  } finally { await browser.close(); }
})().catch((e) => { console.error(failed.join('\n'), e); process.exitCode = 1; });
