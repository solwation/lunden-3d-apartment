// #3014: the TV programmes side by side without Unreal: the web's canvas above, home_tv.hlsl below.
//
//   node tools/unreal-engine/tests/home_tv_picture.mjs [out.png] [seconds]
//
// Needs glslangValidator, spirv-cross and Playwright (docs/development/unreal-without-editor.md). Fails when a programme's mean
// difference passes its limit (of 255); glitter, stars and flicker are seeded differently, and the superheroes' letters (index 3)
// depend on the computer's fonts.
import { readFileSync, writeFileSync } from 'node:fs';
import { browser, draw, toGLSL } from '../shader-picture.mjs';

const LIMIT = i => i === 3 ? 20 : 8, W = 384, H = 216;
const [png, at = '5'] = process.argv.slice(2), seconds = Number(at);
const hlsl = readFileSync(new URL('../python/home_tv.hlsl', import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const web = readFileSync(new URL('../../../src/screens.js', import.meta.url), 'utf8').replace(/^import .*$/gm, '').replace(/^export /gm, '');
const b = await browser();
let failed = false;
try {
  const page = await b.newPage();
  const shaders = [0, 1, 2, 3, 4, 5, 6].map(Channel => toGLSL(hlsl, { Seconds: seconds, Channel, Shift: 0, SnowEnd: 0, Width: W, Height: H, Fps: 12 }, { flipV: true }));
  const unreal = (await draw(page, shaders, W, H)).toString('base64');
  const { url, rows } = await page.evaluate(async ({ web, unreal, seconds, W, H }) => {
    const PROGRAMS = new Function(`const THREE = {};\n${web}\nreturn PROGRAMS;`)();
    const sheet = Object.assign(document.createElement('canvas'), { width: W * PROGRAMS.length, height: 2 * H }), out = sheet.getContext('2d');
    const image = new Image(); image.src = `data:image/png;base64,${unreal}`; await image.decode();
    out.drawImage(image, 0, H);
    const rows = PROGRAMS.map((programme, i) => {
      const c = Object.assign(document.createElement('canvas'), { width: W, height: H });
      programme.draw(c.getContext('2d'), W, H, seconds, () => .5);
      out.drawImage(c, i * W, 0);
      const a = out.getImageData(i * W, 0, W, H).data, u = out.getImageData(i * W, H, W, H).data;
      let sum = 0; for (let k = 0; k < a.length; k += 4) for (let j = 0; j < 3; j++) sum += Math.abs(a[k + j] - u[k + j]);
      return [programme.name, sum / (W * H * 3)];
    });
    return { url: sheet.toDataURL('image/png'), rows };
  }, { web, unreal, seconds, W, H });
  if (png) writeFileSync(png, Buffer.from(url.split(',')[1], 'base64'));
  rows.forEach(([name, mean], i) => {
    const bad = mean > LIMIT(i);
    console.log(`${bad ? 'FAIL' : 'ok  '} ${name}: mean difference ${mean.toFixed(1)} of 255`);
    failed ||= bad;
  });
} finally { await b.close(); }
process.exitCode = failed ? 1 : 0;
