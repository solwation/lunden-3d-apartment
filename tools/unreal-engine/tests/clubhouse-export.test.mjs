import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMPUTER_MEDIA, COURTYARD, PLAYROOM, PLAYER } from '../../../src/config.js';
import { clubhouseLayout, clubhouseWallBoxes } from '../../../src/clubhousefinish.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { validate } from '../json-schema.mjs';
import { importClosure } from '../sources.mjs';

const model = clubhouseMeasurements();
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));

test('the standard export measures all clubhouse rooms, furniture, signs and shared-world coordinates', () => {
  assert.deepEqual(validate(model, schema.properties.interaction.properties.clubhouse, schema), []);
  const closure = importClosure();
  for (const src of [
    'tools/unreal-engine/export-clubhouse.js',
    'src/clubhousefinish.js',
    'src/billiardphysics.js',
    'src/clubhouseexit.js',
    'src/posterlayout.js',
  ]) {
    assert(closure.includes(src), `expected ${src} in export closure`);
  }
  assert.equal(model.boxes.filter(part => part.role === 'wall').length, clubhouseWallBoxes(clubhouseLayout()).length);
  assert.equal(model.boxes.filter(part => part.role === 'chairSeat').length,
    PLAYROOM.furniture.cinema.seat.rowX.length * PLAYROOM.furniture.cinema.seat.z.length);
  assert.equal(model.boxes.filter(part => part.role === 'billiardBall').length, 16);
  assert.equal(model.boxes.filter(part => part.role === 'billiardCue').length, PLAYROOM.billiards.cueRack.count);
  assert.equal(model.boxes.filter(part => part.role === 'pcCase').length,
    COMPUTER_MEDIA.stations.filter(s => s.clubhouse).length);
  assert.equal(model.boxes.filter(part => part.role === 'gamingDesk').length,
    COMPUTER_MEDIA.stations.filter(s => s.clubhouse && s.id !== 'pc-lime').length);
  assert.equal(model.boxes.filter(part => part.role === 'gamingChairSeat').length,
    COMPUTER_MEDIA.stations.filter(s => s.clubhouse).length);
  assert(model.boxes.some(part => part.role === 'popcornCart'));
  assert(model.boxes.some(part => part.role === 'popcornBin'));
  assert(model.boxes.some(part => part.role === 'djPodium' && part.blocks && part.max[2] <= PLAYER.stepUp * 100));
  assert(model.boxes.some(part => part.role === 'discoBall' && part.shape === 'sphere'));
  assert(model.boxes.some(part => part.role === 'billiardTable' && part.blocks));
  model.boxes.forEach(part => assert(part.min.every((pos, axis) => pos < part.max[axis]), part.role));
  const [outsideX, outsideY] = model.outside;
  assert.equal(outsideX, (COURTYARD.playhouse.x0 + COURTYARD.playhouse.x1) * 50);
  assert.equal(outsideY, (COURTYARD.playhouse.z0 - PLAYROOM.outside) * 100);
  assert.equal(model.entrance.center[1], Math.round((COURTYARD.playhouse.z0 - .12) * 100));
  assert.equal(model.arrived[0], PLAYROOM.x * 100);
  assert.equal(model.arrived[1], PLAYROOM.z * 100 + (PLAYROOM.d / 2 - PLAYROOM.standOff) * 100);
  assert.deepEqual(model.signs.map(s => s.text), ['POPCORN', 'NÖDUTGÅNG', 'NÖDUTGÅNG', 'NÖDUTGÅNG', 'NÖDUTGÅNG']);
  // #2988: the hall's LET'S PLAY! / BIO / BILJARD / SPEL and the walls' GAME ON / SPEL PÅ / 8-BALL are baked neon panels now
  assert.deepEqual(model.panels.filter(p => p.kind === 'neon').map(p => p.texture).sort(), [
    'HallSign0', 'HallSign1', 'HallSign2', 'HallSign3', 'NeonSign_biljard', 'NeonSign_spel', 'NeonSign_spelpa',
  ]);
});

test('the measured clubhouse keeps the hall, all three rooms, DJ podium step-up and return path clear of blocking geometry', () => {
  // Obstacles above step-up height block walking; the 20 cm DJ podium is a walkable step-up surface (PLAYER.stepUp = 45 cm).
  const obstacles = model.boxes.filter(b => b.blocks && b.min[2] < PLAYER.headroom * 100 && b.max[2] > PLAYER.stepUp * 100);
  const playerRadius = PLAYER.radius * 100;
  const clear = (x, y) => obstacles.every(({ min, max }) => {
    const dx = Math.max(min[0] - x, 0, x - max[0]), dy = Math.max(min[1] - y, 0, y - max[1]);
    return Math.hypot(dx, dy) >= playerRadius;
  });
  const checkRoute = (waypoints) => {
    for (let i = 1; i < waypoints.length; i++) {
      const [a, b] = [waypoints[i - 1], waypoints[i]];
      for (let step = 0; step <= 100; step++) {
        const t = step / 100;
        const [x, y] = a.map((v, axis) => v + (b[axis] - v) * t + [PLAYROOM.x, PLAYROOM.z][axis] * 100);
        assert(clear(x, y), `blocked walking clearance near ${x},${y}`);
      }
    }
  };
  // Arrival -> popcorn cart area -> BIO passage, rear aisle & central aisle -> back to hall
  checkRoute([[0, 445], [-560, 350], [-600, 95], [-370, 95], [-370, -160], [-600, -160], [-760, -160], [-760, 95], [-600, 95], [-600, 330]]);
  // Hall -> BILJARD passage -> loop around billiard table -> onto DJ podium behind counter -> back to hall
  checkRoute([[0, 330], [0, 80], [-160, 80], [-160, -400], [60, -400], [60, -488], [200, -488], [60, -488], [60, -360], [160, -340], [160, 80], [0, 80], [0, 330]]);
  // Hall -> SPEL passage -> central aisle past all four gaming stations -> back to hall -> exit door
  checkRoute([[0, 330], [600, 330], [600, 80], [600, -400], [600, 80], [600, 330], [0, 330], [0, 445]]);
  assert(!clear(PLAYROOM.x * 100 - 485, PLAYROOM.z * 100 + PLAYROOM.clubhouse.front * 100),
    'the route must be through the opening, not through the partition');
  assert(!clear(PLAYROOM.x * 100, PLAYROOM.z * 100 + PLAYROOM.billiards.z * 100),
    'the billiard table centre must block walking');
  assert(!clear(PLAYROOM.x * 100 + PLAYROOM.dj.x * 100, PLAYROOM.z * 100 + PLAYROOM.dj.z * 100),
    'the DJ counter must block walking');
});

test('#3096: what the web draws unlit in its poster mesh glows with the web\'s own colour', async () => {
  const { Color } = await import('three'), { clubhouseLedPieces } = await import('../../../src/clubhouseleds.js');
  const web = new Set(clubhouseLedPieces().map((p) => p.color.getHex())), hexes = model.boxes.filter((b) => b.role.startsWith('spelHex'));
  assert(hexes.length > 40 && hexes.every((b) => b.emissive && web.has(b.colour)), 'every hexagon row is unlit in a colour of src/clubhouseleds.js');
  const lit = model.ceilingLights.filter((l) => l.diffuser), level = (c) => new Color(c).r; // (0xfff6dc: red is 1)
  assert.deepEqual(lit.map((l) => Math.round(level(l.panel) * 100) / 100).sort(), [.22, .55, 1, 1, 1, 1], 'the panels have PLAYROOM.zones.panel\'s levels');
});

test('#3027: the DJ mixer is a thin plate under its faders, and the clubhouse metals are the web\'s', () => {
  const plate = model.boxes.find(part => part.role === 'djMixer'), panel = model.boxes.find(part => part.role === 'djPanel');
  assert.ok(plate.min[2] >= panel.max[2] - .01 && plate.max[2] > plate.min[2], 'on the panel');
  assert.ok(plate.max[2] - panel.max[2] < .15, 'under the labels (build_dj.py LIFT)');
  const python = readFileSync(new URL('../python/build_clubhouse.py', import.meta.url), 'utf8'), A = PLAYROOM.appearance;
  for (const colour of ['0xb8874d', '0x8b9099']) {
    const [, metal, rough] = python.match(new RegExp(`${colour}: \\(([.\\d]+), ([.\\d]+)\\)`));
    assert.deepEqual([+metal, +rough], [A.metalness, A.metalRoughness]);
  }
});
