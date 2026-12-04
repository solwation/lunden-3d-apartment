import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { FOOTBALL as C } from '../../src/config.js';
import { goalCrossing } from '../../src/footballphysics.js';
import { validate } from './json-schema.mjs';
import { footballMeasurements, exportFootballBall } from './export-football.js';

const schema = name => JSON.parse(readFileSync(new URL(`../../shared/schema/${name}.schema.json`, import.meta.url)));

test('native football shares the web whole-ball goal opening and rolling constants', () => {
  const contract = schema('measurements');
  const spec = footballMeasurements({ ground: () => 2.8 });
  assert.deepEqual(validate(spec, contract.properties.interaction.properties.football, contract), []);
  assert.deepEqual(spec.ball.homeCm, [(C.at[0] - C.reserveSpacing) * 100, C.at[1] * 100, 280]);
  assert.deepEqual(spec.play.speedsCm, C.kick.map(speed => speed * 100));
  assert.equal(spec.play.stepSeconds, C.tickMs / 1000);
  assert.equal(spec.play.decelerationCm, C.friction * 100);

  const side = spec.pitch.goalHalfOpeningCm / 100;
  const line = (spec.pitch.halfLengthCm + spec.ball.radiusCm) / 100;
  for (const sign of [-1, 1]) {
    const from = sign * (line - 0.1), to = sign * (line + 0.1);
    assert.equal(goalCrossing(C, [side - 0.01, from], [side - 0.01, to]), sign === 1 ? 1 : 0);
    assert.equal(goalCrossing(C, [side + 0.01, from], [side + 0.01, to]), null);
  }
});

test('the separate football mesh requests the stock vertex-colour importer', () => {
  const nodeSchema = schema('node-extras');
  const ball = exportFootballBall(1, (material, key) => {
    material.name = key;
    return material;
  });
  const { root, triangles } = ball;
  root.traverse(node => {
    assert.deepEqual(validate(node.userData, nodeSchema), []);
    assert.equal(node.name, node.userData.id);
  });
  const [mesh] = root.children;
  assert.equal(triangles, 180);
  assert.equal(mesh.geometry.attributes.color.count, mesh.geometry.attributes.position.count);
  assert.equal(mesh.geometry.parameters.radius, C.ballR);
  assert.equal(mesh.material.vertexColors, true);
  assert.equal(mesh.userData.noCollision, true);
  assert.match(mesh.material.name, /_vc$/);
  assert.deepEqual(mesh.userData.materialKeys, [mesh.material.name]);
});
