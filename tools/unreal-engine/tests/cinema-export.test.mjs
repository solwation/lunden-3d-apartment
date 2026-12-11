import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PLAYROOM } from '../../../src/config.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { CINEMA_SUGGESTIONS, cinemaMeasurements } from '../export-cinema.js';
import { validate } from '../json-schema.mjs';
import { importClosure } from '../sources.mjs';

const model = cinemaMeasurements();
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));
const inside = (p, box) => p.every((v, i) => v >= box.min[i] - .01 && v <= box.max[i] + .01);

test('#2677: the cinema export validates and is part of the export closure', () => {
  assert.deepEqual(validate(model, schema.properties.interaction.properties.cinema, schema), []);
  assert(importClosure().includes('tools/unreal-engine/export-cinema.js'));
});

test('#2677: the screen and the poster faces lie in the BIO in front of the exported screen box and poster faces', () => {
  const club = clubhouseMeasurements();
  assert(inside(model.screen.centre, model.room));
  assert.equal(model.screen.yaw, 0); // faces east into the salon
  const box = club.boxes.find((b) => b.role === 'screen');
  assert(model.screen.centre[0] > box.max[0], 'the picture is in front of the screen box');
  assert.deepEqual(model.canvas, [512, Math.round(512 * PLAYROOM.furniture.tv.h / PLAYROOM.furniture.tv.w)]);
  const faces = club.boxes.filter((b) => b.role === 'cinemaPosterFace');
  assert.equal(model.posters.length, PLAYROOM.cinemaPosters.spots.length);
  assert.equal(faces.length, model.posters.length);
  model.posters.forEach((p, i) => {
    assert(inside(p.centre, model.room), `poster ${i} in the BIO`);
    const f = faces[i], mid = f.min.map((v, k) => (v + f.max[k]) / 2);
    assert(Math.hypot(mid[0] - p.centre[0], mid[1] - p.centre[1], mid[2] - p.centre[2]) < 2, `poster ${i} on its exported face`);
  });
});

test('#2677: the dialog suggestions are the web dialog buttons', () => {
  const html = readFileSync(new URL('../../../index.html', import.meta.url), 'utf8');
  const nav = /<nav class="cinema-suggestions"[^>]*>([\s\S]*?)<\/nav>/.exec(html)[1];
  const web = [...nav.matchAll(/data-query="([^"]+)">([^<]+)</g)].map(([, query, label]) => ({ query, label: label.replace('&amp;', '&') }));
  assert.deepEqual(CINEMA_SUGGESTIONS.map(({ query, label }) => ({ query, label })), web);
  assert.equal(model.search.defaultQuery, 'animerad kortfilm');
});
