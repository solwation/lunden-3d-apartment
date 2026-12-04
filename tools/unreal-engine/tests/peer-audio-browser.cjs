// Render the same positions and footstep profiles as the Windows captures using the real Web Audio graph.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const kit = require('../../testkit.cjs');

async function main() {
  const [base, paramsFile, measurementFile, output] = process.argv.slice(2);
  if (!output) throw new Error('Usage: peer-audio-browser.cjs <base URL> <render-params.json> <measurements.json> <output.json>');
  const cases = JSON.parse(await fs.readFile(paramsFile));
  const measurements = JSON.parse(await fs.readFile(measurementFile));
  const doorId = cases.door_open.door;
  const door = measurements.doors.find((row) => row.id === doorId);
  assert.ok(door?.hinge, doorId);
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/peer-audio-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/peer-audio-test');
    const result = await page.evaluate(async ({ cases, hinge }) => {
      const { buildWorld } = await import('/src/world.js');
      const { occlusionFor } = await import('/src/soundocclusion.js');
      const plan = await fetch('/data/plan.json').then((r) => r.json());
      const world = buildWorld(plan);
      const door = world.doors.find((row) => row.kind === 'swing' &&
        Math.hypot(row.hinge[0] - hinge[0], row.hinge[1] - hinge[2]) < 0.06 && row.object.position.y === hinge[1]);
      if (!door) throw Error('Could not find the matching authored web door');
      const web = ([x, z, y]) => ({ x: x / 100, y: y / 100, z: z / 100 });
      const rate = 48000, seconds = 0.75, results = {};
      let n = 0;
      for (const [name, data] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, rate * seconds, rate);
        const context = window.AudioContext, random = Math.random;
        let seed = 11;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?peer=' + (++n));
          audio.initAudio();
          audio.setAcousticWorld(world);
          audio.roomReverb().setZone(data.zone, true);
          door.t = name === 'door_closed' ? 0 : 1;
          const eye = web(data.listenerCm), at = web(data.sourceCm);
          audio.updateListener({ position: eye, rotation: { y: -Math.PI * (0.5 + data.yaw / 180) } });
          if (!audio.sfx.playAt(at, 'step', 1, data.profile)) throw Error('Voice not admitted: ' + name);
          const rendered = await offline.startRendering();
          const sums = [0, 0];
          let high = 0, tail = 0;
          for (let c = 0; c < 2; c++) {
            const samples = rendered.getChannelData(c);
            for (let i = 0; i < samples.length; i++) {
              const power = samples[i] ** 2;
              sums[c] += power;
              if (i > 0) high += (samples[i] - samples[i - 1]) ** 2;
              if (i >= 0.3 * rate && i < 0.65 * rate) tail += power;
            }
          }
          const total = sums[0] + sums[1];
          results[name] = { rms: Math.sqrt(total / (2 * rate * seconds)),
            stereoBalanceDb: 10 * Math.log10((sums[1] + 1e-18) / (sums[0] + 1e-18)),
            highFrequencyRatio: high / total, tailFraction: tail / total, occlusion: occlusionFor(world, eye, at) };
        } finally {
          window.AudioContext = context;
          Math.random = random;
        }
      }
      return results;
    }, { cases, hinge: door.hinge.web });
    assert.equal(result.door_closed.occlusion?.parts.join(), 'door');
    assert.equal(result.door_open.occlusion?.parts.join(), 'openDoor');
    await fs.writeFile(output, JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify(result, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
