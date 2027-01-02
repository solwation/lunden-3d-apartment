// #3588. node tools/nestvoice3588browser.cjs ORIGIN
const assert = require('node:assert/strict'), path = require('node:path');
const kit = require('./testkit.cjs');
const app = `import * as THREE from 'three';
import { Nests } from '/src/nest.js';
import { initAudio, toggleMuted } from '/src/audio.js';
const sp = { pos: () => new THREE.Vector3(1, 1, 0), talking: true };
const room = new Nests([{nest: sp}], { camera: new THREE.PerspectiveCamera(), day: { hour: 17.25 }, weather: { rain: 1, kind: 'snow' } });
const starts = [], start = AudioBufferSourceNode.prototype.start;
AudioBufferSourceNode.prototype.start = function (...args) { starts.push(this.buffer.duration); return start.apply(this, args); };
window.addEventListener('click', initAudio);
Object.assign(window, { sp, room, starts, toggleMuted, ready: true });`;

(async () => {
  const browser = await kit.launch();
  try {
    const page = await browser.newPage(), requests = [], errors = [];
    page.setDefaultTimeout(90000);
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.url().endsWith('.mp3')) requests.push(r.url().split('/').pop()); });
    await page.route('https://cdn.jsdelivr.net/npm/three@*/**', r => r.fulfill({
      path: path.join(__dirname, '../node_modules/three', new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1])
    }));
    await page.route('**/src/bootstrap.js*', r => r.fulfill({ contentType: 'text/javascript', body: app }));
    await page.goto(process.argv[2] + '/');
    await page.waitForFunction(() => window.ready);
    await page.mouse.click(10, 10);
    assert.deepEqual(requests, []);
    const speak = key => page.evaluate(k => {
      sp.answer = room.answers(sp).find(a => a.key === k);
      room.speak(sp, sp.answer.text);
    }, key);
    await speak('time');
    await page.waitForFunction(() => room.spoken.length === 1);
    assert.deepEqual(requests.sort(), ['hour-17.mp3', 'minute-15.mp3']);
    await speak('weather');
    await page.waitForFunction(() => room.spoken.length === 2);
    assert.deepEqual(requests.slice(2).sort(), ['weather-1-0.mp3', 'weather-1-1.mp3']);
    assert.equal(await page.evaluate(() => starts.length), 2);
    await speak('joke-wall');
    await page.waitForFunction(() => starts.length === 3);
    await page.evaluate(() => { room.hush(); toggleMuted(); });
    await speak('joke-lemon');
    assert.equal(requests.length, 5);
    assert.deepEqual(errors, []);
    console.log(await page.evaluate(() => ({ starts, spoken: room.spoken, stopped: !room.recording })));
    assert.ok(await page.evaluate(() => !room.recording && room.spoken.length === 2));
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
