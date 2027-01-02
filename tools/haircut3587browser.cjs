// #3587: every hairstyle on the players' figure, from the front, at an angle and from the side.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/haircut3587browser.cjs http://localhost:8137 OUT.jpg [phone] [man]
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out, ...flags] = process.argv.slice(2), phone = flags.includes('phone');
async function sheet(man) {
  const { T, Avatar, renderer: R, scene, camera } = H, { PEOPLE } = await import('/src/avatarhuman.js'), C = await import('/src/config.js');
  H.setLooks([]); PEOPLE.on = true;
  const w = 200, h = 250, turns = [0, .7, Math.PI / 2], info = [];
  const cuts = C.AVATAR_HAIRCUTS.flatMap((list, style) => list.map(([name], haircut) => ({ name, style, ...haircut && { haircut } }))).filter(({ name }) => name !== 'none');
  const canvas = Object.assign(document.createElement('canvas'), { width: w * 3 * 4, height: h * Math.ceil(cuts.length / 4) }), g = canvas.getContext('2d'), at = new T.Vector3();
  R.setPixelRatio(1); R.setSize(w, h);
  for (const [i, { name, ...cut }] of cuts.entries()) {
    const a = new Avatar({ ...C.avatarLook('3587'), gender: man ? 0 : 1, height: man ? 182 : 168, hair: C.HAIR[2], ...cut, extras: undefined }, undefined, { closeUp: !/lowmem/.test(location.search) }); a.noIdle = true; scene.add(a.object);
    for (let k = 0; k < 20; k++) a.update(1 / 30, { motionFrame: [0, 0, 0] });
    await a.ensurePortrait(); a.human?.sync();
    info.push([name, a.human?.recipe.options.hair]);
    for (const [k, turn] of turns.entries()) {
      a.object.rotation.y = turn; a.object.updateMatrixWorld(true); a.bones.head.getWorldPosition(at); at.y += .02;
      Object.assign(camera, { left: -.2, right: .2, top: .25, bottom: -.25 }); camera.updateProjectionMatrix(); camera.position.set(at.x, at.y + .1, at.z + 3); camera.lookAt(at);
      R.render(scene, camera); g.drawImage(R.domElement, (i % 4 * 3 + k) * w, Math.floor(i / 4) * h);
    }
    a.object.removeFromParent(); a.dispose();
  }
  return { info, image: canvas.toDataURL('image/jpeg', .9).split(',')[1] };
}
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => /shader|WebGLProgram|kunde inte/i.test(m.text()) && errors.push(m.text().slice(0, 300)));
    await page.goto(`${origin}/tools/verify-avatar-head.html${phone ? '?lowmem' : ''}`); await page.waitForFunction(() => window.__ready, null, { timeout: 90000 });
    const { info, image } = await page.evaluate(sheet, flags.includes('man')); fs.writeFileSync(out, Buffer.from(image, 'base64'));
    for (const [name, worn] of info) if (worn !== name) errors.push(`${name} is drawn as ${worn}`);
    if (info.length !== 21) errors.push(`${info.length} hairstyles`);
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK haircut3587browser'); process.exitCode = errors.length ? 1 : 0;
})();
