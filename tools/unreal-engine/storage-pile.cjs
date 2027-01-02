// #3485: what the Windows launcher needs to lay the heap of Förrådet as the web does (src/storagepile.js heap, unreal/Launcher/StoragePile.cs):
// the cage's room, each movable piece's box in its own space, and two heaps of the web's own as the launcher's test fixture.
// PLAYWRIGHT_MODULE=… node tools/unreal-engine/storage-pile.cjs http://localhost:PORT [--check]   (needs the running web page)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('fs'), path = require('path');
const FILE = path.join(__dirname, 'storage-pile.json'), check = process.argv.includes('--check'), game = process.argv[2] ?? 'http://localhost:8137';
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 320, height: 200 } });
    const three = path.join(__dirname, '../../node_modules/three/');
    if (fs.existsSync(three)) await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.rearrange?.pieces?.length && window.__app.world?.garage?.pile, null, { timeout: 240000 });
    const data = await page.evaluate(async () => {
      const R = __app.rearrange, pile = __app.world.garage.pile, { plainGeometry, solidMeshes, boundsOf } = await import('/src/pieceproxy.js');
      const { heap } = await import('/src/storagepile.js'), { STORAGE_PILE: P } = await import('/src/config.js');
      clearInterval(R.timer);
      const round = (v) => +v.toFixed(5), pieces = [];
      // the web's order among pieces put away in one write: by name (rearrange.js storedPieces)
      for (const p of [...R.pieces].sort((a, b) => a.name.localeCompare(b.name, 'sv'))) {
        const plain = plainGeometry(pile.renderer, p, 200);
        if (!plain) continue;
        const centre = boundsOf(solidMeshes(p.object)).getCenter(plain.size.clone());
        pieces.push({ id: p.id, size: plain.size.toArray().map(round), centre: centre.toArray().map(round), ...(p.item.type === 'rug' ? { rolled: true } : {}),
          ...(p.item.stored ? { stored: { position: p.home.elements.slice(12, 15).map(round), quaternion: p.object.quaternion.toArray().map(round) } } : {}) }); // #3543: in Förrådet until the shared layout says otherwise
      }
      const V = plainGeometry(pile.renderer, R.pieces[0], 200).size.constructor;
      const sample = (list) => heap(list.map((p) => ({ id: p.id, size: new V(...p.size) })), pile.room).map((h, i) => (
        { id: list[i].id, position: h.position.toArray().map(round), quaternion: h.quaternion.toArray().map(round), scale: round(h.scale) }));
      return { source: 'src/storagepile.js, src/pieceproxy.js, src/config.js STORAGE_PILE; metres, the web\'s axes', tilt: P.tilt, sink: P.sink, room: pile.room,
        pieces, samples: [sample([...pieces].reverse()), sample(pieces.filter((p) => /^f-(byas|tv|coffeetable|rug)-/.test(p.id)))] };
    });
    const row = (o) => '    ' + JSON.stringify(o), { pieces, samples, ...head } = data;
    const text = JSON.stringify(head, null, 2).replace(/\n}$/, '') + ',\n  "pieces": [\n' + pieces.map(row).join(',\n') + '\n  ],\n  "samples": [\n'
      + samples.map((s) => '   [\n' + s.map(row).join(',\n') + '\n   ]').join(',\n') + '\n  ]\n}\n';
    if (check) { if (fs.readFileSync(FILE, 'utf8') !== text) { console.error('storage-pile.json differs from the web: run this without --check'); process.exitCode = 1; } else console.log('storage-pile.json matches the web'); }
    else { fs.writeFileSync(FILE, text); console.log(`${pieces.length} pieces, ${samples.map((s) => s.length)} in the samples`); }
  } finally { await browser.close(); }
})();
