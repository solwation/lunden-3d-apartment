// #3530: the web's person beside the GLBs for Unreal, as one picture. DIR (inside the checkout) holds avatar-person.mjs --out's files. Serve the checkout, then:
//   tools/browsertest.sh node tools/unreal-engine/capture-avatar-person.cjs http://127.0.0.1:8530 DIR OUT.jpg [clothes]
const fs = require('node:fs'), path = require('node:path');
const { launch } = require('../testkit.cjs');
const [origin, dir, out, sheet = 'hair'] = process.argv.slice(2);
(async () => {
  const browser = await launch();
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 600)));
    await page.goto(origin + '/tools/unreal-engine/avatar-person.html');
    await page.waitForFunction(() => window.__ready, null, { timeout: 120000 }).catch((e) => { throw new Error(errors.join('\n') || e.message); });
    fs.writeFileSync(out, Buffer.from(await page.evaluate(([d, name]) => window.__sheet(d, name), ['/' + path.relative(process.cwd(), path.resolve(dir)), sheet]), 'base64'));
    if (errors.length) throw new Error(errors.join('\n'));
    console.log('wrote ' + out);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
