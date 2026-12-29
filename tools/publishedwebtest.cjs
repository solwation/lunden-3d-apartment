// #3393. Run each profile separately under tools/browsertest.sh. Only public static files
// and Three are allowed. Never point this at a user's browser profile or a shared game.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const [profile, out] = process.argv.slice(2);
assert(['desktop', 'mobile'].includes(profile) && out, 'expected desktop|mobile OUTPUT_DIRECTORY');
const phone = profile === 'mobile';
const viewport = phone ? {width: 852, height: 393} : {width: 1024, height: 576};
const base = 'https://solwation.github.io/lunden-3d-apartment/';
const game = base + '?splash&cloud=&mp=0&time=12&month=7&freeze&weather=clear';
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lunden-3393-'));
fs.mkdirSync(out, {recursive:true});
const result = {profile, viewport, game, visits: [], errors: [], blocked: 0};
const record = (key, value) => { result[key] = value; console.log(key, JSON.stringify(value)); };
const pose = () => {
  const {player, camera, stats, quality, renderer} = window.__app;
  return {x:player.pos.x, z:player.pos.z, y:player.pos.y, yaw:camera.rotation.y, pitch:camera.rotation.x,
    steps:stats.steps, quality:quality.level, triangles:renderer.info.render.triangles,
    lost:renderer.getContext().isContextLost()};
};
async function visit(restart) {
  const context = await chromium.launchPersistentContext(dir, {
    executablePath:process.env.CHROME_PATH, args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'],
    viewport, serviceWorkers:'block', deviceScaleFactor:phone ? 3 : 1, hasTouch:phone, isMobile:phone,
    userAgent:'Mozilla/5.0 (' + (phone ? 'Linux; Android 14; Mobile' : 'X11; Linux x86_64') +
      ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 ' + (phone ? 'Mobile ' : '') + 'Safari/537.36',
  });
  const page = context.pages()[0], visit = {restart, browser:context.browser().version()};
  result.visits.push(visit);
  const shot = name => page.screenshot({path:path.join(out, profile + '-' + name + '.jpg'), type:'jpeg', quality:92, scale:'css', timeout:90000});
  const press = selector => phone ? page.locator(selector).tap() : page.locator(selector).click();
  page.setDefaultTimeout(120000);
  try {
    await context.routeWebSocket('**/*', ws => ws.close());
    await context.route('**/*', route => {
      const r = route.request(), url = r.url();
      if (r.method() === 'GET' && ((url.startsWith(base) && !url.startsWith(base + 'music/')) ||
        url.startsWith('https://cdn.jsdelivr.net/npm/three@0.170.0/'))) return route.continue();
      result.blocked++;
      return route.abort();
    });
    page.on('dialog', d => d.accept());
    page.on('pageerror', e => { result.errors.push(e.message); console.log('page error', e.message); });
    page.on('response', r => { if (r.status() >= 400) console.log('HTTP', r.status(), new URL(r.url()).pathname); });
    page.on('requestfailed', r => { if (r.url().startsWith(base+'src/')) console.log('module error',r.failure()?.errorText, new URL(r.url()).pathname); });
    await page.goto(game, {waitUntil:'domcontentloaded'});
    await page.waitForSelector('[data-splash-play]');
    visit.stamp = await page.evaluate(async () => (await fetch('version.json?t='+Date.now(), {cache:'no-store'})).json());
    console.log('published', visit.stamp);
    if (!restart) { await press('[data-q="1"]'); await shot('welcome'); }
    assert.equal(await page.locator('[data-q="1"]').getAttribute('aria-checked'), 'true');
    await press('[data-splash-play]');
    await page.waitForFunction(() => window.__app?.warm || document.querySelector('[data-startup-error]'), null, {timeout:300000});
    assert(await page.evaluate(() => !!window.__app?.warm), 'startup failed');
    console.log('constructed');
    // The desktop mirror pass continues behind play. Start when the visitor can start.
    await page.waitForFunction(() => __app.loadingEl.hidden, null, {timeout:600000});
    visit.client = await page.evaluate(async () => {
      const bootstrap = new URL(document.querySelector('script[src*="src/bootstrap.js"]').src);
      const moduleUrl = name => new URL(name+'.js'+bootstrap.search,bootstrap).href;
      const {BUILD, CONTENT} = await import(moduleUrl('version'));
      window.probeAudio = await import(moduleUrl('audio'));
      return {BUILD,CONTENT,cloud:__app.cloud.on,warm:__app.warm.state,phone:__app.isPhoneDevice()};
    });
    console.log('client', visit.client);
    assert.equal(visit.client.BUILD, visit.stamp.version);
    assert.equal(visit.client.CONTENT, visit.stamp.content);
    assert(!visit.client.cloud && visit.client.warm !== 'skipped' && visit.client.phone === phone);
    for (const id of ['#install-skip','#player-skip']) if (await page.locator(id).isVisible()) await press(id);
    console.log('starting input');
    await press(phone ? '#start-go' : '#start-mouse');
    console.log('input selected');
    if (!phone) {
      // If the first lock request expired, use the game's click-to-resume action.
      await page.waitForFunction(() => document.pointerLockElement || !document.querySelector('#arm').hidden);
      if (!await page.evaluate(() => !!document.pointerLockElement)) {
        await page.mouse.click(viewport.width/2,viewport.height/2);
        visit.retryLock = true;
        await page.waitForTimeout(1500);
        if (!await page.evaluate(() => !!document.pointerLockElement) && await page.locator('#arm').isVisible()) {
          await page.locator('#arm').press('Enter');
          visit.keyboardLock = true;
        }
      }
    }
    await page.waitForFunction(touch => document.querySelector('#overlay').hidden &&
      (touch ? __app.touch.enabled : !!document.pointerLockElement), phone);
    const start = await page.evaluate(pose);
    record(restart ? 'restored' : 'start',start);
    assert(!start.lost && start.triangles > 0 && start.quality === 1);
    await shot(restart ? 'restored' : 'start');
    if (restart) {
      for (const k of ['x','y','z','yaw','pitch','steps']) assert(Math.abs(start[k]-result.saved[k]) < 0.01, 'saved '+k);
      return;
    }
    await page.evaluate(() => {
      const {ctx,master} = probeAudio.audioParts();
      const meter = ctx.createAnalyser();
      master.connect(meter);
      const data = new Float32Array(meter.fftSize);
      window.readMeter = () => {
        meter.getFloatTimeDomainData(data);
        return {state:ctx.state, muted:probeAudio.isMuted(), gain:master.gain.value, peak:data.reduce((a,b) => Math.max(a,Math.abs(b)),0)};
      };
      window.walkPeak = 0;
      window.sampleWalk = setInterval(() => { window.walkPeak = Math.max(window.walkPeak,readMeter().peak); },20);
    });
    const cdp = await context.newCDPSession(page);
    const touch = (type,x,y) => cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x ? [{x,y,id:1}] : []});
    if (phone) { await touch('touchStart',130,250); await touch('touchMove',130,175); }
    else await page.keyboard.down('w');
    try { await page.waitForFunction(z => __app.player.pos.z >= z+1.6, start.z); }
    finally { if (phone) await touch('touchEnd'); else await page.keyboard.up('w'); }
    await page.waitForTimeout(600);
    record('sound',await page.evaluate(() => { clearInterval(sampleWalk); return {...readMeter(), walkPeak}; }));
    const mute = () => phone ? page.evaluate(() => document.getElementById('mute').click()) /* #3407: a row in the settings */ : page.keyboard.press('m');
    // A gain reading during a ramp or between footsteps does not prove a settled level.
    // Check the actual mute switch and HUD independently from signal during the walk.
    await mute();
    await page.waitForFunction(() => probeAudio.isMuted() && document.querySelector('#mute').getAttribute('aria-pressed')==='false', null, {polling:100});
    record('muted', await page.evaluate(() => readMeter()));
    await mute();
    await page.waitForFunction(() => !probeAudio.isMuted() && document.querySelector('#mute').getAttribute('aria-pressed')==='true', null, {polling:100});
    record('unmuted', await page.evaluate(() => readMeter()));
    if (phone) {
      await touch('touchStart',555,190); await touch('touchMove',600,190); await touch('touchEnd');
    } else await page.mouse.move(680,360);
    await page.waitForTimeout(700);
    if (!phone && Math.abs((await page.evaluate(pose)).yaw-start.yaw)<0.01) await page.mouse.move(700,360);
    await page.waitForTimeout(700);
    await shot('walk');
    if (phone) await page.evaluate(() => document.getElementById('stats-btn').click()); else await page.keyboard.down('Tab');
    await page.waitForSelector('#stats');
    await page.locator('#stats-body .stat-row').filter({hasText:'👣 Steg'}).scrollIntoViewIfNeeded();
    record('statsView', {stepRow:await page.locator('#stats-body .stat-row').filter({hasText:'👣 Steg'}).innerText()});
    await shot('stats');
    if (phone) await press('#stats-close'); else await page.keyboard.up('Tab');
    await page.waitForSelector('#stats', {state:'hidden'});
    record('saved',await page.evaluate(pose));
    await page.goto('about:blank');
  } catch (e) { await shot('error').catch(()=>{}); throw e; }
  finally { await context.close(); }
}
(async () => {
  try {
    await visit(false);
    await visit(true);
    assert.deepEqual(result.visits[1].stamp, result.visits[0].stamp, 'published version changed during restart');
    assert(result.saved.steps > result.start.steps && Math.abs(result.saved.yaw-result.start.yaw)>0.01);
    assert(result.sound.state==='running' && result.sound.walkPeak>0 && result.muted.muted && !result.unmuted.muted);
    assert.deepEqual(result.errors,[]);
    console.log('PASS',profile);
  } finally {
    fs.writeFileSync(path.join(out,profile+'.json'),JSON.stringify(result,null,2)+'\n');
    fs.rmSync(dir,{recursive:true,force:true});
  }
})().catch(e=>{ console.error(e);process.exitCode=1; });
