import test from 'node:test';
import assert from 'node:assert/strict';

// Browser event hooks and statistics timers as in self2211test.mjs.
globalThis.location ??= { search: '' };
globalThis.addEventListener ??= () => {};
const interval = globalThis.setInterval;
globalThis.setInterval = (...args) => { const t = interval(...args); t.unref(); return t; };
const { Ghosts } = await import('../src/ghosts.js');
globalThis.setInterval = interval;

test('eligibility changes reach the room even with an unchanged position and heading (#3594)', () => {
  const packets = [], events = [], noop = () => {};
  let rc = 1;
  const g = Object.assign(Object.create(Ghosts.prototype), {
    state: () => ({ p: [0,0,0], r: 0, sc: 0, rc }),
    ws: { readyState: 1, send: text => packets.push(JSON.parse(text)) },
    me: 'rider', on: true, active: () => true, breath: { update: noop }, score: () => 0,
    camera: { position: {} }, weapon: noop, track: noop, sendTalk: noop, sendShot: noop,
    updateGazes: noop, updateKisses: noop, updateHugs: noop, others: new Map(), shadows: { update: noop },
    onImpact: m => events.push(m)
  });
  const doc = globalThis.document;
  try {
    globalThis.document = { hidden: false };
    for (rc of [1,2,1,0]) { g.lastSent = -Infinity; g.update(); }
    assert.deepEqual(packets.map(p => p.rc), [1,2,1,undefined]);
    assert.ok(packets.every(p => p.sc === 0 && !('to' in p)));
    const hit = { t: 'impact', driver: true, yaw: 0, dead: false };
    g.message(JSON.stringify({ ...hit, yaw: null }));
    g.message(JSON.stringify({ ...hit, dead: 'false' }));
    g.message(JSON.stringify(hit));
    assert.deepEqual(events, [hit]);
  } finally { globalThis.document = doc; }
});
