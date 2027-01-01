// #3440: the shared person on a player's figure, headless: node --test tools/avatarhuman3440.test.mjs (three@0.170.0 in node_modules).
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { Avatar } from '../src/avatar.js';
import { AvatarHuman } from '../src/avatarhuman.js';
import { humanRecipe } from '../src/avatarhumanlook.js';
import { human, child, humanFace, skirtHanger } from '../src/foundry-people.js';
import { poseOlof, seatedPose } from '../src/olof.js';
import { avatarLook, defaultFaceLook, AVATAR_HAIRCUTS, AVATAR_SHAPE, SKIN_TONES, HAIR, EYES, TOPS, PANTS, SHOES, makeupFromCode } from '../src/config.js';

const plain = (o = {}) => ({ ...avatarLook('x'), ...defaultFaceLook(), height: 178, bodyBuild: 4, facial: 0, legs: 0, cut: 0, sleeves: 0, style: 0, gender: 0, ...o });
const KINDS = { human, child };

test('a look the release can show has no gaps, and Foundry takes its options', () => {
  let seed = 7; const pick = (list) => list[(seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) % list.length];
  for (let i = 0; i < 14; i++) {
    const style = pick([0, 1, 2, 4]), slider = Object.fromEntries(Object.keys(AVATAR_SHAPE.fields).filter((k) => !['hairLength', 'neck', 'browY'].includes(k)).map((k) => [k, pick([0, 4, 8])]));
    const look = plain({ ...slider, style, haircut: pick([...AVATAR_HAIRCUTS[style].keys()]), skin: pick(SKIN_TONES).c, hair: pick(HAIR), eyes: pick(EYES), top: pick(TOPS), pants: pick(PANTS), shoes: pick(SHOES),
      height: pick([145, 170, 200]), adult: true, gender: pick([0, 1]), bodyBuild: pick([0, 4, 8]), facial: pick([0, 2, 3]), beardCut: pick([0, 1, 2, 3]), noseForm: pick([0, 1, 2, 3]), legs: pick([0, 3, 4]), pattern: pick([0, 1, 2, 3]),
      glasses: pick([0, 1, 2, 3, 4]), phones: pick([0, 1, 2]), necklace: pick([0, 1, 2, 3, 4]), earrings: pick([0, 1, 2, 3, 4]), ring: pick([0, 1, 10]), bracelet: pick([0, 1, 6]), watch: pick([0, 3, 4]), metal: pick([0, 3]), shoeModel: pick([0, 2]) });
    const { kind, options, gaps } = humanRecipe(look);
    assert.deepEqual([kind, gaps], ['human', []]);
    assert.ok(human({ ...options, detail: 'low', meshes: 'merged' }).root);
  }
  const small = humanRecipe(plain({ height: 120, legs: 3 }));
  assert.deepEqual([small.kind, small.gaps], ['child', []]);
  assert.ok(child({ ...small.options, detail: 'low', meshes: 'merged' }).root);
});

test('what it cannot show is named, so that the figure stays local', () => {
  for (const [o, name] of [[{ style: 3 }, 'knitted cap'], [{ hat: 1 }, 'hat'], [{ cut: 1 }, 'tank top'], [{ cut: 2 }, 'hoodie'], [{ cut: 4, outer: 2 }, 'coat'], [{ sleeves: 1 }, 'long-sleeved t-shirt'], [{ legs: 1 }, 'shorts'], [{ legs: 2 }, 'wide trousers'],
    [{ shoeModel: 3 }, 'boots or sandals'], [{ legs: 3, socks: 1 }, 'socks'], [{ ...makeupFromCode(1) }, 'makeup'], [{ hairLength: 8 }, 'hair length'], [{ neck: 0 }, 'neck length'], [{ browY: 8 }, 'brow height'], [{ pattern: 4 }, 'two-tone top'], [{ olofPortrait: true }, 'portrait']]) {
    assert.ok(humanRecipe(plain(o)).gaps.includes(name), name);
  }
  assert.deepEqual(humanRecipe(plain({ cut: 3, outer: 1, sleeves: 1 })).gaps, []); // the jacket
});

const dressed = (o) => {
  const avatar = new Avatar(plain(o)), recipe = humanRecipe(avatar.look), person = avatar.human = new AvatarHuman(avatar, recipe);
  const { root } = KINDS[recipe.kind]({ ...recipe.options, skeleton: 'humanoid', expressions: 'live', detail: 'low', meshes: 'merged' });
  person.attach({ root, face: humanFace(root), skirtHanger, lightShader() {} });
  avatar.update(1, {}); return { avatar, person, root };
};
const at = (o) => o.getWorldPosition(new T.Vector3());
/** The lowest drawn point near each ankle. */
function soles({ root }) {
  const mesh = root.getObjectByName('Figure'), { position } = mesh.geometry.attributes, v = new T.Vector3(); let low = Infinity;
  root.updateMatrixWorld(true); mesh.skeleton.update();
  for (let i = 0; i < position.count; i++) low = Math.min(low, mesh.localToWorld(mesh.getVertexPosition(i, v)).y);
  return low;
}

for (const o of [{ height: 178 }, { height: 200, bodyBuild: 8 }, { height: 150, adult: true, gender: 1 }, { height: 120 }, { height: 100 }]) {
  test(`hands and feet are where the game put them · ${JSON.stringify(o)}`, () => {
    const d = dressed(o), { avatar, root } = d, k = avatar.object.scale.y, bone = (name) => root.getObjectByName(name);
    const close = (limit, label) => {
      avatar.object.updateMatrixWorld(true);
      for (const [s, side] of [['L', 'left'], ['R', 'right']]) {
        const gap = at(bone(side + 'Hand')).distanceTo(at(avatar.bones['hand' + s]));
        assert.ok(gap < limit, `${label} ${side} hand ${gap.toFixed(3)}`);
      }
      for (const b of Object.values(d.person.follow.bones)) assert.ok(b.quaternion.toArray().every(Number.isFinite));
    };
    for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 0, 0] });
    assert.ok(Math.abs(soles(d)) < .02, 'standing ' + soles(d)); close(.03, 'standing');
    for (let i = 0; i < 40; i++) { avatar.update(1 / 30, { speed: 1.4, motionFrame: [0, i * 1.4 / 30, 0] }); assert.ok(soles(d) > -.035 && soles(d) < .05, 'walking ' + soles(d)); }
    const held = { at: [-.15, 1.15, .35], pole: [-.9, -.5, -.3] };
    for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 40 * 1.4 / 30, 0], hands: { R: held } });
    close(.03, 'holding');
    poseOlof(avatar, seatedPose(.45 / k)); close(.05, 'seated');
    const height = new T.Box3().setFromObject(root.getObjectByName('Figure')).max.y; assert.ok(Number.isFinite(height));
    avatar.dispose();
  });
}

test('the face follows, and the suit and a pumped arm bring the local figure back', () => {
  const { avatar, person, root } = dressed({});
  const u = avatar.material.userData.u;
  u.uBlink.value = 1; u.uMouth.value = .6; u.uGaze.value.set(.05, .05); person.sync();
  assert.deepEqual([person.face.get().blink, person.face.get().speech], [1, .6]);
  assert.ok(person.drawn());
  u.uSelfView.value.x = 1; assert.ok(!person.drawn()); u.uSelfView.value.x = 0;
  avatar.setPump(1); assert.ok(!person.drawn() && !root.visible); avatar.setPump(0); assert.ok(person.drawn() && root.visible);
  avatar.dispose(); assert.equal(root.parent, null);
});
