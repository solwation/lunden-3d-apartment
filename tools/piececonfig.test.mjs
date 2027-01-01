// #3484: the shapes a piece of furniture can be given and how they are saved.   node --test tools/piececonfig.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { CONFIG_IDS, configForm, configOf, shownFields, validConfig } from '../src/piececonfig.js';
import { validMaterialChoice } from '../src/materialcatalog.js';
import { FOUNDRY_PARAMETERS } from '../src/foundry-parameters.js';
import { migrateLayout } from '../src/layoutmigrations.js';

const id = (type) => CONFIG_IDS.find((x) => x.startsWith(`f-${type}-`)), sofa = configOf('sofa');

test('the sofa, the armchair, the bunk and the desk are pieces with a form; other ids have none', () => {
  for (const type of ['sofa', 'armchair', 'bunk', 'tillydesk']) assert.equal(configForm(id(type)), configOf(type));
  assert.equal(configForm('f-table-0-1-1-0-0'), undefined);
  assert.equal(validConfig('f-table-0-1-1-0-0', 'width=2.5'), false);
});

test('every field comes from Foundry, inside its limits; the fabric stays in the material library', () => {
  for (const f of sofa.fields) {
    const p = FOUNDRY_PARAMETERS.sofa[f.key]; assert.ok(p, f.key);
    if (f.choices) assert.deepEqual(f.choices.map((c) => c.value), p.enum); else assert.ok(f.min >= p.min && f.max <= p.max && f.min < f.max, f.key);
    assert.notEqual(f.label, f.key, `${f.key} has a Swedish name`);
  }
  assert.ok(!sofa.fields.some((f) => f.key === 'fabric' || f.key === 'detail'));
});

test('only what differs is saved, and it comes back the same', () => {
  const start = sofa.decode('original');
  assert.equal(sofa.encode(start), 'original');
  const values = { ...start, chaise: 'left', width: 2.6, seats: 2, legs: 'black' }, saved = sofa.encode(values);
  assert.equal(saved, 'width=2.6;seats=2;chaise=left;legs=black');
  assert.deepEqual(sofa.decode(saved), values);
  assert.equal(sofa.encode({ ...start, chaise: 'none', chaiseWidth: 1 }), 'chaise=none', 'no width of a chaise that is not there');
  assert.ok(!shownFields(sofa, { ...start, chaise: 'none' }).some((f) => f.key.startsWith('chaiseW') || f.key.startsWith('chaiseD')));
});

test('the bunk keeps the forms saved before', () => {
  const bunk = configOf('bunk');
  for (const c of ['none', 'desktop', 'laptop']) for (let n = 0; n < 8; n++) { const s = `loft-${c}-${n}`; assert.equal(bunk.encode(bunk.decode(s)), s); assert.ok(validConfig(id('bunk'), s)); }
  assert.equal(bunk.encode(bunk.decode('original')), 'original');
});

test("the desk keeps its two saved words", () => {
  const desk = configOf('tillydesk');
  for (const c of ['original', 'corner']) { assert.equal(desk.encode(desk.decode(c)), c); assert.ok(validMaterialChoice(id('tillydesk'), 'variant', c)); }
  for (const c of ['form=corner', 'straight', 'loft-none-0', '']) assert.ok(!validMaterialChoice(id('tillydesk'), 'variant', c), c);
});

test('the shared layout accepts exactly what the form can save', () => {
  const ok = (type, choice) => validMaterialChoice(id(type), 'variant', choice);
  for (const c of ['original', 'chaise=left', 'width=2.4;chaise=none;legs=walnut']) assert.ok(ok('sofa', c), c);
  assert.ok(ok('armchair', 'width=1;legs=black'));
  for (const c of ['', 'chaise=right', 'chaise=up', 'legs=black;width=2.4', 'width=9', 'width=2.401', 'width=2.4;width=2.5', 'fabric=wine', 'chaise=left;', 'toString=1', 'x'.repeat(300), null, 3, { chaise: 'left' }]) assert.equal(!!ok('sofa', c), false, JSON.stringify(c));
  assert.equal(!!ok('sofa', 'width=2;seats=4'), false, 'seats too narrow to sit in');
  assert.equal(!!ok('armchair', 'chaise=left'), false);
  assert.equal(!!ok('sofa', 'loft-none-0'), false);
});

test("#3523: the daybed's pillow end is a saved choice, and Livia's is laid at the window once", () => {
  const key = id('daybed'), form = configOf('daybed'), h = Math.SQRT1_2;
  for (const c of ['original', 'left']) { assert.equal(form.encode(form.decode(c)), c); assert.ok(validMaterialChoice(key, 'variant', c)); }
  assert.ok(!validMaterialChoice(key, 'variant', 'right'));
  const home = (entry, more = {}) => ({ revision: 658, pieces: { [key]: { pos: [0.7, 3.25, 1.7], quat: [0, h, 0, h], revision: 569, ...entry } }, ...more });
  const done = migrateLayout(home());
  assert.deepEqual([done.revision, done.materials[key].variant, done.migrations.daybedHead], [659, { choice: 'left', revision: 659 }, 1]);
  assert.equal(migrateLayout(done), done, 'once');
  for (const other of [home({ pos: [0.66, 3.25, 11.08] }), home({ quat: [0, -h, 0, h] }), home({ stored: true }), home({}, { materials: { [key]: { variant: { choice: 'original', revision: 3 } } } }), { revision: 1, pieces: {} }])
    assert.equal(migrateLayout(other), other);
});
