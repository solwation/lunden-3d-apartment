// #2633: render test_peer_occlusion.py's cases with the real Web Audio graph (sfx.playAt, occlusionFor, RoomReverb) at the
// Windows listener/source positions, and write each render as a stereo float WAV for peer-occlusion-compare.py.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

function wav(channels, rate) {
  const n = channels[0].length, data = Buffer.alloc(n * 8);
  for (let i = 0; i < n; i++) { data.writeFloatLE(channels[0][i], i * 8); data.writeFloatLE(channels[1][i], i * 8 + 4); }
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + data.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16);
  h.writeUInt16LE(3, 20); h.writeUInt16LE(2, 22); h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * 8, 28);
  h.writeUInt16LE(8, 32); h.writeUInt16LE(32, 34); h.write('data', 36); h.writeUInt32LE(data.length, 40);
  return Buffer.concat([h, data]);
}

async function main() {
  const [base, paramsFile, measurementFile, outDir] = process.argv.slice(2);
  if (!outDir) throw new Error('Usage: peer-occlusion-browser.cjs <base URL> <render-params.json> <measurements.json> <out dir>');
  const all = JSON.parse(await fs.readFile(paramsFile));
  const measurements = JSON.parse(await fs.readFile(measurementFile));
  const cases = Object.fromEntries(Object.entries(all).filter(([name]) => !/^(b|old|scale[0-9.]+)_/.test(name))); // the sweep is Unreal-only
  const door = measurements.doors.find((row) => row.id === all.door_open.door);
  assert.ok(door?.hinge);
  await fs.mkdir(outDir, { recursive: true });
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/peer-occlusion-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/peer-occlusion-test');
    const result = await page.evaluate(async ({ cases, hinge }) => {
      const { buildWorld } = await import('/src/world.js');
      const { occlusionFor } = await import('/src/soundocclusion.js');
      const plan = await fetch('/data/plan.json').then((r) => r.json());
      const world = buildWorld(plan);
      const door = world.doors.find((row) => row.kind === 'swing' &&
        Math.hypot(row.hinge[0] - hinge[0], row.hinge[1] - hinge[2]) < 0.06 && row.object.position.y === hinge[1]);
      if (!door) throw Error('Could not find the matching authored web door');
      const web = ([x, y, z]) => ({ x: x / 100, y: z / 100, z: y / 100 });
      const rate = 48000, seconds = 2.4, results = {};
      let n = 0;
      for (const [name, data] of Object.entries(cases)) {
        const offline = new OfflineAudioContext(2, rate * seconds, rate);
        const context = window.AudioContext, random = Math.random;
        let seed = 11;
        Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
        window.AudioContext = function () { return offline; };
        try {
          const audio = await import('/src/audio.js?occ=' + (++n));
          audio.initAudio();
          audio.setAcousticWorld(world);
          const zone = data.zone.replace(/^(zone|old)_/, ''); // the saved and the pre-#2633 Unreal effects of one web zone
          audio.roomReverb().setZone(zone, true);
          door.t = name === 'door_closed' ? 0 : 1;
          const eye = web(data.listenerCm), at = web(data.sourceCm);
          audio.updateListener({ position: eye, rotation: { y: -Math.PI * (0.5 + data.yaw / 180) } });
          if (!audio.sfx.playAt(at, 'step', 1, data.profile)) throw Error('Voice not admitted: ' + name);
          const rendered = await offline.startRendering();
          const oc = occlusionFor(world, eye, at);
          results[name] = { zone, occlusion: oc, channels: [0, 1].map((c) => Array.from(rendered.getChannelData(c))) };
        } finally {
          window.AudioContext = context;
          Math.random = random;
        }
      }
      return { rate, results };
    }, { cases, hinge: door.hinge.web });
    const summary = {};
    for (const [name, r] of Object.entries(result.results)) {
      await fs.writeFile(path.join(outDir, `${name}_web.wav`), wav(r.channels, result.rate));
      summary[name] = { zone: r.zone, occlusion: r.occlusion };
    }
    await fs.writeFile(path.join(outDir, 'web-occlusion.json'), JSON.stringify(summary, null, 2) + '\n');
    console.log(JSON.stringify(summary, null, 1));
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
