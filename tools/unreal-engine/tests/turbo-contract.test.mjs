// #2835: Node contract test locking tools/unreal-engine/turbo-contract.json to src/turbo.js, src/config.js, src/cups.js and music/.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../..');
const contractPath = path.join(root, 'tools/unreal-engine/turbo-contract.json');
const exporterPath = path.join(root, 'tools/unreal-engine/export-turbo.mjs');

test('turbo-contract.json matches current web sources (--check)', () => {
  const out = execFileSync(process.execPath, [exporterPath, '--check'], { cwd: root, encoding: 'utf8' });
  assert.match(out, /LUNDEN_TURBO_CONTRACT_OK/);
});

test('#3443: cups.js may change its mug, but not how a sip counts', () => {
  // The exporter reads the real tree, so run it on a copy of the few files it needs.
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'turbo-'));
  try {
    for (const rel of ['src', 'index.html', 'tools/unreal-engine/audio-params.json', 'tools/unreal-engine/contract-sources.mjs',
      'tools/unreal-engine/export-turbo.mjs', 'tools/unreal-engine/turbo-contract.json']) fs.cpSync(path.join(root, rel), path.join(tmp, rel), { recursive: true });
    const cups = path.join(tmp, 'src/cups.js'), text = fs.readFileSync(cups, 'utf8');
    const check = (changed) => {
      assert.notEqual(changed, text);
      fs.writeFileSync(cups, changed);
      return spawnSync(process.execPath, [path.join(tmp, 'tools/unreal-engine/export-turbo.mjs'), '--check'], { encoding: 'utf8' }).status;
    };
    assert.equal(check(text + '\n// another mug\n'), 0);
    assert.equal(check(text.replace('dt * 1.6)', 'dt * 2)')), 1, 'the sip rate');
    assert.notEqual(check(text.replace('Math.min(C.sip, this.fill)', 'Math.min(2 * C.sip, this.fill)')), 0, 'the coffee in a sip');
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});

test('turbo-contract.json locks threshold, window, speeds, duration, FOV and audio track', () => {
  const c = JSON.parse(fs.readFileSync(contractPath, 'utf8'));
  assert.equal(c.formatVersion, 1);
  assert.equal(c.kind, 'lunden-turbo-contract');
  assert.equal(c.turbo.cups, 3);
  assert.equal(c.turbo.window, 300);
  assert.equal(c.turbo.seconds, 120);
  assert.equal(c.turbo.max, 240);
  assert.equal(c.turbo.extend, 1);
  assert.equal(c.turbo.speed, 1.8);
  assert.equal(c.turbo.fov, 6);
  assert.equal(c.turbo.ending, 5);
  assert.equal(c.turbo.endingRate, 1.25);
  assert.equal(c.turbo.label, 'Kaffeturbo!');
  assert.equal(c.cup.sipsForTurbo, 15);
  assert.equal(c.player.speedsCm.normal.walk, 160);
  assert.equal(c.player.speedsCm.turbo.walk, 288);
  assert.equal(c.player.speedsCm.normal.run, 320);
  assert.equal(c.player.speedsCm.turbo.run, 576);
  assert.equal(c.player.speedsCm.normal.runOutdoor, 480);
  assert.equal(c.player.speedsCm.turbo.runOutdoor, 864);
  assert.equal(c.player.speedsCm.normal.crouch, 80);
  assert.equal(c.player.speedsCm.turbo.crouch, 144);
  assert.ok(c.player.fovDeg.turboHorizontal > c.player.fovDeg.normalHorizontal);
  // The studio recording referenced by MUSIC.game[0] exists on disk.
  for (const rel of c.track.files) {
    assert.ok(fs.existsSync(path.join(root, rel)), `missing turbo music file ${rel}`);
  }
  // Fixtures confirm threshold, window expiry, extension/cap, easing and restart.
  assert.equal(c.fixtures.threshold.after14.active, false);
  assert.equal(c.fixtures.threshold.after15.active, true);
  assert.equal(c.fixtures.threshold.after15.left, 120);
  assert.equal(c.fixtures.windowExpiry.afterTwoFresh.active, false);
  assert.equal(c.fixtures.windowExpiry.afterThirdFresh.active, true);
  assert.equal(c.fixtures.extendAndCap.afterOneMore.left, 150);
  assert.equal(c.fixtures.extendAndCap.capped.left, 240);
  assert.equal(c.fixtures.endingAndRestart.beforeEnding.ending, false);
  assert.equal(c.fixtures.endingAndRestart.duringEnding.ending, true);
  assert.equal(c.fixtures.endingAndRestart.ended.active, false);
  assert.equal(c.fixtures.endingAndRestart.oneCupAfter.active, false);
  assert.equal(c.fixtures.endingAndRestart.restarted.active, true);
  assert.equal(c.fixtures.endingAndRestart.restarted.count, 2);
});
