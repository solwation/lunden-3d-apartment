// #2345: render the web's own sfx.birdCall (src/audio.js) for every baked phrase of audio-params.json birdSong.variants
// offline in Chromium, dry and without the master gain, as raw mono float32 files for tests/bird-song-compare.py.
//   tools/browsertest.sh node tools/unreal-engine/tests/bird-song-browser.cjs <base URL> <out dir> [--calls]
// --calls: the gulls' and corvids' calls instead (audio-params.json birdCalls: `kinds`, each at its own `levels` entry).
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

async function main() {
  const [base, out] = process.argv.slice(2);
  if (!out) throw new Error('Usage: bird-song-browser.cjs <base URL> <out dir> [--calls]');
  const P = JSON.parse(await fs.readFile(path.join(__dirname, '../audio-params.json')));
  const B = process.argv.includes('--calls')
    ? { species: P.birdCalls.kinds, variants: P.birdCalls.variants, levels: P.birdCalls.levels }
    : { ...P.birdSong, levels: P.birdSong.species.map(() => P.birdSong.level) };
  await fs.mkdir(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/bird-song-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/bird-song-test');
    const rendered = await page.evaluate(async (B) => {
      const { AUDIO_MASTER_GAIN } = await import('/src/config.js');
      const rate = 48000, res = {};
      let n = 0;
      for (const [s, species] of B.species.entries()) for (const [k, call] of B.variants[s].entries()) {
        const offline = new OfflineAudioContext(2, Math.ceil(rate * (call.dur + 0.3)), rate);
        offline.createConvolver = () => { throw Error('dry'); }; // no room send
        const context = window.AudioContext;
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?bird=' + (++n));
          audio.initAudio();
          if (!audio.sfx.birdCall(call, null, B.levels[s])) throw Error('birdCall refused ' + species + k);
          const buffer = await offline.startRendering(), left = buffer.getChannelData(0), mono = new Float32Array(left.length);
          for (let i = 0; i < left.length; i++) mono[i] = left[i] / AUDIO_MASTER_GAIN;
          res[`${species}_${k}`] = Array.from(mono);
        } finally {
          window.AudioContext = context;
        }
      }
      return res;
    }, B);
    for (const [name, samples] of Object.entries(rendered)) {
      await fs.writeFile(path.join(out, `web_${name}.f32`), Buffer.from(new Float32Array(samples).buffer));
      console.log(name, samples.length, 'samples');
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
