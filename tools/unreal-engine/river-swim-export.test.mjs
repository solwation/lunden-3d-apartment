import assert from 'node:assert/strict';
import test from 'node:test';
import { FISHING, SWIM, WALK } from '../../src/config.js';
import { deckAt, riverAt, waterYAt } from '../../src/riverbridge.js';
import { slopeAt, surfaceY, swimWater } from '../../src/farwalk.js';
import { swimVelocity } from '../../src/swim.js';
import { riverSwimMeasurements } from './export-river-swim.js';
import { unrealToWeb } from './coordinates.mjs';

const rows = riverSwimMeasurements();
const points = fraction => rows.startCm.map((v, k) => v + (rows.endCm[k] - v) * fraction);
const across = (point, distance) => unrealToWeb(point.map((v, k) => v + rows.crossStream[k] * distance));

test('the existing river gives the exported centre, wet strip and a walkable dry exit on each bank', () => {
  for (let i = 0; i <= 20; i++) {
    const point = points(i / 20);
    const [x, y, z] = unrealToWeb(point);
    const current = swimVelocity(0, 0, 0, riverAt(x, z));
    assert.ok(Math.abs(y - waterYAt(x, z)) < .00015);
    assert.deepEqual(rows.downstream.map((n, k) => n * SWIM.current).slice(0, 2), [current.x, current.z]);
    for (const [k, sign] of [[0, -1], [1, 1]]) {
      const [wetX, , wetZ] = across(point, sign * (rows.wetHalfCm - 2));
      assert.ok(swimWater(wetX, wetZ));
      const [bankX, , bankZ] = across(point, sign * rows.bankOffsetCm[k]);
      assert.ok(!swimWater(bankX, bankZ));
      assert.equal(deckAt(bankX, bankZ), null);
      assert.ok(surfaceY(bankX, bankZ, y) >= y + WALK.bankDry);
      assert.ok(slopeAt(bankX, bankZ, y).s <= WALK.maxSlope * WALK.slideOut);
      assert.ok(rows.bankOffsetCm[k] - rows.wetHalfCm < rows.exitReachCm);
    }
  }
});

test('the local swim reach leaves the fishing rods and the road deck outside the swim controller', () => {
  const start = rows.startCm;
  const span = (p) => rows.downstream.reduce((sum, a, i) => sum + a * (p[i] - start[i]), 0);
  assert.ok(span([100 * FISHING.home.x, 100 * FISHING.home.z, 0]) > span(rows.endCm));
  for (const [x, z] of [[23.8, 109.4], [23.8, 121]]) {
    assert.notEqual(deckAt(x, z), null);
    assert.ok(span([x * 100, z * 100, 0]) > span(rows.endCm));
  }
  assert.equal(rows.entryDepthCm, WALK.waterDepth * 100);
  assert.equal(rows.eyeCm, SWIM.eye * 100);
  assert.equal(rows.strokeCmPerSec, SWIM.speed * 100);
});

// #3335: the whole river as a chain of pieces, two reaches either side of the road and GC bridges
const chain = rows.chain;
const web = p => unrealToWeb(p);
const frame = piece => {
  const [ax, , az] = web(piece.a), [bx, , bz] = web(piece.b), len = Math.hypot(bx - ax, bz - az);
  return { ax, az, bx, bz, len, nx: -(bz - az) / len, nz: (bx - ax) / len };
};

test('the chain runs the whole walkable river in two reaches, joined piece to piece', () => {
  const heads = chain.filter(p => p.head).length, tails = chain.filter(p => p.tail).length;
  assert.equal(heads, 2);
  assert.equal(tails, 2);
  assert.ok(chain.length > 100);
  for (let i = 1; i < chain.length; i++) {
    if (chain[i].head) { assert.ok(chain[i - 1].tail); continue; }
    assert.deepEqual(chain[i].a, chain[i - 1].b);
  }
  let length = 0;
  for (const piece of chain) {
    const f = frame(piece);
    assert.ok(f.len > .1 && f.len <= 5.001, `piece length ${f.len}`);
    length += f.len;
  }
  assert.ok(length > 550, `swimmable length ${length}`);
  // the reference reach lies on the chain
  const cover = p => chain.some(piece => {
    const f = frame(piece), [x, , z] = web(p);
    const t = ((x - f.ax) * (f.bx - f.ax) + (z - f.az) * (f.bz - f.az)) / (f.len * f.len);
    return t >= -1e-6 && t <= 1 + 1e-6 && Math.abs((x - f.ax) * f.nx + (z - f.az) * f.nz) < .05;
  });
  assert.ok(cover(rows.startCm) && cover(rows.endCm));
});

test('every piece is the web water, with a dry walkable exit on each bank and no bridge deck over it', () => {
  for (const piece of chain) {
    const f = frame(piece);
    for (const end of [piece.a, piece.b]) {
      const [x, y, z] = web(end);
      assert.ok(Math.abs(y - waterYAt(x, z)) < .00015);
    }
    // a bank without a dry spot straight across (an inner bend) has none (0); the other bank always has one
    assert.ok(piece.wetCm.every(w => w > 0) && piece.bankCm.some(b => b > 0));
    assert.ok(piece.bankCm.every((b, k) => !b || (b > piece.wetCm[k] && b - piece.wetCm[k] < rows.exitReachCm)));
    for (const alpha of [0, .5, 1]) {
      const x = f.ax + (f.bx - f.ax) * alpha, z = f.az + (f.bz - f.az) * alpha, y = waterYAt(x, z);
      assert.ok(swimWater(x, z));
      assert.equal(deckAt(x, z), null);
      for (const [k, sign] of [[0, -1], [1, 1]]) {
        const wet = (piece.wetCm[k] - 2) / 100, bank = piece.bankCm[k] / 100;
        assert.ok(swimWater(x + sign * wet * f.nx, z + sign * wet * f.nz), `wet at ${x.toFixed(1)}, ${z.toFixed(1)}`);
        if (alpha === .5 || !piece.bankCm[k]) continue; // (the exit is checked straight across both ends)
        const bx = x + sign * bank * f.nx, bz = z + sign * bank * f.nz;
        assert.equal(deckAt(bx, bz), null);
        assert.ok(!swimWater(bx, bz));
        assert.ok(slopeAt(bx, bz, y).s <= WALK.maxSlope * WALK.slideOut);
        assert.ok(surfaceY(bx, bz, y) >= y + WALK.bankDry - .02, `dry bank at ${bx.toFixed(1)}, ${bz.toFixed(1)}`);
      }
    }
  }
});

test('the road and GC bridges are left out and the timber footbridge is swum under', () => {
  const near = (x, z) => chain.some(piece => {
    const f = frame(piece), t = ((x - f.ax) * (f.bx - f.ax) + (z - f.az) * (f.bz - f.az)) / (f.len * f.len);
    return t >= 0 && t <= 1 && Math.abs((x - f.ax) * f.nx + (z - f.az) * f.nz) <= Math.max(...piece.wetCm) / 100;
  });
  for (const [x, z] of [[23.8, 121], [17.9, 123.8], [23.8, 109.4]]) assert.ok(!near(x, z));
  assert.ok(near(-127.5, 205.6));
});
