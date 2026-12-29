// #2327. Unmodified Pages modules and static assets, isolated /players and HTTP Worker.
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const {setTimeout: sleep} = require('node:timers/promises');
const [port, link, out] = process.argv.slice(2);
assert(/^\d+$/.test(port) && +port >= 1024 && +port < 65536 && link && out, 'PORT SYNC_DIR OUTPUT_DIR');
const base = 'https://solwation.github.io/lunden-3d-apartment/';
const proxy = 'https://worker.invalid';
const loopback = 'http://127.0.0.1:' + port;
const url = base + '?splash&lowmem&time=12&month=7&freeze&weather=clear&cloud=' + encodeURIComponent(proxy);
const viewport = {width: 960, height: 540};
const name = 'Prov Webb';
const result = {url, viewport, name, http: 0, blocked: 0, sockets: 0, errors: [], sent: [], received: []};
for (const dir of [link, out]) fs.mkdirSync(dir, {recursive: true});
const flag = key => path.join(link, key);
for (const key of ['web-ready.json','windows-moved','web-moved.json','windows-seen']) assert(!fs.existsSync(flag(key)), 'Stale '+key);
const write = (target, obj) => {
  fs.writeFileSync(target+'.tmp', JSON.stringify(obj, null, 2)+'\n');
  fs.renameSync(target+'.tmp', target);
};
const distance = (a,b) => Math.hypot(a[0]-b[0], a[2]-b[2]);
const waitFor = async (test, what, limit = 300000) => {
  const end = Date.now()+limit;
  while (!await test()) {
    if (Date.now() > end) throw Error('Timed out waiting for '+what);
    await sleep(250);
  }
};
const log = (label, data = '') => console.log(new Date().toISOString(), label, data);
function record(list, frame) {
  let m;
  try {m = JSON.parse(frame);} catch {return;}
  if (m.t === 'w') for (const p of m.ps || []) record(list, JSON.stringify(p));
  if (!Array.isArray(m.p) || !Number.isFinite(m.r)) return;
  const before = list.at(-1);
  if (!before || distance(before.p,m.p) >= .02 || Math.abs(before.r-m.r) >= .02) {
    list.push({time: Date.now(), p:m.p, r:m.r});
  }
}

async function isolate(context) {
  await context.route('**/*', async route => {
    const req = route.request(), target = new URL(req.url());
    if (target.origin === proxy) {
      result.http++;
      const response = await route.fetch({url: loopback+target.pathname+target.search, maxRedirects:0});
      return route.fulfill({response});
    }
    if (req.method() === 'GET' && ((req.url().startsWith(base) && !req.url().startsWith(base+'music/')) ||
        req.url().startsWith('https://cdn.jsdelivr.net/npm/three@0.170.0/'))) return route.continue();
    result.blocked++;
    await route.abort();
  });
  await context.routeWebSocket('**/*', route => {
    const target = new URL(route.url());
    if (target.origin !== 'wss://worker.invalid' || target.pathname !== '/players') return route.close();
    result.sockets++;
    result.socketName = target.searchParams.get('n');
    const ws = new WebSocket('ws://127.0.0.1:'+port+'/players'+target.search);
    const queue = [];
    ws.onopen = () => {for (const frame of queue) ws.send(frame);};
    ws.onmessage = e => {record(result.received,e.data); route.send(e.data);};
    ws.onclose = () => route.close();
    ws.onerror = () => log('room socket unavailable');
    route.onMessage(frame => {
      record(result.sent,frame);
      if (ws.readyState === 0) queue.push(frame);
      else if (ws.readyState === 1) ws.send(frame);
    });
    route.onClose(() => ws.close());
  });
}

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH,
    args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  result.browser = browser.version();
  const context = await browser.newContext({viewport,serviceWorkers:'block'});
  const page = await context.newPage();
  const shot = key => page.screenshot({path:path.join(out,key+'.jpg'),type:'jpeg',quality:94,timeout:120000});
  page.setDefaultTimeout(150000);
  page.on('pageerror', err => {result.errors.push(err.message); log('page error',err.message);});
  page.on('dialog', d=>d.accept());
  try {
    await isolate(context);
    await context.addInitScript(player => localStorage.setItem('lunden.name',player),name);
    await page.goto(url,{waitUntil:'domcontentloaded'});
    await page.waitForSelector('[data-splash-play]');
    result.stamp = await page.evaluate(async () => (await fetch('version.json?t='+Date.now(),{cache:'no-store'})).json());
    log('Pages',result.stamp);
    await page.click('[data-q="1"]');
    await page.click('[data-splash-play]');
    await page.waitForFunction(()=>window.__app?.warm || document.querySelector('[data-startup-error]'), null, {timeout:300000});
    assert(await page.evaluate(()=>!!window.__app?.warm),'startup failed');
    log('loaded');
    await page.waitForFunction(()=>__app.loadingEl.hidden, null, {timeout:600000});
    result.client = await page.evaluate(async () => {
      const bootstrap = new URL(document.querySelector('script[src*="src/bootstrap.js"]').src);
      const {BUILD,CONTENT} = await import(new URL('version.js'+bootstrap.search,bootstrap).href);
      return {BUILD,CONTENT,cloud:__app.cloud.on, room:__app.ghosts.url, quality:__app.quality.level, warm:__app.warm.state};
    });
    log('client',result.client);
    assert.equal(result.client.BUILD,result.stamp.version);
    assert.equal(result.client.CONTENT,result.stamp.content);
    assert.equal(result.client.room,'wss://worker.invalid/players');
    assert(result.client.cloud);
    for(const id of ['#install-skip','#player-skip']) if(await page.locator(id).isVisible()) await page.click(id);
    await page.click('#start-mouse');
    await page.waitForFunction(()=>document.pointerLockElement || !document.querySelector('#arm').hidden);
    if (!await page.evaluate(()=>!!document.pointerLockElement)) {
      await page.mouse.click(viewport.width/2,viewport.height/2);
      await sleep(1500);
      if (!await page.evaluate(()=>!!document.pointerLockElement) && await page.locator('#arm').isVisible()) await page.locator('#arm').press('Enter');
    }
    await page.waitForFunction(()=>document.querySelector('#overlay').hidden && !!document.pointerLockElement);
    log('playing');
    await page.waitForFunction(()=>{
      const g = __app.ghosts;
      return g.connected && g.others.size === 1 && [...g.others.values()][0].snaps.length;
    });
    result.start = await page.evaluate(() => {
      const {ghosts,player,camera} = __app;
      const {p,r} = [...ghosts.others.values()][0].snaps.at(-1);
      const x = p.x-2.8*Math.sin(r), z = p.z-2.8*Math.cos(r);
      player.spawn(x,z,Math.atan2(x-p.x,z-p.z));
      player.pos.y = p.y;
      camera.rotation.x = -.20;
      return {p:p.toArray(),r};
    });
    log('positioned',result.start);
    assert.equal(result.socketName, name);
    const read = () => page.evaluate(() => {
      const {ghosts,camera,renderer} = __app;
      if (!ghosts.connected || ghosts.others.size !== 1) return null;
      const peer = [...ghosts.others.values()][0];
      const snap = peer.snaps.at(-1);
      if (!snap || !peer.root.visible || !peer.avatar.object.visible) return null;
      const {p,r} = ghosts.state();
      const centre = peer.root.position.clone();
      centre.y += 1;
      centre.project(camera);
      return {peer:{name:peer.name,p:peer.root.position.toArray(),r:peer.root.rotation.y,wire:snap.p.toArray()},
        web:{p,r},centre:centre.toArray(),frame:renderer.info.render.frame, time:Date.now()};
    });
    const capture = async (key, moved = false) => {
      let state, report = Date.now()+10000;
      await waitFor(async()=>{
        state = await read();
        if (Date.now() >= report) {
          log('waiting for '+key,{state,sent:result.sent.at(-1),received:result.received.at(-1)});
          report = Date.now()+30000;
        }
        return state && distance(state.peer.p,state.peer.wire)<.12 && state.centre.every(v=>Math.abs(v)<1) &&
          result.sent.length && distance(result.sent.at(-1).p,state.web.p)<.14 &&
          result.received.length && distance(result.received.at(-1).p,state.peer.p)<.14 &&
          (!moved || distance(result.before.peer.p,state.peer.p)>=.35);
      },key);
      await page.waitForFunction(f=>__app.renderer.info.render.frame>=f+3,state.frame);
      state = await read();
      assert(state && state.centre.every(v=>Math.abs(v)<1),'peer outside frame');
      await shot(key);
      log(key,state);
      result[key] = state;
      return state;
    };
    const before = await capture('before');
    write(flag('web-ready.json'),before);
    await waitFor(()=>fs.existsSync(flag('windows-moved')),'windows-moved');
    const after = await capture('after',true);
    result.peerMetres = distance(before.peer.p,after.peer.p);
    assert(result.peerMetres>=.35);
    await page.keyboard.down('d');
    try {
      await page.waitForFunction(([x,,z])=>Math.hypot(__app.player.pos.x-x,__app.player.pos.z-z)>=.55, after.web.p, {timeout:60000});
    } finally {await page.keyboard.up('d');}
    const moved = await capture('walk',true);
    result.webMetres = distance(after.web.p,moved.web.p);
    assert(result.webMetres>=.5);
    assert(result.sent.some(s=>s.time>after.time && distance(s.p,moved.web.p)<.14));
    write(flag('web-moved.json'),moved);
    await waitFor(()=>fs.existsSync(flag('windows-seen')),'windows-seen');
    assert.equal(result.errors.length,0);
    log('PASS', {peerMetres:result.peerMetres,webMetres:result.webMetres});
    result.pass = true;
  } catch(e) {
    result.failure = e.message;
    await shot('failure').catch(()=>{});
    throw e;
  } finally {
    write(path.join(out,'result.json'),result);
    await browser.close();
  }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
