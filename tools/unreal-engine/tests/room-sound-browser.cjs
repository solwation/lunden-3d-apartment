// #2839: L1007's room raster and the web's own answers (src/soundocclusion.js occlusionFor on the real world) for
// python/room_audio.py and tests/test_room_sound.py, written to tools/unreal-engine/room-sound.json.
//   tools/browsertest.sh node tools/unreal-engine/tests/room-sound-browser.cjs <base URL> <measurements.json> [--check]
const fs = require('node:fs/promises');
const path = require('node:path');
const kit = require('../../testkit.cjs');
const FILE = path.join(__dirname, '../room-sound.json');

async function main() {
  const [base, measurementFile, flag] = process.argv.slice(2);
  if (!measurementFile) throw new Error('Usage: room-sound-browser.cjs <base URL> <measurements.json> [--check]');
  const m = JSON.parse(await fs.readFile(measurementFile));
  const storage = m.interaction.storage.map((s) => ({ id: s.id, at: s.closed.web })); // the pivots the sounds start at
  const browser = await kit.launch();
  let data;
  try {
    const page = await browser.newPage();
    await page.route('**/room-sound', (route) => route.fulfill({ contentType: 'text/html',
      body: '<!doctype html><script type=importmap>{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>' }));
    await page.goto(base + '/room-sound');
    data = await page.evaluate(async (sources) => {
      const { buildWorld } = await import('/src/world.js');
      const { occlusionFor } = await import('/src/soundocclusion.js');
      const { LEVELS } = await import('/src/config.js');
      const world = buildWorld(await fetch('/data/plan.json').then((r) => r.json()));
      const cell = 0.05, nx = Math.ceil(world.size.x / cell), nz = Math.ceil(world.size.z / cell), names = [];
      const grids = [0, 1].map((level) => {
        let text = '';
        for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) {
          const name = world.roomAt(level, (i + 0.5) * cell, (k + 0.5) * cell);
          if (name !== null && !names.includes(name)) names.push(name);
          text += String.fromCharCode(48 + (name === null ? 0 : names.indexOf(name) + 1));
        }
        return text;
      });
      const listeners = world.roomMaps.flatMap((map, level) => map.rooms.map((r) => ({ room: `${level}:${r.name}`, at: [r.x, LEVELS[level].floor + 1.62, r.z] })));
      const answer = (lis, src) => { const o = occlusionFor(world, { x: lis[0], y: lis[1], z: lis[2] }, { x: src[0], y: src[1], z: src[2] }); return o ? o.parts.join(' ') : ''; };
      const table = () => listeners.map((l) => sources.map((s) => answer(l.at, s.at)));
      const closed = table();
      for (const d of world.doors) d.t = 1;
      const open = table();
      return { cell, nx, nz, rooms: names, grids, listeners, sources, closed, open };
    }, storage);
  } finally { await browser.close(); }
  const { grids, closed, open, ...rest } = data;
  const text = JSON.stringify({ source: 'src/rooms.js RoomMap.at via world.roomAt; src/soundocclusion.js occlusionFor (tests/room-sound-browser.cjs)',
    ...rest, grids, closed, open }) + '\n';
  if (flag === '--check') { if (await fs.readFile(FILE, 'utf8') !== text) throw new Error('room-sound.json is stale'); console.log('room-sound: current'); return; }
  await fs.writeFile(FILE, text);
  const count = {}; for (const row of closed) for (const p of row) count[p] = (count[p] ?? 0) + 1;
  const openCount = {}; for (const row of open) for (const p of row) openCount[p] = (openCount[p] ?? 0) + 1;
  console.log(`room-sound: ${text.length} characters, ${rest.rooms.length} rooms, ${rest.listeners.length} x ${rest.sources.length}`, count, openCount);
}
main().catch((e) => { console.error(e); process.exit(1); });
