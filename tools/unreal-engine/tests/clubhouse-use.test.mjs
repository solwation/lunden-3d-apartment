import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMPUTER_MEDIA, PLAYROOM } from '../../../src/config.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { clubhouseUseMeasurements } from '../export-clubhouse-use.js';
import { validate } from '../json-schema.mjs';
import { importClosure } from '../sources.mjs';

const use = clubhouseUseMeasurements(), house = clubhouseMeasurements();
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));

test('#2676: the clubhouse use export follows the web seats and disco rules and is an export source', () => {
  assert.deepEqual(validate(use, schema.properties.interaction.properties.clubhouseUse, schema), []);
  for (const src of ['tools/unreal-engine/export-clubhouse-use.js', 'src/clubhouseseats.js']) assert(importClosure().includes(src), src);
  const { seat } = PLAYROOM.furniture.cinema;
  assert.equal(use.seats.length, seat.rowX.length * seat.z.length + COMPUTER_MEDIA.stations.filter((s) => s.clubhouse).length);
  assert.equal(new Set(use.seats.map((s) => s.item)).size, use.seats.length);
  assert(use.seats.every((s) => s.kind === 'sit' && s.item.startsWith('clubhouse:')));
  // every seat's eye is the measured seat height plus REST.sitEye above the clubhouse floor
  for (const s of use.seats) assert(s.eye.unreal[2] > use.sitEye && s.eye.unreal[2] < use.sitEye + 60, s.name);
  const role = (r) => house.boxes.find((b) => b.role === r), mid = (b) => b.min.map((v, i) => (v + b.max[i]) / 2);
  const near = (a, b, tol = 1) => a.every((v, i) => Math.abs(v - b[i]) <= tol);
  assert(near(use.disco.picks[0].center, mid(role('discoSwitch'))));
  assert(near(use.disco.picks[1].center, mid(role('discoBall'))));
  assert(house.ceilingLights.some((l) => near(l.at, use.disco.biljardLamp, 0)), 'the BILJARD ceiling lamp is one of the exported lights');
  assert.equal(use.disco.initiallyOn, true);
  assert(use.disco.lampScale.on < 0.2 && use.disco.panelScale.on < 0.2);
});
