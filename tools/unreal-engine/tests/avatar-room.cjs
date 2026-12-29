// #3417: use the same split codes as the launcher and PIE. Render Ghosts'
// received looks with the same production avatar, rig and framing as #3399.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const kit = require('../../testkit.cjs');
const cases = require('../wire/avatar-room.json');
const [, , origin, out, mode] = process.argv;
const before = mode === '--before';
fs.mkdirSync(out, { recursive: true });

(async () => {
  const {cleanState} = await import('../../../cloudflare/players.js');
  const {splitAvatarCode} = await import('../../../src/config.js');
  const frames = cases.map(({name,code,av,ax}) => {
    const appearance = before ? splitAvatarCode(code) : {av,ax};
    const msg = JSON.stringify({p:[0,0,0], r:0, ...appearance});
    const state = cleanState(msg);
    assert.equal(state.av + (state.ax || ''), appearance.av + appearance.ax);
    return {...state, n:name};
  });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin + '/tools/verify-avatar-head.html');
    await page.waitForFunction(() => window.__ready, null, {timeout: 30000});
    const rows = await page.evaluate(async frames => {
      const {Ghosts} = await import('/src/ghosts.js');
      const {avatarBuildStep, avatarHeightCm, encodeAvatarLook} = await import('/src/config.js');
      const {skinDetail} = await import('/src/avatarheadskin.js');
      const ghosts = new Ghosts({scene:new H.T.Scene(), camera:H.camera, url:''});
      const ids = ['97942386', '52c9a50a'];
      H.renderer.setSize(720, 360);
      const rows = [];
      for (const frame of frames) {
        const looks = [];
        for (const i of ids) {
          ghosts.reset();
          const peer = {...frame, i};
          // Welcome snapshot versus the first state after a join.
          ghosts.message(JSON.stringify({t:'w', i:'receiver', ps:i === ids[0] ? [peer] : [{i,n:frame.n}]}));
          if (i === ids[1]) ghosts.message(JSON.stringify({t:'s',...peer}));
          looks.push(ghosts.others.get(i).avatar.look);
        }
        H.setLooks(looks);
        await Promise.all(H.avatars.map(a => a.ensurePortrait()));
        if (H.avatars.some(a => !a.portrait)) throw Error('Missing portrait');
        H.draw('front',false,.36);
        rows.push({name:frame.n, av:frame.av, ax:frame.ax, ids, looks:looks.map(l => ({
          code:encodeAvatarLook(l), step:avatarBuildStep(l), tall:l.tall, cm:avatarHeightCm(l), skin:skinDetail(l)})),
          image:H.renderer.domElement.toDataURL().split(',')[1]});
      }
      return rows;
    }, frames);
    assert.deepEqual(errors, []);
    rows.forEach((row,i) => {
      fs.writeFileSync(out + '/portrait-' + i + '.png', Buffer.from(row.image, 'base64'));
      delete row.image;
    });
    fs.writeFileSync(out + '/web.json', JSON.stringify(rows,null,2)+'\n');
    if (before) assert.notDeepEqual(rows[0].looks[0], rows[0].looks[1]);
    else rows.forEach(({looks}, i) => {
      const {step,cm,code,skin} = cases[i];
      assert.deepEqual(looks[0], looks[1]);
      assert.equal(looks[0].step, step);
      assert.equal(looks[0].cm, cm);
      for (const k in skin) assert.ok(Math.abs(looks[0].skin[k] - skin[k]) < 1e-6);
      assert.equal(looks[0].code, code.length === 7 ? code + '00' : code);
    });
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
