// #2218: the Olof-name rule and which look a session starts with. Run: node --test tools/olofnametest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { nameGetsOlofLook, sessionStartLook, keepOlofFace, fixedLookFields, resetLook } from '../src/olofname.js';
import { randomAvatarLook } from '../src/customizer.js';
import { Group } from 'three';
import { olofLook, OlofDriver } from '../src/olof.js';
import { newPlayerLook, avatarLook, encodeAvatarLook, decodeAvatarLook, encodeAvatarWireLook } from '../src/config.js';

test('name rule: case-insensitive substring', () => {
  for (const n of ['Olof', 'olof', 'OLOF', 'Olof W', 'Olofsson', 'Wolof', 'Super-Olof 2']) assert.equal(nameGetsOlofLook(n), true, n);
  for (const n of ['', 'Ólof', 'Olaf', 'Olo f', 'Anonym', null, undefined, 42]) assert.equal(nameGetsOlofLook(n), false, String(n));
});

test('session flow: start -> Olof look, clothes edit kept in session, next start -> Olof look again', () => {
  const own = encodeAvatarLook(avatarLook('Kim'));
  let storage = own; // lunden.avatar
  const start = (name) => sessionStartLook(name, storage, name, 1);
  let look = start('Olof W');
  assert.deepEqual(look, olofLook());
  assert.equal(storage, own, 'starting does not overwrite the saved look');
  look = keepOlofFace('Olof W', { ...look, top: avatarLook('x').top, height: 170 }); // mirror edit: customizer saves and sets the session look
  storage = encodeAvatarLook(look);
  assert.equal(look.top, avatarLook('x').top);
  assert.equal(look.height, 170);
  look = start('Olof W'); // next session
  assert.deepEqual(look, olofLook());
});

test('#3401: an Olof name keeps the face through every mirror choice; clothes, height, build, neck and accessories stay free', () => {
  const olof = olofLook(), free = { top: 0x2f6db5, height: 170, bodyBuild: 7, neck: 8, glasses: 2, hat: 3, legs: 2, watch: 4 };
  const edited = keepOlofFace('olof w', { ...olof, ...free, olofPortrait: undefined, skin: 1, hair: 2, style: 3, age: 0, gender: 1, facial: 0, noseSize: 8, lipstick: 2, freckles: 3, brows: 4 });
  for (const [key, value] of Object.entries(free)) assert.equal(edited[key], value, key);
  for (const key of fixedLookFields('olof w')) assert.deepEqual(edited[key], olof[key], key);
  for (let i = 0; i < 50; i++) {
    const look = keepOlofFace('Olof', randomAvatarLook(olof));
    assert.equal(decodeAvatarLook(encodeAvatarWireLook(look), 'peer').olofPortrait, true, 'peers get the face too');
    assert.equal(look.style, olof.style);
  }
});

test('#3401: reset gives the whole Olof, and other names are left alone', () => {
  assert.deepEqual(resetLook('Olof', 1), olofLook());
  assert.equal(resetLook('Olof', 7).glasses, 4);
  assert.deepEqual(resetLook('Kim', 1), newPlayerLook('Kim'));
  assert.deepEqual(resetLook('', 1), newPlayerLook('anon'));
  const kim = avatarLook('Kim');
  assert.equal(keepOlofFace('Kim', kim), kim);
  assert.equal(fixedLookFields('Kim'), null);
});

test('other names use the saved look or the seeded default', () => {
  const own = encodeAvatarLook(avatarLook('Kim'));
  assert.deepEqual(sessionStartLook('Kim', own, 'Kim'), decodeAvatarLook(own, 'Kim'));
  assert.deepEqual(sessionStartLook('Kim', null, 'Kim'), newPlayerLook('Kim'));
});

test('Olof look on the wire: the code stays valid and keeps the encodable parts', () => {
  const l = olofLook(), d = decodeAvatarLook(encodeAvatarWireLook(l), 'x');
  assert.equal(d.olofPortrait, true);
  assert.equal(decodeAvatarLook(encodeAvatarLook(l), 'Kim').olofPortrait, undefined);
  for (const k of ['top', 'pants', 'shoes', 'style', 'sleeves', 'gender', 'facial']) assert.equal(d[k], l[k], k);
  // known loss (reported in #2218): skin/hair colours snap to the nearest palette entry; the beard colour is not on the wire
  assert.notEqual(d.skin, l.skin);
});

test('Olof wears aviators from June through August; other players keep their mirror choice', () => {
  for (let month = 1; month <= 12; month++) {
    const expected = month >= 6 && month <= 8 ? 4 : 0;
    const look = sessionStartLook('Olof Test', null, 'Olof Test', month);
    assert.equal(look.glasses, expected);
    assert.equal(decodeAvatarLook(encodeAvatarWireLook(look), 'remote').glasses, expected);
  }
  const other = { ...avatarLook('Liv'), glasses: 4, earrings: 2 };
  const saved = encodeAvatarLook(other);
  assert.match(saved, /g24/);
  const winter = sessionStartLook('Liv', saved, 'Liv', 1);
  assert.equal(winter.glasses, 4);
  assert.equal(winter.earrings, 2);
});

test('the seated driver changes glasses on the same mesh when the month changes', () => {
  const driver = new OlofDriver({object: new Group()}, 1);
  const {mesh, material} = driver.avatar;
  for (const [month, glasses] of [[1, 0], [6, 4], [8, 4], [9, 0]]) {
    driver.setSeason(month);
    assert.equal(driver.avatar.look.glasses, glasses);
    assert.equal(material.userData.u.uGlasses.value, glasses);
    assert.equal(driver.avatar.mesh, mesh);
    assert.equal(mesh.material, material);
  }
  driver.avatar.dispose();
});

test('Olof keeps the chosen voice when the season changes the clothes (#3588)', () => {
  const saved = encodeAvatarLook({ ...olofLook(), voice: 'abc12' });
  const withoutVoice = encodeAvatarLook(olofLook());
  for (let month = 1; month <= 12; month++) {
    const seasonal = resetLook('Olof', month);
    assert.deepEqual(sessionStartLook('Olof', withoutVoice, 'Olof', month), seasonal);
    assert.deepEqual(sessionStartLook('Olof', saved, 'Olof', month), { ...seasonal, voice: 'abc12' });
  }
});
