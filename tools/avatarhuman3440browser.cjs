// #3440: the shared person beside the local figure, in the game's own poses, and its cost. Serve the checkout with three@0.170.0 in node_modules:
//   tools/browsertest.sh node tools/avatarhuman3440browser.cjs http://127.0.0.1:8540 OUT
const { launch } = require('./testkit.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [origin, out, only = '', tiers = 'desktop,phone'] = process.argv.slice(2); // `only`: a few poses, comma-separated

async function sheet([phone, only]) {
  const { T, Avatar, renderer: R, scene, camera } = H;
  const { PEOPLE } = await import('/src/avatarhuman.js');
  const { avatarLook, defaultFaceLook } = await import('/src/config.js');
  const { poseOlof, seatedPose } = await import('/src/olof.js');
  H.setLooks([]);
  const base = (o) => ({ ...avatarLook('x'), ...defaultFaceLook(), height: 178, bodyBuild: 4, facial: 0, legs: 0, cut: 0, sleeves: 0, style: 0, gender: 0, skin: 0xe0ae8a, hair: 0x4a3320, top: 0x2f6db5, pants: 0x2c3140, shoes: 0xe8e8e8, ...o });
  const man = base({}), woman = base({ gender: 1, style: 1, height: 167, legs: 4, top: 0xb5372f, glasses: 1, necklace: 2, pattern: 1 }), jacket = base({ cut: 3, outer: 1, sleeves: 1, facial: 3, bodyBuild: 7, height: 190 }), child = base({ height: 122, style: 1, haircut: 8, top: 0xe0a82e });
  const still = { motionFrame: [0, 0, 0] }, hold = { at: [-.13, 1.16, .33], pole: [-.9, -.5, -.3] };
  const run = (a, n, o) => { for (let i = 0; i < n; i++) a.update(1 / 30, typeof o === 'function' ? o(i) : o); };
  const walk = (v) => (i) => ({ speed: v, groundSpeed: v, motionFrame: [0, i * v / 30, 0] });
  const worn = [{ hat: 1, cut: 2, legs: 1, neck: 8 }, { hat: 2, cut: 1, legs: 1, gender: 1, style: 1, height: 168 }, { style: 3, sleeves: 1, facial: 1 }, { hat: 4, sleeves: 1, pattern: 4, gender: 1, style: 1, height: 170, legs: 3, neck: 0 }, { height: 120, hat: 1, sleeves: 1, legs: 1, phones: 1 }, { height: 135, cut: 2, style: 3, shoeModel: 2 }, { cut: 4, outer: 2, sleeves: 1 }, { cut: 4, outer: 2, sleeves: 1, gender: 1, style: 1, hairLength: 8, height: 168, legs: 3 }, { sleeves: 1, hairLength: 0, haircut: 0 }, { gender: 1, style: 1, hairLength: 0, height: 166 }, { height: 125, cut: 4, outer: 2, sleeves: 1 }, { height: 130, style: 1, hairLength: 8, earrings: 1, necklace: 1 }];
  const late = [{ legs: 2, shoeModel: 1 }, { legs: 1, shoeModel: 1, socks: 3 }, { legs: 1, shoeModel: 3, socks: 1, gender: 1, style: 1, height: 168 }, { legs: 3, shoeModel: 2, socks: 2, gender: 1, style: 2, height: 168, lipstick: 2, eyeMakeup: 3, blush: 2, top: 0xe8e3d8 },
    { gender: 1, style: 4, height: 170, legs: 4, shoeModel: 3, lipstick: 1, eyeMakeup: 1, blush: 1, top: 0x6a8f6b }, { years: 16, height: 180, legs: 1, socks: 1 }, { years: 15, height: 168, style: 1, shoeModel: 1 },
    { facial: 2, extras: { beard: 2, top: 1, waistcoat: 1, sleeves: 0 } }, { extras: { top: 1, apron: 7 } }]; // v0.29.0
  let poses = [...worn.map((o) => ['worn', base(o), (a) => run(a, 30, still)]), ...late.map((o) => ['late', base(o), (a) => run(a, 30, still)]), ['stand', man, (a) => run(a, 30, still)], ['stand', woman, (a) => run(a, 30, still)], ['stand', jacket, (a) => run(a, 30, still)], ['stand', child, (a) => run(a, 30, still)],
    ['walk', man, (a) => run(a, 47, walk(1.4))], ['run', woman, (a) => run(a, 52, walk(4))],
    ['hold', man, (a) => { a.setGrip('R', 'cylinder'); run(a, 30, { ...still, hands: { R: hold } }); }],
    ['crouch', man, (a) => run(a, 40, { ...still, crouch: 1 })], ['sit', woman, (a) => { run(a, 9, still); poseOlof(a, seatedPose(.45 / a.object.scale.y)); }], ['sit', child, (a) => { run(a, 9, still); poseOlof(a, seatedPose(.45 / a.object.scale.y)); }],
    ['phone', man, (a) => { a.setPhone(1, .1); run(a, 30, { ...still, pitch: -.4, hands: { R: { at: [-.08, 1.22, .28], pole: [-.9, -.5, -.3] } } }); }], ['swim', man, (a) => run(a, 60, { swim: true, speed: 1 })], ['dance', woman, (a) => run(a, 50, { ...still, dance: 1 })], ['suit', man, (a) => { a.setSuit(true); run(a, 9, still); }]];
  if (only) poses = poses.filter(([name]) => only.split(',').includes(name));
  const w = only ? 240 : 200, h = 2 * w, canvas = document.createElement('canvas'); canvas.width = w * poses.length; canvas.height = h * 4;
  const g = canvas.getContext('2d'), cost = []; R.setPixelRatio(1); R.setSize(w, h);
  for (const on of [false, true]) for (const [i, [name, look, pose]] of poses.entries()) {
    PEOPLE.on = on;
    const a = new Avatar(look, undefined, { closeUp: on && !phone && (i < 2 || i > 11 && i < 15) }); a.noIdle = true; a.object.rotation.y = .45; scene.add(a.object);
    pose(a); await a.ensurePortrait(); a.human?.sync();
    for (const [row, [y, high]] of [[.87, 2.05], [null, .42]].entries()) {
      const at = a.bones.head.getWorldPosition(new T.Vector3()); if (y === null) at.y += .07 * a.object.scale.y; else at.set(at.x / 2, name === 'swim' ? at.y - .6 : y, at.z / 2);
      const wide = high * w / h; Object.assign(camera, { left: -wide / 2, right: wide / 2, top: high / 2, bottom: -high / 2 }); camera.updateProjectionMatrix(); camera.position.copy(at).add(new T.Vector3(0, .25, 3)); camera.lookAt(at);
      R.info.reset(); R.render(scene, camera); g.drawImage(R.domElement, i * w, (row * 2 + on) * h);
      if (!row) cost.push([on ? 'foundry' : 'local', name, R.info.render.calls, R.info.render.triangles, !!a.human?.person]);
    }
    a.object.removeFromParent(); a.dispose();
  }
  return { cost, image: canvas.toDataURL('image/jpeg', .9).split(',')[1] };
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await launch();
  try {
    for (const tier of tiers.split(',')) {
      const phone = tier === 'phone', errors = [];
      const page = await browser.newPage(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } : { viewport: { width: 1280, height: 720 } });
      page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => /shader|THREE|kunde inte/i.test(m.text()) && errors.push(m.text().slice(0, 900)));
      await page.goto(origin + '/tools/verify-avatar-head.html' + (phone ? '?lowmem' : ''));
      await page.waitForFunction(() => window.__ready, null, { timeout: 120000 });
      const { cost, image } = await page.evaluate(sheet, [phone, only]);
      fs.writeFileSync(`${out}/poses-${tier}.jpg`, Buffer.from(image, 'base64'));
      console.log(tier); for (const row of cost) console.log(row.join(' '));
      assert.deepEqual(errors, []);
      assert.ok(cost.every(([kind, name, , , person]) => person === (kind === 'foundry' && name !== 'suit')));
      await page.close();
    }
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
