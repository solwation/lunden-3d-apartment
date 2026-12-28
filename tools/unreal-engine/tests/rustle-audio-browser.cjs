// #2830: render the web's own rustle (src/audio.js sfx.rustle, as sitting, lying and getting up play it) offline in Chromium, dry
// (no room send) and without the master gain, as raw mono float32 files for tests/rustle-audio-compare.py.
//   tools/browsertest.sh node tools/unreal-engine/tests/rustle-audio-browser.cjs <base URL> <out dir>
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

async function main() {
  const [base, out] = process.argv.slice(2);
  if (!out) throw new Error('Usage: rustle-audio-browser.cjs <base URL> <out dir>');
  await fs.mkdir(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/rustle-audio-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/rustle-audio-test');
    const rendered = await page.evaluate(async () => {
      const { AUDIO_MASTER_GAIN } = await import('/src/config.js');
      // out(null, 0.8): the dry voice without the panner (the distance is Unreal's attenuation)
      const rate = 48000, cases = { rustle: (s) => s.rustle(null) };
      const res = {};
      let n = 0, seed = 2830;
      for (const [name, play] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, Math.ceil(rate * 1.0), rate);
        offline.createConvolver = () => { throw Error('dry'); };
        const context = window.AudioContext, random = Math.random;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?rustle=' + (++n));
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
