// Contract checks, not another implementation of windowlight/sunbounce math.
// THREE_DIR may point to the import-map's local three@0.170.0 package.
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';

if (process.env.THREE_DIR) {
  const root = pathToFileURL(process.env.THREE_DIR + '/').href;
  register('data:text/javascript,' + encodeURIComponent(`
    const root = ${JSON.stringify(root)};
    export async function resolve(s,c,next) {
      if(s === 'three') return {url:root+'build/three.module.js',shortCircuit:true};
      if(s.startsWith('three/addons/')) return {url:root+'examples/jsm/'+s.slice(13),shortCircuit:true};
      return next(s,c);
    }`));
}
const { windowDaylight } = await import('../export-window-light.js');
const { LEVELS, STAIR, WINDOW_LIGHT } = await import('../../../src/config.js');
const { stairHeight, N_TREADS } = await import('../../../src/stairs.js');

function world() {
  const door = { kind: 'swing', t: 0, object: { position: { y: LEVELS[0].floor } },
    segment() { return this.t ? [0, 3, 0, 4] : [0, 3, 10, 3]; } };
  return { size: { x: 10, z: 20 }, doors: [door],
    levels: LEVELS.map(l => ({ wallSegments: [], openings: {
      north: [{ win: {}, x0: 2, x1: 4, y0: l.floor + 0.8, y1: l.floor + 2.0, glass: 0.1, inner: 0.4 }], south: [],
    } })),
    blinds: { list: [{ id: 'blind0', level: 0, out: -1, x0: 2, x1: 4, cover: 0.5, dark: true }],
      curtains: [{ id: 'curtain0', level: 0, spec: { facade: 'north', glass: [2, 4] }, cover: 0.25, daylightCut: 0.6, t: 0.3 }] },
  };
}

test('snapshot is detached JSON data with real bands, full rays, stable ids and well transmission', () => {
  const w = world(), a = windowDaylight(w);
  assert.deepEqual(a, JSON.parse(JSON.stringify(a)));
  assert.deepEqual(a, windowDaylight(w));
  assert.equal(a.runtimeCoverage, 'export-snapshot');
  assert.equal(a.region, 'L1007');
  assert.equal(a.runtimeColors.space, 'linear-srgb');
  for (const key of ['skyDay', 'skyNight', 'sunLow', 'sunHigh', 'moon'])
    assert(a.runtimeColors[key].length === 3 && a.runtimeColors[key].every(v => Number.isFinite(v) && v >= 0 && v <= 1));
  assert.equal(new Set(a.sources.map(s => s.id)).size, a.sources.length);
  assert.equal(a.sources.filter(s => s.kind === 'well').length, 2);
  for (const s of a.sources) {
    assert.equal(s.reach.length, WINDOW_LIGHT.rays);
    assert(s.reach.every(r => Number.isFinite(r) && r >= 0));
    assert.deepEqual(a.bands.find(b => b.level === s.level), { level: s.level, y0: s.y0, y1: s.y1 });
  }
  const lower = a.sources.filter(s => s.level === 0 && s.kind === 'window');
  for (const well of a.sources.filter(s => s.kind === 'well')) {
    assert.equal(well.pass, WINDOW_LIGHT.well * lower.reduce((sum, s) => sum + s.pass, 0) / lower.length);
  }
  assert.deepEqual(lower[0].blindIds, ['blind0']);
  assert.deepEqual(lower[0].curtainIds, ['curtain0']);
  a.config.tint[0] = -100;
  a.snapshot.curtains[0].glass[0] = -100;
  a.runtimeColors.sunHigh[0] = -100;
  assert.notEqual(WINDOW_LIGHT.tint[0], -100);
  assert.equal(w.blinds.curtains[0].spec.glass[0], 2);
  assert.notEqual(windowDaylight(w).runtimeColors.sunHigh[0], -100);
});

test('stair diffuse geometry matches the real stair-side wall and the source tread top heights', () => {
  const { shaft, floor, riser, flights } = windowDaylight(world()).stairDiffuse;
  assert.deepEqual(shaft, [STAIR.handrail.innerA.from, STAIR.handrail.innerA.to,
    STAIR.handrail.innerA.face, LEVELS[0].floor, LEVELS[0].floor + LEVELS[0].ceiling]);
  assert.equal(flights[0][4], 1);
  assert.equal(flights.at(-1)[5], N_TREADS);
  for (const [x0, z0, x1, z1, first, last] of flights) {
    const height = stairHeight((x0 + x1) / 2, (z0 + z1) / 2);
    assert.ok(height !== null && height >= floor + riser * first && height <= floor + riser * last);
  }
});

test('current door pose changes exported visibility without changing glass identity', () => {
  const w = world(), closed = windowDaylight(w);
  w.doors[0].t = 1;
  const open = windowDaylight(w);
  assert.deepEqual(open.sources.map(s => s.id), closed.sources.map(s => s.id));
  assert.notDeepEqual(open.sources[0].reach, closed.sources[0].reach);
  assert.equal(open.snapshot.doors[0].t, 1);
});

test('missing world or non-finite transmission fails instead of inventing default snapshot data', () => {
  assert.throws(() => windowDaylight({}), /complete L1007/);
  const w = world();
  w.blinds.list[0].cover = NaN;
  assert.throws(() => windowDaylight(w), /non-finite/);
});

test('visit regions keep separate world bounds and export their own door occlusion', () => {
  const w = world();
  const visit = (id, ox, floor) => ({
    id, ox, oz: 0, doors: [], t: 0,
    box: { x0: ox, x1: ox + 10, z0: 0, z1: 20 },
    levels: [{ floor, ceiling: 3, top: floor + 3, rect: { x0: 0, x1: 10, z0: 0, z1: 20 } }],
    openings: [{ north: [{ win: {}, x0: 2, x1: 4, y0: floor + 0.8, y1: floor + 2, glass: 0.1, inner: 0.4 }], south: [] }],
    walls: [[]],
    doorSegments() { return this.t ? [] : [[ox, 3, ox + 10, 3]]; },
  });
  w.units = [visit('L1004', -24, 0), visit('L1201', -41, 6.4)];
  const closed = windowDaylight(w);
  const [first, second] = closed.visitRegions;
  assert.equal(first.region, 'L1004');
  assert.equal(second.region, 'L1201');
  assert.equal(first.box.x0, -24);
  assert.equal(second.box.x0, -41);
  assert.equal(first.sources[0].x, -21);
  assert(Math.abs(second.sources[0].y - 7.8) < 1e-12);
  assert.equal(first.sources[0].pass, 1);
  assert.equal(second.sources[0].pass, 1);
  assert.deepEqual(first.sources[0].blindIds, []);
  assert.equal(first.sources[0].reach.length, WINDOW_LIGHT.rays);
  assert.notEqual(first.sources[0].id, second.sources[0].id);
  w.units[0].t = 1;
  const open = windowDaylight(w);
  assert.deepEqual(open.sources, closed.sources);
  assert.deepEqual(open.visitRegions[1], second);
  assert.equal(open.visitRegions[0].sources[0].id, first.sources[0].id);
  assert(Math.max(...open.visitRegions[0].sources[0].reach) > Math.max(...first.sources[0].reach));
});
