// #2790. Offline stereo at the listener from test_lift_room.py, using the game's own effects and room bus.
// tools/browsertest.sh node tools/unreal-engine/tests/lift-room-browser.cjs http://localhost:8000 Saved/LiftRoom2790
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');

async function main() {
  const [, , base, dir] = process.argv;
  const params = JSON.parse(await fs.readFile(path.join(dir, 'render.json')));
  const browser = await kit.launch();
  try {
    const page = await browser.newPage();
    await page.route('**/lift-room-test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>',
    }));
    await page.goto(base + '/lift-room-test');
    for (const mode of ['room', 'dry']) {
      for (const name of ['ClickSound', 'DoorSound', 'ChimeUp', 'drive']) {
        const stereo = await page.evaluate(async ({ params: p, mode, name }) => {
          const ctx = new OfflineAudioContext(2, 3 * 48000, 48000);
          window.AudioContext = function () { return ctx; };
          let seed = 2790;
          Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
          const audio = await import('/src/audio.js?' + mode + name);
          audio.initAudio();
          audio.roomReverb().setZone(mode === 'room' ? p.zone : 'open', true);
          const web = ([x, y, z]) => ({ x: x / 100, y: z / 100, z: y / 100 });
          const position = web(p.listenerCm);
          audio.updateListener({ position, rotation: { y: -Math.PI * (0.5 + p.yaw / 180) } });
          const at = web(p.sourceCm);
          if (name === 'ClickSound') audio.sfx.click(web(p.buttonCm));
          else if (name === 'DoorSound') audio.sfx.slide(at, { dur: 1.4 });
          else if (name === 'ChimeUp') audio.sfx.liftChime(at, 1, false);
          else {
            const hum = audio.sfx.liftHum({ ...position, y: p.floorCm / 100 + 1 });
            hum.move({ ...position, y: p.floorCm / 100 + 1 }, 2);
            ctx.suspend(1).then(() => { hum.stop(); ctx.resume(); });
          }
          const b = await ctx.startRendering();
          // Send bytes instead of serializing hundreds of thousands of individual numbers.
          return [0, 1].map((c) => {
            const bytes = new Uint8Array(b.getChannelData(c).buffer);
            let raw = '';
            for (let i = 0; i < bytes.length; i += 8192) raw += String.fromCharCode(...bytes.subarray(i, i + 8192));
            return btoa(raw);
          });
        }, { params, mode, name });
        await fs.writeFile(path.join(dir, 'web_' + mode + '_' + name + '.f32'), Buffer.concat(stereo.map((s) => Buffer.from(s, 'base64'))));
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => { console.error(err); process.exitCode = 1; });
