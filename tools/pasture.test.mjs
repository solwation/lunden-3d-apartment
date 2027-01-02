import test from 'node:test';
import assert from 'node:assert/strict';
import { pasture } from '../src/pasture.js';
import { PADDOCK } from '../src/config.js';

const { cell, regrow } = PADDOCK.grass;
const field = () => pasture(-123, 194, 16, 16, cell);
const bytes = Uint8Array.from({ length: 256 }, (_, i) => i);

test('legacy saved grid, byte for byte, through the new save and network formats', () => {
  const saved = { W: 16, H: 16, t: 1000, v: btoa(String.fromCharCode(...bytes)) };
  const host = field(), peer = field();
  assert.ok(host.load(saved, 1000, regrow));
  assert.deepEqual(host.map.bytes, bytes);
  assert.equal(host.save(1000).v, saved.v);
  const packet = host.message();
  assert.equal(packet.t, 'pkg');
  assert.equal(packet.v.length, 256);
  assert.equal(new Set(packet.v).size, 64);
  assert.ok(peer.receive(packet));
  assert.deepEqual(peer.message(), packet);
  for (const [i, value] of peer.map.bytes.entries()) assert.ok(Math.abs(value - i) <= 2);
});

test('reject a bad cell or a wrong grid before touching the pasture', () => {
  const host = field(), visitor = field();
  host.map.load(bytes);
  const good = host.message();
  for (const bad of [{ W: 9 }, { H: 20 }, { v: good.v.slice(1) }, { v: good.v.slice(0, -1) + '?' }]) {
    assert.equal(visitor.receive({ ...good, ...bad }), false);
  }
  for (const bad of [{ W: 9 }, { t: NaN }, { v: '*' }, { v: '' }]) {
    assert.equal(visitor.load({ ...host.save(0), ...bad }, 0, regrow), false);
  }
  assert.ok(visitor.map.bytes.every(v => v === 255));
  assert.equal(visitor.map.version, 0);
});

test('short visits add up, three days restore the field and old growth never cancels a fresh bite', () => {
  let a = field();
  a.map.load(bytes);
  for (let i = 0; i < 18; i++) {
    a.grow(30 * regrow);
    const saved = a.save(1000);
    a = field();
    assert.ok(a.load(saved, 31000, regrow));
  }
  assert.equal(a.map.bytes[0], 1);
  a.grow(72 * 3600 * regrow);
  assert.ok(a.map.bytes.every(v => v === 255));
  assert.ok(a.load(a.save(0), 365 * 86400e3, regrow));
  a.map.cut(-122.25, 194.75, 1.3, 0, { ragged: 0 });
  a.grow(regrow);
  assert.equal(a.map.bytes[0], 0);
});

test('Foundry samples the same texel centres and interpolated positions as the rendered mask', () => {
  const g = field().map;
  g.load(bytes);
  const x = g.x0 + cell * .5, z = g.z0 + cell * .5;
  assert.equal(g.at(x, z), 0);
  assert.equal(g.at(x + cell * .5, z + cell * .5), 8.5 / 255);
  assert.equal(g.at(x + 15 * cell, z + 15 * cell), 1);
});
