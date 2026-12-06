// #2643: render the web's own coffee sounds (src/audio.js sfx.click, pour, scoop, brew) offline in Chromium, dry (no
// room send) and without the master gain, as raw mono float32 files for tests/coffee-audio-compare.py.
//   tools/browsertest.sh node tools/unreal-engine/tests/coffee-audio-browser.cjs <base URL> <Unreal result.json> <out dir>
// brew_pause follows the brew period Unreal recorded (result.json takes.brew_pause): sfx.brew(pos, brewSeconds) at the
// switch, stop() at the power cut and Moccamaster.mains(true)'s new sfx.brew(pos, brewSeconds - t) when the mains return,
// scheduled with OfflineAudioContext.suspend(). The sounds play at the listener (the panner's equal-power centre gives
// each channel cos(pi/4); it is divided out).
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

const DRAWS = 16;

async function main() {
  const [base, resultFile, out] = process.argv.slice(2);
  if (!out) throw new Error('Usage: coffee-audio-browser.cjs <base URL> <result.json> <out dir>');
  const unreal = JSON.parse(await fs.readFile(resultFile));
  const take = unreal.takes.brew_pause;
  const pause = { cut: take.cut - take.start, resume: take.resume - take.start, end: take.end - take.start, offset: take.offsetResume };
  await fs.mkdir(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/coffee-audio-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/coffee-audio-test');
    const rendered = await page.evaluate(async ({ pause, DRAWS }) => {
      const { AUDIO_MASTER_GAIN, MOCCAMASTER } = await import('/src/config.js');
      const rate = 48000, at = { x: 0, y: 0, z: 0 }, secs = MOCCAMASTER.brewSeconds;
      const cases = {
        click: [0.3, (s) => s.click(at)],
        pour: [1.6, (s) => s.pour(at, 1.2)],
        scoop: [0.8, (s) => s.scoop(at)],
        scoop_fill: [0.6, (s) => s.scoop(at, true)],
        brew: [secs + 0.5, (s) => s.brew(at, secs)],
        // the scoop's grains are ten random ticks: several draws give the spread the baked draw is judged against
        ...Object.fromEntries(Array.from({ length: DRAWS }, (_, k) => [
          [`scoop_draw${k}`, [0.8, (s) => s.scoop(at)]], [`scoop_fill_draw${k}`, [0.6, (s) => s.scoop(at, true)]]]).flat()),
        brew_pause: [pause.end, (s, offline) => {
          const q = 128 / rate, when = (t) => Math.ceil(t / q) * q;
          let voice = s.brew(at, secs);
          offline.suspend(when(pause.cut)).then(() => { voice.stop(); offline.resume(); });
          offline.suspend(when(pause.resume)).then(() => { voice = s.brew(at, Math.max(0.5, secs - pause.offset)); offline.resume(); });
        }],
      };
      const res = {};
      let n = 0, seed = 2643;
      for (const [name, [seconds, play]] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, Math.ceil(rate * seconds), rate);
        offline.createConvolver = () => { throw Error('dry'); }; // no room send (roomreverb.js needs a convolver)
        const context = window.AudioContext, random = Math.random;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?coffee=' + (++n));
          audio.initAudio();
          if (audio.roomReverb?.()) throw Error('the room send is still there');
          play(audio.sfx, offline);
          const buffer = await offline.startRendering();
          const left = buffer.getChannelData(0), right = buffer.getChannelData(1), scale = AUDIO_MASTER_GAIN * Math.SQRT1_2;
          let diff = 0;
          const mono = new Float32Array(left.length);
          for (let i = 0; i < left.length; i++) { mono[i] = left[i] / scale; diff = Math.max(diff, Math.abs(left[i] - right[i])); }
          res[name] = { samples: Array.from(mono), channelDifference: diff };
        } finally {
          window.AudioContext = context;
          Math.random = random;
        }
      }
      return { res, master: AUDIO_MASTER_GAIN, brewSeconds: secs };
    }, { pause, DRAWS });
    for (const [name, { samples, channelDifference }] of Object.entries(rendered.res)) {
      await fs.writeFile(path.join(out, `web_${name}.f32`), Buffer.from(new Float32Array(samples).buffer));
      console.log(name, samples.length, 'samples; |L-R| max', channelDifference);
    }
    await fs.writeFile(path.join(out, 'web-render.json'),
      JSON.stringify({ master: rendered.master, brewSeconds: rendered.brewSeconds, pause, draws: DRAWS }, null, 1) + '\n');
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
