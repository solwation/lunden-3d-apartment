// #3453. Run from the repository root with tools/browsertest.sh. Only the winter
// bundle differs between the two runs. Keep the fixture and game off the network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const origin = 'http://127.0.0.1:8453';
const three = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
const source = fs.readFileSync('tools/christmastest.html', 'utf8');
const end = source.indexOf(" A=await load('month=10&day=9')");
assert.ok(end > source.indexOf('reload in December:') && source.includes('} catch(e)'));
const html = (source.slice(0, end) + source.slice(source.indexOf('} catch(e)')))
  .replace('?test&life', '?test=lazy&life')
  .replace('const saved=R.state', "window.layout=localStorage.getItem('lunden.furniture.layout');const saved=R.state");
const old = execFileSync('git', ['show', 'eac021eaac6d63a6c179d352ce7692aef99db423:src/foundry-winter.js']);

async function test(browser, useOld) {
  const page = await browser.newPage({ serviceWorkers: 'block' });
  console.log('Initial version', useOld ? '0.20.0' : '0.20.2');
  let loads = 0;
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.href.startsWith(three)) {
      const file = path.resolve('node_modules/three', url.href.slice(three.length));
      return file.startsWith(path.resolve('node_modules/three') + path.sep) ? route.fulfill({ path: file }) : route.abort();
    }
    if (url.origin !== origin) return route.abort();
    if (url.pathname === '/tools/christmastest.html') return route.fulfill({ contentType: 'text/html', body: html });
    if (url.pathname === '/src/foundry-winter.js' && ++loads === 1 && useOld)
      return route.fulfill({ contentType: 'text/javascript', body: old });
    const file = path.resolve('.' + decodeURIComponent(url.pathname));
    return file.startsWith(process.cwd() + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()
      ? route.fulfill({ path: file }) : route.abort();
  });
  await page.goto(origin + '/tools/christmastest.html', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => /ALL PASS|SOME FAILED/.test(document.querySelector('#out').textContent),
    null, { timeout: 360000 });
  const result = await page.locator('#out').innerText();
  assert.match(result, /ALL PASS/);
  assert.match(result, /PASS reload in December:/);
  assert.deepEqual(errors, []);
  assert.equal(loads, 2);
  const layout = await page.evaluate(() => window.layout);
  assert.equal(Object.keys(JSON.parse(layout).pieces).length, 1);
  await page.close();
  return layout;
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const before = await test(browser, true);
    const after = await test(browser, false);
    assert.equal(after, before);
    console.log('Same saved layout, both restored with the new bundle:', after);
  } finally { await browser.close(); }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
