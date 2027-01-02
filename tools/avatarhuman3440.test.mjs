// #3440: the shared person on a player's figure, headless: node --test tools/avatarhuman3440.test.mjs (three@0.170.0 in node_modules).
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { Avatar } from '../src/avatar.js';
import { AvatarHuman } from '../src/avatarhuman.js';
import { humanRecipe } from '../src/avatarhumanlook.js';
import { human, child, humanFace, skirtHanger, followPose, newTargets } from '../src/foundry-people.js';
import { poseOlof, seasonalOlofLook, seatedPose } from '../src/olof.js';
import { avatarLook, defaultFaceLook, AVATAR_HAIRCUTS, AVATAR_SHAPE, SKIN_TONES, HAIR, EYES, TOPS, PANTS, SHOES, newPlayerLook } from '../src/config.js';
import { wornLook } from '../src/avataroutwear.js';

const plain = (o = {}) => ({ ...avatarLook('x'), ...defaultFaceLook(), height: 178, bodyBuild: 4, facial: 0, legs: 0, cut: 0, sleeves: 0, style: 0, gender: 0, ...o });
const KINDS = { human, child };

test('a look the release can show has no gaps, and Foundry takes its options', () => {
  let seed = 7; const pick = (list) => list[(seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) % list.length];
  for (let i = 0; i < 14; i++) {
    const style = pick([0, 1, 2, 3, 4]), slider = Object.fromEntries(Object.keys(AVATAR_SHAPE.fields).map((k) => [k, pick([0, 4, 8])]));
    const look = plain({ ...slider, style, haircut: pick([0, ...AVATAR_HAIRCUTS[style].keys()]), skin: pick(SKIN_TONES).c, hair: pick(HAIR), eyes: pick(EYES), top: pick(TOPS), pants: pick(PANTS), shoes: pick(SHOES),
      height: pick([145, 170, 200]), adult: true, gender: pick([0, 1]), bodyBuild: pick([0, 4, 8]), facial: pick([0, 1, 2, 3]), beardCut: pick([0, 1, 2, 3]), noseForm: pick([0, 1, 2, 3]), legs: pick([0, 1, 3, 4]), cut: pick([0, 1, 2]), sleeves: pick([0, 1]), hat: pick([0, 0, 1, 2, 3, 4]), pattern: pick([0, 1, 2, 3, 4]),
      glasses: pick([0, 1, 2, 3, 4]), phones: pick([0, 1, 2]), necklace: pick([0, 1, 2, 3, 4]), earrings: pick([0, 1, 2, 3, 4]), ring: pick([0, 1, 10]), bracelet: pick([0, 1, 6]), watch: pick([0, 3, 4]), metal: pick([0, 3]), shoeModel: pick([0, 2]) });
    const { kind, options, gaps } = humanRecipe(look);
    assert.deepEqual([kind, gaps], ['human', []]);
    assert.ok(human({ ...options, detail: 'low', meshes: 'merged' }).root);
  }
  const small = humanRecipe(plain({ height: 120, legs: 3, phones: 1, hat: 1, shoeModel: 2, neck: 0, hairLength: 8, earrings: 1, necklace: 1, watch: 1 }));
  assert.deepEqual([small.kind, small.gaps], ['child', []]);
  assert.ok(child({ ...small.options, detail: 'low', meshes: 'merged' }).root);
});

test('headwear, tops and legs are the ones the player chose', () => {
  const of = (o) => humanRecipe(plain(o)).options;
  assert.deepEqual([0, 1, 2, 3, 4].map((hat) => of({ hat }).hat), ['none', 'cap', 'cap-back', 'knit', 'felt-plain']);
  assert.deepEqual([of({ style: 3 }).hat, of({ style: 3 }).hair, of({ style: 3, hat: 1 }).hat], ['knit', 'short', 'cap']);
  assert.deepEqual([of({ phones: 1 }).headphones, of({ phones: 1, hat: 3 }).headphones], ['over-ear', 'neck']); // the knitted cap among the hairstyles
  assert.deepEqual([of({}).top, of({ sleeves: 1 }).top, of({ cut: 1 }).top, of({ cut: 2 }).top], ['t-shirt', 'long-sleeve', 'tank-top', 'hoodie']);
  assert.deepEqual([of({ legs: 1 }).bottom, of({ pattern: 4 }).pattern, of({ facial: 1 }).beard, of({ facial: 3 }).beard], ['shorts', 'two-tone', 'full-no-moustache', 'full']);
  assert.deepEqual([of({ legs: 2 }).bottom, of({ cut: 3, outer: 1, sleeves: 1 }).jacket, of({ cut: 4, outer: 2, sleeves: 1, watch: 1 }).jacket, of({ cut: 4, outer: 2, watch: 1 }).watch], ['wide', 'zip', 'coat', 'none']);
  assert.deepEqual([of({ hairLength: 0 }).hairLength, of({ hairLength: 8, height: 120 }).hairLength, of({ height: 120, earrings: 1 }).earrings], [-1, 1, 'studs']);
  assert.deepEqual([of({ neck: 8 }).neck, of({ browY: 0 }).browHeight], [1, -1]);
});

test('shoes, socks, make-up and a tall teenager', () => {
  const of = (o) => humanRecipe(plain(o)).options;
  assert.deepEqual([0, 1, 2, 3].map((shoeModel) => of({ shoeModel }).shoeStyle), ['trainers', 'boots', 'leather', 'sandals']);
  assert.deepEqual([of({ legs: 1, socks: 1 }).socks, of({ legs: 3, socks: 2 }).socks, of({ legs: 4, socks: 3 }).socks, of({ legs: 0, socks: 1 }).socks, of({ legs: 2, socks: 1 }).socks], ['white', 'dark', 'grey', 'none', 'none']);
  assert.deepEqual([1, 2, 3, 4].map((lipstick) => of({ lipstick }).lipstick), ['pink', 'red', 'burgundy', 'nude']);
  assert.deepEqual([1, 2, 3].map((eyeMakeup) => of({ eyeMakeup }).eyeMakeup), ['mascara', 'liner', 'mascara-liner']);
  assert.deepEqual([of({ blush: 1 }).blush, of({ blush: 2 }).blush, of({ height: 120, adult: false, lipstick: 1 }).lipstick], ['light', 'strong', undefined]);
  const teen = humanRecipe(plain({ years: 16, height: 178, shoeModel: 3, legs: 1, socks: 1 }));
  assert.deepEqual([teen.kind, teen.gaps, teen.options.height], ['child', [], 1.78]);
  for (const look of [{ legs: 1, socks: 1, shoeModel: 1, lipstick: 2, eyeMakeup: 3, blush: 2, gender: 1 }, { legs: 2, shoeModel: 3, facial: 2, extras: { beard: 2, apron: 3 } }]) assert.ok(human({ ...of(look), detail: 'medium', meshes: 'merged' }).root);
  assert.ok(child({ ...teen.options, detail: 'medium', meshes: 'merged' }).root);
});

test("Olof's own head goes on the person's body", () => {
  const { kind, gaps, options, portrait, hat } = humanRecipe({ ...seasonalOlofLook(7), hat: 1 });
  assert.deepEqual([kind, gaps, portrait, options.hair, options.beard, options.glasses, options.hat, hat.hat, options.skin], ['human', [], true, 'none', 'none', 'aviator', 'none', 'cap', 'olive']); // (the hat goes on his own head, #3565)
  assert.equal(humanRecipe(seasonalOlofLook(7)).hat, undefined);
  assert.equal(humanRecipe({ ...seasonalOlofLook(1), height: 150, adult: undefined, years: undefined }).kind, 'human');
  assert.ok(human({ ...options, detail: 'low', meshes: 'parts' }).root.getObjectByName('Skin')); // src/avatarhuman.js wearHead() needs the parts
});

test('every new player can be drawn by it', () => {
  for (let i = 1; i <= 2000; i++) assert.deepEqual(humanRecipe(wornLook(newPlayerLook(i * 7919))).gaps, [], String(i));
});

test('what it cannot show is named, so that the figure stays local', () => {
  for (const [o, name] of [[{ hair: 0x123456 }, 'palette'], [{ years: 17, height: 195 }, 'tall teenager']]) {
    assert.ok(humanRecipe(plain(o)).gaps.includes(name), name);
  }
  assert.deepEqual(humanRecipe(plain({ cut: 3, outer: 1, sleeves: 1 })).gaps, []); // the jacket
});

const dressed = (o) => {
  const avatar = new Avatar(plain(o)), recipe = humanRecipe(avatar.look), person = avatar.human = new AvatarHuman(avatar, recipe);
  const { root } = KINDS[recipe.kind]({ ...recipe.options, skeleton: 'humanoid', expressions: 'live', detail: 'low', meshes: 'merged' });
  person.attach({ root, face: humanFace(root), skirtHanger, followPose, newTargets, lightShader() {} });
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
    const close = (label, [left, right]) => { // an empty hand keeps out of the clothes (#3519), one that holds something stays exactly
      avatar.object.updateMatrixWorld(true);
      for (const [s, side, limit] of [['L', 'left', left], ['R', 'right', right]]) {
        const gap = at(bone(side + 'Hand')).distanceTo(at(avatar.bones['hand' + s]));
        assert.ok(gap < limit, `${label} ${side} hand ${gap.toFixed(3)}`);
      }
      for (const b of Object.values(d.person.follow.bones)) assert.ok(b.quaternion.toArray().every(Number.isFinite));
    };
    for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 0, 0] });
    assert.ok(Math.abs(soles(d)) < .02, 'standing ' + soles(d)); close('standing', [.065, .065]);
    for (let i = 0; i < 40; i++) { avatar.update(1 / 30, { speed: 1.4, motionFrame: [0, i * 1.4 / 30, 0] }); assert.ok(soles(d) > -.035 && soles(d) < .05, 'walking ' + soles(d)); }
    const held = { at: [-.15, 1.15, .35], pole: [-.9, -.5, -.3] };
    for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 40 * 1.4 / 30, 0], hands: { R: held } });
    close('holding', [.065, .002]);
    poseOlof(avatar, seatedPose(.45 / k)); close('seated', [.11, .11]);
    const height = new T.Box3().setFromObject(root.getObjectByName('Figure')).max.y; assert.ok(Number.isFinite(height));
    avatar.dispose();
  });
}

test('the face follows, and the suit brings the local figure back', () => {
  const { avatar, person, root } = dressed({});
  const u = avatar.material.userData.u;
  u.uBlink.value = 1; u.uMouth.value = .6; u.uGaze.value.set(.05, .05); person.sync();
  assert.deepEqual([person.face.get().blink, person.face.get().speech], [1, .6]);
  assert.ok(person.drawn());
  u.uSelfView.value.x = 1; assert.ok(person.drawn()); // #3542: our own body too
  person.person = null; assert.ok(person.drawn(), 'nothing of it shows until the person is there (#3595)'); person.person = root;
  person.inBed = true; assert.ok(!person.drawn()); person.inBed = false; u.uSelfView.value.x = 0;
  avatar.suit = true; person.sync(); assert.ok(!person.drawn() && !root.visible); avatar.suit = false; person.sync(); assert.ok(person.drawn() && root.visible);
  avatar.dispose(); assert.equal(root.parent, null);
});

test('trained arms grow on the same person, and go back exactly (#3542)', async () => {
  for (const look of [plain(), plain({ height: 120 })]) {
    const avatar = new Avatar(look), person = avatar.human = new AvatarHuman(avatar, humanRecipe(avatar.look));
    avatar.setPump(.4); await person.ensure(); assert.equal(person.arms.get(), .4); // trained before it was built
    const root = person.person, at = root.getObjectByName('Figure').geometry.attributes.position, grown = [...at.array];
    avatar.setPump(1); assert.equal(person.person, root); assert.ok(person.drawn()); assert.notDeepEqual([...at.array], grown);
    avatar.setPump(.4); assert.deepEqual([...at.array], grown); avatar.dispose();
  }
});

test('our own eyes see neither the head nor the arms of the person (#3542)', () => {
  const avatar = new Avatar(plain({ glasses: 1 }), undefined, { closeUp: true }), recipe = humanRecipe(avatar.look), person = avatar.human = new AvatarHuman(avatar, recipe);
  const { root } = human({ ...recipe.options, skeleton: 'humanoid', expressions: 'live' });
  person.attach({ root, face: humanFace(root), skirtHanger, followPose, newTargets, lightShader() {} });
  const own = Object.fromEntries(root.children.filter((o) => o.isMesh).map((o) => [o.name, !!o.userData.ownBody]));
  for (const name of ['Hair', 'Eyes', 'Lashes', 'Mouth', 'Bristles']) assert.equal(own[name], false, name);
  for (const name of ['Skin', 'Shirt', 'Trousers', 'Shoes']) assert.equal(own[name], true, name);
  avatar.dispose();
});
