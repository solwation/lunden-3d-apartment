// #3565: each hat on Olof's own head, at an angle from the front, from the side and from behind.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/olofhat3565browser.cjs http://localhost:8137 OUT.jpg [phone] [more]   (more: the hats of the extras, and the smallest and largest cap)
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out, ...flags] = process.argv.slice(2), phone = flags.includes('phone');
async function sheet(more) {
  const { T, Avatar, renderer: R, scene, camera } = H, { PEOPLE } = await import('/src/avatarhuman.js'), { seasonalOlofLook } = await import('/src/olof.js');
  H.setLooks([]); PEOPLE.on = true;
  const w = 300, h = 330, turns = [.6, -1.4, Math.PI * .8], E = (await import('/src/avatarextras.js')).EXTRAS, pick = (key, value) => E.find((e) => e.key === key).values.indexOf(value),
    extra = (o) => ({ extras: Object.fromEntries(Object.entries(o).map(([k, v]) => [k, pick(k, v)])) }),
    hats = more ? [extra({ hat: 'felt' }), extra({ hat: 'tuft' }), extra({ hat: 'party', hatColour: 'blue', partyPattern: 'stars' }), extra({ hat: 'foil' }), extra({ hat: 'santa', hatColour: 'red' }), { hat: 1, ...extra({ hatSize: .85 }) }, { hat: 1, ...extra({ hatSize: 1.15 }) }] : [0, 1, 2, 3, 4].map((hat) => ({ hat })), canvas = document.createElement('canvas'); canvas.width = w * hats.length; canvas.height = h * turns.length;
  const g = canvas.getContext('2d'), at = new T.Vector3(), info = []; R.setPixelRatio(1); R.setSize(w, h);
  for (const [column, hat] of hats.entries()) {
    const a = new Avatar({ ...seasonalOlofLook(6), olofPortrait: true, ...hat }, undefined, { closeUp: !/lowmem/.test(location.search) }); a.noIdle = true; scene.add(a.object);
    for (let i = 0; i < 20; i++) a.update(1 / 30, { motionFrame: [0, 0, 0] });
    await a.ensurePortrait(); a.human?.sync();
    const q = a.human.head.face.geometry; info.push({ hat: a.human.recipe.hat?.hat ?? 'none', own: !!a.human.head.worn.hat });
    for (const [row, turn] of turns.entries()) {
      a.object.rotation.y = turn; a.object.updateMatrixWorld(true); a.bones.head.getWorldPosition(at); at.y += .09;
      Object.assign(camera, { left: -.17, right: .17, top: .187, bottom: -.187 }); camera.updateProjectionMatrix(); camera.position.set(at.x, at.y + .15, at.z + 3); camera.lookAt(at);
      R.render(scene, camera); g.drawImage(R.domElement, column * w, row * h);
    }
    a.object.removeFromParent(); if (column) a.dispose();
  }
  return { info, image: canvas.toDataURL('image/jpeg', .92).split(',')[1] };
}
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => /shader|WebGLProgram|kunde inte/i.test(m.text()) && (console.log(m.text().slice(0, 600)), errors.push(m.text().slice(0, 600))));
    await page.goto(`${origin}/tools/verify-avatar-head.html${phone ? '?lowmem' : ''}`); await page.waitForFunction(() => window.__ready, null, { timeout: 90000 });
    const { info, image } = await page.evaluate(sheet, flags.includes('more')); fs.writeFileSync(out, Buffer.from(image, 'base64')); console.log(JSON.stringify(info)); for (const { hat, own } of info) if (own !== (hat !== 'none')) errors.push(`${hat} is not fitted on his own head`);
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
