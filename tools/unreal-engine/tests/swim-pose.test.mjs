// #2707: swim-pose.json is current and says what BP_LundenPeer and ABP_LundenAvatar rely on (src/avatar.js, src/ghosts.js).
//   node --test tools/unreal-engine/tests/swim-pose.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../swim-pose.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../swim-pose.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('four looping clips, each a whole number of its motions long', () => {
  const by = Object.fromEntries(C.clips.map((c) => [c.name, c]));
  assert.deepEqual(Object.keys(by).sort(), ['diveStroke', 'diveTread', 'stroke', 'tread']);
  for (const c of C.clips) {
    const cycles = c.stroke ? [C.strokeHz, 2.2] : [0.55, 0.88]; // stroke + kick; sculling + the slow kick (SWIM.avatar)
    for (const hz of cycles) assert.ok(Math.abs(hz * c.seconds - Math.round(hz * c.seconds)) < 1e-6, `${c.name} ${hz} Hz`);
  }
});

test('the water line: treading highest, a diver lowest, each nearly constant through its clip', () => {
  const by = Object.fromEntries(C.clips.map((c) => [c.name, c]));
  assert.ok(by.tread.line > by.stroke.line && by.stroke.line > by.diveStroke.line);
  for (const c of C.clips) assert.ok(c.lineRange[1] - c.lineRange[0] < 0.02, c.name);
  assert.equal(C.probe.waterDepth, 0.15);
});

test('#3036: the stroke, its clips, the tempo clamp and the mask', () => {
  assert.deepEqual(C.kicks.map((k) => k.name), ['kick', 'diveKick']);
  for (const k of C.kicks) assert.equal(k.seconds, C.kick.time);
  // the stroke only shows when the speed through the water jumps over what the ordinary stroke ever gives (SWIM.speed)
  assert.ok(C.kick.over > C.speed && C.kick.jump > 0 && C.kick.again < C.kick.pause);
  assert.deepEqual(C.rate, [0.6, 1.4]);
  assert.ok(C.mask.front > C.mask.back && C.mask.w > 0 && C.mask.strap > 0);
});
