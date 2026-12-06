// #2719: render the web's own landing sounds (src/audio.js sfx.landing(k) and sfx.ouch) offline in Chromium, dry
// (no room send) and without the master gain, as raw mono float32 files for tests/landing-audio-compare.py.
//   tools/browsertest.sh node tools/unreal-engine/tests/landing-audio-browser.cjs <base URL> <out dir>
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

async function main() {
  const [base, out] = process.argv.slice(2);
  if (!out) throw new Error('Usage: landing-audio-browser.cjs <base URL> <out dir>');
  await fs.mkdir(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/landing-audio-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/landing-audio-test');
    const rendered = await page.evaluate(async () => {
      const { AUDIO_MASTER_GAIN } = await import('/src/config.js');
      const rate = 48000, cases = { ouch: (s) => s.ouch() };
      for (const k of [0, 0.1, 0.2, 0.3, 0.4, 0.5, 1]) cases['landing' + String(Math.round(k * 100)).padStart(3, '0')] = (s) => s.landing(k);
      const res = {};
      let n = 0, seed = 2719;
      for (const [name, play] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, Math.ceil(rate * 1.0), rate);
        offline.createConvolver = () => { throw Error('dry'); };
        const context = window.AudioContext, random = Math.random;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?landing=' + (++n));
          audio.initAudio();
          play(audio.sfx);
          const buffer = await offline.startRendering();
          const left = buffer.getChannelData(0);
          res[name] = Array.from(left, (v) => v / AUDIO_MASTER_GAIN);
        } finally {
          window.AudioContext = context;
          Math.random = random;
        }
      }
      return res;
    });
    for (const [name, samples] of Object.entries(rendered)) {
      await fs.writeFile(path.join(out, `web_${name}.f32`), Buffer.from(new Float32Array(samples).buffer));
      console.log(name, samples.length);
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
