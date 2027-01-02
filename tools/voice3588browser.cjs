// #3588. node tools/voice3588browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const kit = require('./testkit.cjs');
const [origin, out] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import * as C from '/src/config.js'; import { Greetings } from '/src/greet.js';
import { toggleMuted } from '/src/audio.js'; import { Avatar } from '/src/avatar.js'; import * as U from '/src/customizer.js';
let look = { ...C.avatarLook('3588'), style: 1, hairLength: 4, height: 175 }; const def = { ...look };
U.setupAvatarCustomizer({ getName: () => innerWidth + innerHeight < 900 ? 'Olof' : 'Liv' /* the longest reset text on the smallest screens */, getLook: () => look, setLook: (l) => { look = { ...l }; }, getDefaultLook: () => def });
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate']) document.getElementById(id)?.remove();
Object.assign(window, { C, Greetings, toggleMuted, Avatar, look: () => look, U: { ...U, isChild: C.isChildLook }, ready: true });`;

(async () => {
  if (out) fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), errors = [];
  const open = async (name, options) => {
    const ctx = await browser.newContext({ reducedMotion: 'reduce', ...options }), page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
    page.setDefaultTimeout(180000);
    const clips = []; page.on('request', r => { if (r.url().endsWith('.mp3')) clips.push(r.url().split('/').pop()); });
    await page.addInitScript(() => { const start = AudioBufferSourceNode.prototype.start; window.started = [];
      AudioBufferSourceNode.prototype.start = function (...args) { started.push(this.buffer?.duration); return start.apply(this, args); }; });
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: app }));
    await page.route('**/src/avatarpreview.js*', async (r) => { const response = await r.fetch(); await r.fulfill({ response, body: (await response.text()).replace('this.canvas = canvas;', 'this.canvas = canvas; window.__preview = this;') }); });
    await page.goto(origin + '/'); await page.waitForFunction(() => window.ready);
    await page.evaluate(() => U.openAvatarCustomizer());
    await page.locator('#avatar-tab-voice').click();
    await page.waitForFunction(() => window.__preview?.avatar?.human?.person);
    assert.deepEqual(clips, []);
    const select = page.locator('#avatar-voice'), listen = page.locator('#voice-listen');
    await select.selectOption('sv-m5');
    const pitch = page.locator('#voice-pitch-number');
    await pitch.fill('-3'); await pitch.press('Enter');
    assert.equal(await page.locator('#voice-pitch').inputValue(), '-3');
    await page.locator('#voice-room').press('ArrowRight');
    assert.equal(await page.locator('#voice-room-number').inputValue(), '10');
    assert.deepEqual(clips, []);
    await listen.click();
    await page.waitForFunction(() => started.length || document.querySelector('.voice-status').textContent);
    assert.deepEqual(clips, ['sv-m5-hi.mp3']);
    assert.ok(await page.evaluate(() => started[0] > .1), await page.locator('.voice-status').textContent);
    await page.waitForFunction(() => document.getElementById('voice-listen').textContent === 'Provlyssna');
    const clipped = await page.evaluate(() => [...document.querySelectorAll('.customizer-tabs button, .voice-buttons button, #avatar-panel-voice')]
      .filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.id));
    console.log(name, clips, await page.evaluate(() => started), 'clipped', clipped);
    if (out) await page.screenshot({path: path.join(out, name + '.png')});
    assert.deepEqual(clipped, []);
    await page.locator('#voice-reset').click();
    assert.equal(await select.inputValue(), '');
    assert.equal(await pitch.inputValue(), '0');
    await page.locator('#avatar-undo-btn').click();
    assert.equal(await select.inputValue(), 'sv-m5');
    assert.equal(await pitch.inputValue(), '-3');
    await page.evaluate(() => { U.closeAvatarCustomizer(); U.openAvatarCustomizer(); });
    await page.locator('#avatar-tab-voice').click();
    assert.equal(await select.inputValue(), 'sv-m5');
    assert.equal(await page.locator('#voice-room-number').inputValue(), '10');
    const heard = await page.evaluate(async () => {
      U.closeAvatarCustomizer();
      // The room sends only the compact wire look. The second player gets the very same recording.
      const wire = C.splitAvatarCode(C.encodeAvatarWireLook(look()));
      const other = Object.create(Avatar.prototype);
      other.look = C.decodeAvatarLook(C.joinAvatarCode(wire), 'other');
      const room = new Greetings(null, document.createElement('div'));
      const head = { x: 1, y: 1.6, z: -2 }, speech = { name: 'Kim', take: 'cheers', voice: 1, pitch: 1, rate: 1 };
      room.say({ head, s: 1 }, 'Skål, Liv!', speech, 3, other);
      const turn = room.bubbles[0].turn;
      let max = 0;
      const timer = setInterval(() => { max = Math.max(max, other.mouthTarget(performance.now() / 1000)); }, 12);
      const reason = await turn.ended;
      clearInterval(timer);
      const hurt = room.ouch(other, 'Kim', head);
      const again = room.ouch(other, 'Kim', head);
      const ouch = await other.speech?.turn?.ended;
      const seasonal = new Greetings(null, document.createElement('div')), wishes = [];
      seasonal.read = text => wishes.push(text);
      for (const wish of C.TOAST.newYear) seasonal.speak(wish, speech, other, head);
      if (JSON.stringify(wishes) !== JSON.stringify(C.TOAST.newYear)) throw Error('New Year greeting lost');
      toggleMuted();
      room.say({ head, s: 1 }, 'Hej Liv!', { ...speech, take: 'hi' }, 3, other);
      return { reason, max, hurt, again, ouch, bubble: room.bubbles[1].el.textContent, muted: !room.bubbles[1].turn };
    });
    console.log(name, heard);
    assert.equal(heard.reason, 'ended');
    assert.ok(heard.max > 0);
    assert.ok(heard.hurt && heard.again);
    assert.equal(heard.ouch, 'ended');
    assert.equal(heard.bubble, 'Hej Liv!');
    assert.ok(heard.muted);
    assert.deepEqual(clips, ['sv-m5-hi.mp3', 'sv-m5-cheers.mp3', 'sv-m5-ouch.mp3']);
    await ctx.close();
  };
  try {
    await open('dator', { viewport: { width: 1280, height: 800 } });
    await open('telefon', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    assert.deepEqual(errors, []);
  } finally { console.log(errors); await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
