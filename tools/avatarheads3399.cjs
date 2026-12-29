// Fixed front/profile pair for each Unreal portrait in #3399.
const fs = require('node:fs');
const kit = require('./testkit.cjs');
const codes = require('./unreal-engine/avatar-portrait-codes.json');
const [, , origin, out] = process.argv;
fs.mkdirSync(out, { recursive: true });

(async () => {
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin + '/tools/verify-avatar-head.html');
    await page.waitForFunction(() => window.__ready, null, {timeout: 120000});
    const frames = await page.evaluate(async codes => {
      const {decodeAvatarLook, encodeAvatarWireLook} = await import('/src/config.js');
      H.renderer.setSize(360, 360);
      const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d');
      canvas.width = 3 * 360;
      canvas.height = 2 * 360;
      const frames = {};
      for (const view of ['front', 'profile']) {
        for (const [i, code] of codes.entries()) {
          const look = decodeAvatarLook(code, 'portrait');
          if (encodeAvatarWireLook(look) !== code) throw Error(code);
          H.setLooks([look]);
          const avatar = H.avatars[0];
          await avatar.ensurePortrait();
          if (!avatar.portrait) throw Error('Missing portrait ' + code);
          H.draw(view, false, .36);
          ctx.drawImage(H.renderer.domElement, i % 3 * 360, Math.floor(i / 3) * 360);
        }
        frames[view] = canvas.toDataURL().split(',')[1];
      }
      return frames;
    }, codes);
    if (errors.length) throw Error(errors.join('\n'));
    for (const [view, image] of Object.entries(frames)) {
      fs.writeFileSync(out + '/web-' + view + '.png', Buffer.from(image, 'base64'));
    }
    console.log('PASS', codes);
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
