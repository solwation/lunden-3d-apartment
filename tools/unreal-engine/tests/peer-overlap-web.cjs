// #3445 tools/browsertest.sh node tools/unreal-engine/tests/peer-overlap-web.cjs PORT OUT
const fs = require('node:fs/promises');
const path = require('node:path');
const http = require('node:http');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [port, out, bridge] = process.argv.slice(2);
const root = path.resolve(__dirname, '../../..');
const three = process.env.THREE_ROOT || path.join(root, 'node_modules/three');
const room = `ws://127.0.0.1:${port}/players`;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function fixtureServer() {
  return http.createServer(async (req, res) => {
    const { pathname } = new URL(req.url, 'http://127.0.0.1');
    if (pathname === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<style>body{margin:0;background:#000}</style><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>');
      return;
    }
    if (/^\/(?:textures|models)\/[a-zA-Z0-9._/-]+$/.test(pathname) && !pathname.includes("..")) {
      try { res.end(await fs.readFile(path.join(root, pathname))); return; } catch {}
    }
    const file = pathname.match(/^\/(src|three)\/([A-Za-z0-9_./-]+\.js)$/);
    if (file && !file[2].split('/').includes('..')) {
      try {
        const body = await fs.readFile(path.join(file[1] === 'src' ? path.join(root, 'src') : three, file[2]));
        res.writeHead(200, { 'Content-Type': 'text/javascript' });
        res.end(body);
        return;
      } catch (e) { if (e.code !== 'ENOENT') { res.writeHead(500); res.end(); return; } }
    }
    res.writeHead(404); res.end();
  });
}

async function client(browser, origin, name, z) {
  const page = await browser.newPage({ viewport: { width: 800, height: 480 } });
  page.on('pageerror', e => console.error(e));
  await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
  await page.goto(origin);
  await page.evaluate(async ({room, name, z}) => {
    const T = await import('three'), { Ghosts } = await import('/src/ghosts.js');
    const { PLAYER, decodeAvatarLook } = await import('/src/config.js');
    const { loadRiggedAvatarModel } = await import('/src/avatar.js');
    if (!await loadRiggedAvatarModel()) throw Error('Missing rig');
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(PLAYER.fov, innerWidth / innerHeight, .05, 80);
    camera.position.set(2.875, PLAYER.eye, z);
    camera.rotation.y = Math.PI;
    scene.background = new T.Color(0xbfc6cc);
    scene.add(new T.HemisphereLight(0xffffff, 0x8a7f72, 1.6));
    const grid = new T.GridHelper(40, 80); grid.position.z = -12; scene.add(grid);
    const state = {height:0};
    const ghosts = new Ghosts({scene, camera, url: room.replace(/^ws/, 'http').replace(/\/players$/, ''), name: () => name,
      state: () => ({p: [2.88, state.height, camera.position.z], r: camera.rotation.y}), score: () => 0, weapon: () => '', active: () => true});
    ghosts.setMyLook(decodeAvatarLook(name === 'Bo' ? '012340100' : '253203000c5w14n14r5y3q80', name));
    const renderer = new T.WebGLRenderer({antialias:true});
    renderer.setSize(innerWidth, innerHeight); renderer.toneMapping = T.ACESFilmicToneMapping;
    document.body.append(renderer.domElement);
    setInterval(() => ghosts.update(), 40);
    window.test = {camera, ghosts, state, draw() {
      ghosts.update(); renderer.render(scene, camera);
      const [g] = ghosts.others.values();
      return {id:g.id, name:g.name, pick:ghosts.targets().length, peer:g.root.position.toArray(),
        eye:camera.position.toArray(), head:g.avatar.bones.head.getWorldPosition(new T.Vector3()).toArray(),
        visible:g.root.parent.visible && g.root.visible && g.avatar.object.visible};
    }};
  }, {room, name, z});
  return page;
}

(async () => {
  await fs.mkdir(out, { recursive: true });
  const worker = spawn('node', ['cloudflare/dev.mjs', port], { cwd: root, stdio: ['ignore', 'pipe', 'inherit'],
    env: { ...process.env, LUNDEN_DEV_LOOPBACK: '1' } });
  const server = fixtureServer();
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH || undefined,
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    await once(worker.stdout, 'data');
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
    const origin = 'http://127.0.0.1:' + server.address().port;
    const request = async phase => {
      if (!bridge) return;
      const end = Date.now() + 180000;
      while (!(await fs.readdir(bridge)).includes(phase + '.request')) {
        if (Date.now() > end) throw new Error('No PIE request for ' + phase);
        await sleep(100);
      }
    };
    if (bridge) assert.equal((await fs.readFile(path.join(bridge, 'peer-overlap-3445-fixture'), 'utf8')).trim(), 'live');
    await request('join');
    const a = bridge ? null : await client(browser, origin, 'Alva', -11.933);
    const b = await client(browser, origin, 'Bo', -12);
    const results = {};
    for (const [phase, z, height] of [['join',-12,0],['apart',-9.53,0],['return',-12,0],['above',-12,1.15]]) {
      await request(phase);
      await b.evaluate(({z,height}) => {
        const {camera, state} = window.test;
        camera.position.z = z;
        camera.position.y += height - state.height;
        camera.rotation.y = z === -12 ? Math.PI : 0;
        state.height = height;
      }, {z, height});
      results[phase] = [];
      for (const [page, aim, elevation] of [[a, z, height],[b, -11.93, bridge ? .03 : 0]]) {
        if (!page) continue;
        await page.waitForFunction(([aim, elevation]) => {
          const p = [...window.test.ghosts.others.values()][0]?.root.position;
          return p && Math.abs(p.z - aim) < .02 && Math.abs(p.y - elevation) < .05;
        }, [aim, elevation]);
        // A moving peer first crosses the target, extrapolates, then settles (GHOST_PLAYBACK).
        await sleep(page === a ? 1400 : 350);
        const row = await page.evaluate(() => window.test.draw());
        assert.ok(Math.abs(row.peer[2] - aim) < .02 && Math.abs(row.peer[1] - elevation) < .05, JSON.stringify(row));
        results[phase].push(row);
        await page.screenshot({path: path.join(out, phase + '-' + (page === a ? 'Bo' : 'observer') + '.png')});
      }
      if (bridge) await fs.writeFile(path.join(bridge, phase + '.ready'), '');
    }
    await fs.writeFile(path.join(out,'web.json'), JSON.stringify(results, null, 2) + '\n');
    await request('disconnect');
    if (bridge) await b.close();
    for (const [phase, rows] of Object.entries(results)) rows.forEach((row, i) => {
      assert.equal(row.id, results.join[i].id);
      assert.equal(row.pick, 1);
      assert.equal(row.visible, phase === 'apart' || phase === 'above');
    });
    console.log('PEER_OVERLAP_WEB_OK');
  } finally {
    await browser.close(); server.close(); worker.kill();
  }
})().catch(e => {console.error(e);process.exitCode=1;});
