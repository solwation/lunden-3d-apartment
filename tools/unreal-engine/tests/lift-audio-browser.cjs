// #2598: render the web's own lift sounds (src/audio.js sfx.click, slide, liftChime, liftHum) offline in Chromium,
// dry (no room send) and without the master gain, as raw mono float32 files for tests/lift-audio-compare.py.
//   tools/browsertest.sh node tools/unreal-engine/tests/lift-audio-browser.cjs <base URL> <Unreal result.json> <out dir>
// The hum follows Hus A's ride up as Unreal recorded it (result.json houses.a.up.track: the car's V each frame): liftHum
// at departure, move(pos, 2|v|) on each frame, stop() on arrival, scheduled with OfflineAudioContext.suspend().
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

async function main() {
  const [base, resultFile, out] = process.argv.slice(2);
  if (!out) throw new Error('Usage: lift-audio-browser.cjs <base URL> <result.json> <out dir>');
  const track = JSON.parse(await fs.readFile(resultFile)).houses.a.up.track;
  const moving = track.filter((f) => f.at < 0);
  const t0 = moving[0].t, frames = moving.map((f) => ({ t: f.t - t0, speed: Math.abs(f.v) / 100 * 2 }));
  const arrive = track.find((f, i) => i > 0 && f.at >= 0 && track[i - 1].at < 0).t - t0;
  await fs.mkdir(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/lift-audio-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/lift-audio-test');
    const rendered = await page.evaluate(async ({ frames, arrive }) => {
      const { AUDIO_MASTER_GAIN } = await import('/src/config.js');
      const rate = 48000, cases = {
        click: [0.3, (s) => s.click()],
        door: [1.8, (s) => s.slide(null, { dur: 1.4 })],
        chime_up: [1.2, (s) => s.liftChime(null, 1, false)],
        chime_down: [1.2, (s) => s.liftChime(null, -1, false)],
        tick_up: [0.8, (s) => s.liftChime(null, 1, true)],
        tick_down: [0.8, (s) => s.liftChime(null, -1, true)],
        hum: [arrive + 1.2, null],
      };
      const res = {};
      let n = 0, seed = 2598;
      for (const [name, [seconds, play]] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, Math.ceil(rate * seconds), rate);
        offline.createConvolver = () => { throw Error('dry'); }; // no room send (roomreverb.js needs a convolver)
        const context = window.AudioContext, random = Math.random;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?lift=' + (++n));
          audio.initAudio();
          if (audio.roomReverb?.()) throw Error('the room send is still there');
          if (play) play(audio.sfx);
          else { // the hum at the listener: the equal-power panner gives each channel cos(pi/4)
            const at = { x: 0, y: 0, z: 0 }, hum = audio.sfx.liftHum(at), q = 128 / rate;
            let last = -1;
            for (const f of frames) {
              const when = Math.ceil(f.t / q) * q;
              if (when <= last || when <= 0) continue;
              last = when;
              offline.suspend(when).then(() => { hum.move(at, f.speed); offline.resume(); });
            }
            const stop = Math.ceil(arrive / q) * q;
            offline.suspend(stop + (stop <= last ? q : 0)).then(() => { hum.stop(); offline.resume(); });
            hum.move(at, frames[0].speed);
          }
          const buffer = await offline.startRendering();
          const left = buffer.getChannelData(0), right = buffer.getChannelData(1), scale = AUDIO_MASTER_GAIN * (play ? 1 : Math.SQRT1_2);
          let diff = 0;
          const mono = new Float32Array(left.length);
          for (let i = 0; i < left.length; i++) { mono[i] = left[i] / scale; diff = Math.max(diff, Math.abs(left[i] - right[i])); }
          res[name] = { samples: Array.from(mono), channelDifference: diff };
        } finally {
          window.AudioContext = context;
          Math.random = random;
        }
      }
      return { res, master: AUDIO_MASTER_GAIN };
    }, { frames, arrive });
    for (const [name, { samples, channelDifference }] of Object.entries(rendered.res)) {
      await fs.writeFile(path.join(out, `web_${name}.f32`), Buffer.from(new Float32Array(samples).buffer));
      console.log(name, samples.length, 'samples; |L-R| max', channelDifference);
    }
    await fs.writeFile(path.join(out, 'web-render.json'), JSON.stringify({ master: rendered.master, arrive, frames: frames.length }, null, 1) + '\n');
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
