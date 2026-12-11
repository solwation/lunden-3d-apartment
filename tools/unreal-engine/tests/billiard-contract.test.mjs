import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { PLAYROOM as R } from '../../../src/config.js';
import { BilliardRules } from '../../../src/billiardrules.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';

const root = new URL('../../../', import.meta.url);
const contract = JSON.parse(readFileSync(new URL('tools/unreal-engine/billiard-contract.json', root), 'utf8'));

test('#2679: the billiard contract is current with the web game', () => {
  execFileSync(process.execPath, ['tools/unreal-engine/billiard-contract.mjs', '--check'], { cwd: root });
});

test('#2679: the contract table and board sit on the exported clubhouse table, balls and board', () => {
  const house = clubhouseMeasurements(), mid = (b) => b.min.map((v, i) => (v + b.max[i]) / 2);
  const balls = house.boxes.filter((b) => b.role === 'billiardBall').map(mid);
  const { centre, axisX, axisZ, heightCm } = contract.table;
  contract.rack.forEach(([tx, tz], i) => {
    const at = [0, 1].map((k) => centre[k] + axisX[k] * tx + axisZ[k] * tz);
    assert(Math.hypot(at[0] - balls[i][0], at[1] - balls[i][1]) < 0.5, `ball ${i}`);
    assert(Math.abs(balls[i][2] - heightCm - contract.constants.ballR * 100) < 0.5, `ball ${i} height`);
  });
  const face = mid(house.boxes.find((b) => b.role === 'billiardBoardFace'));
  assert(Math.abs(face[1] - contract.board.face[1]) < 0.5 && Math.abs(face[2] - contract.board.face[2]) < 0.5);
  assert(contract.board.face[0] - face[0] > 0 && contract.board.face[0] - face[0] < 1, 'the text sits just in front of the face');
  assert.equal(house.boxes.filter((b) => b.role === 'billiardCue').length, R.billiards.cueRack.count);
});

test('#2679: the scripted round covers groups, a foul, a kept turn and a win, and the rules restart', () => {
  const s = contract.round.strokes;
  assert.deepEqual(s.map((x) => x.turn), [0, 1, 1, 1]);
  assert.deepEqual(s.at(-1).players, [1, 1]);
  assert.equal(s.at(-1).winner, 0);
  const rules = new BilliardRules('eight');
  assert.equal(rules.message, 'Spelare 1 inleder');
  assert.equal(new BilliardRules('free').message, 'Skjut fritt');
});
