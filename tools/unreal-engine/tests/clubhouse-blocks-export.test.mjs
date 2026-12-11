import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BLOCKS, COMPUTER_MEDIA, computerViewer } from '../../../src/config.js';
import { BlocksGame, COLORS, KICKS } from '../../../src/blocks.js';
import { clubhouseBlocksMeasurements } from '../export-clubhouse-blocks.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { unrealToWeb } from '../coordinates.mjs';
import { validate } from '../json-schema.mjs';
import { importClosure } from '../sources.mjs';

const spec = clubhouseBlocksMeasurements();
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));

test('exports one physical Lime screen and an approachable route in the measured SPEL room', () => {
  assert.deepEqual(validate(spec, schema.properties.interaction.properties.clubhouseBlocks, schema), []);
  const { desk } = COMPUTER_MEDIA;
  assert.equal(spec.screen.yaw, 0);
  assert.deepEqual(spec.screen.sizeCm, [desk.monitorWidth * 100, desk.monitorHeight * 100]);
  assert(computerViewer(spec.station, unrealToWeb(spec.screen.approach)));
  const monitor = spec.boxes.find(box => box.role === 'limeMonitor');
  assert(spec.screen.centre[0] > monitor.max[0]);
  const boxAt = (box, [x, y]) => x >= box.min[0] && x <= box.max[0] && y >= box.min[1] && y <= box.max[1];
  assert(!spec.boxes.some(box => boxAt(box, spec.screen.approach)));
  assert(!clubhouseMeasurements().boxes.some(box => box.role === 'wall' && boxAt(box, spec.screen.approach)));
  const closure = importClosure();
  assert(closure.includes('tools/unreal-engine/export-clubhouse-blocks.js'));
  assert(closure.includes('src/blocks.js'));
});

test('#2693: exports every clubhouse computer with an approachable screen in front of its exported monitor', () => {
  const clubhouse = COMPUTER_MEDIA.stations.filter((s) => s.clubhouse);
  assert.deepEqual(spec.stations.map((s) => s.station), clubhouse.map((s) => s.id));
  assert.deepEqual(spec.stations[0].screen, spec.screen);
  const walls = clubhouseMeasurements().boxes.filter((box) => box.role === 'wall' || box.role === 'gamingDesk');
  const boxAt = (box, [x, y]) => x >= box.min[0] && x <= box.max[0] && y >= box.min[1] && y <= box.max[1];
  for (const s of spec.stations) {
    const web = clubhouse.find((c) => c.id === s.station);
    assert.equal(s.label, web.name);
    assert.equal(s.accent, Number.parseInt(web.color.slice(1), 16));
    assert.deepEqual(s.screen.sizeCm, [COMPUTER_MEDIA.desk.monitorWidth * 100, COMPUTER_MEDIA.desk.monitorHeight * 100]);
    assert(computerViewer(s.station, unrealToWeb(s.screen.approach)), s.station);
    assert(!walls.some((box) => boxAt(box, s.screen.approach)), s.station);
    if (s.station === 'pc-lime') continue;
    // (in front of the exported off-glass `gamingScreen`, by a few millimetres)
    const glass = clubhouseMeasurements().boxes.filter((box) => box.role === 'gamingScreen')
      .find((box) => Math.abs((box.min[1] + box.max[1]) / 2 - s.screen.centre[1]) < 1 && Math.abs(box.min[0] - s.screen.centre[0]) < 5);
    const facing = Math.sign(s.screen.approach[0] - s.screen.centre[0]);
    const face = facing > 0 ? glass.max[0] : glass.min[0];
    assert((s.screen.centre[0] - face) * facing > 0 && Math.abs(s.screen.centre[0] - face) < 1, `${s.station} ${face}`);
  }
});

test('exports the same rotations, colours, kicks and scoring data as the playable web game', () => {
  const { pieces, kicks, ...tuning } = spec.rules;
  assert.deepEqual(tuning, BLOCKS);
  assert.deepEqual(kicks, KICKS);
  const game = new BlocksGame(() => .5);
  for (const piece of pieces) {
    game.start();
    game.next = piece.id;
    game.spawn();
    assert.equal(piece.colour, Number.parseInt(COLORS[piece.id].slice(1), 16));
    for (const shape of piece.turns) {
      assert.deepEqual(shape, game.piece.cells);
      assert.equal(game.rotate(), piece.id !== 'O');
    }
    const rows = game.hard();
    assert(rows > 0);
    assert.equal(game.result().score, rows * BLOCKS.hardDrop);
  }
});
