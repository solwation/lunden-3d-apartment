import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { decodeVoice, encodeVoice, speakers, spokenLine, voiceControls, voiceFor, voiceLine } from '../src/avatarvoice.js';
import { voiceRecipe, voiceSettings } from '../src/realism-foundry-3d/voice-shape.js';
import { voices } from '../src/realism-foundry-3d/voices.js';
import { decodeAvatarLook, encodeAvatarLook, joinAvatarCode, splitAvatarCode } from '../src/config.js';
import { EXTRAS, decodeExtras, extrasValid } from '../src/avatarextras.js';
import { cleanState } from '../cloudflare/players.js';
import { cleanLook } from '../cloudflare/games.js';

test('all released voices, slider ticks and defaults survive the saved format', () => {
  assert.deepEqual(voiceControls.map(c => c.key), Object.keys(voiceSettings));
  assert.equal(encodeVoice(''), '');
  for (const { id } of speakers) {
    for (const { key, count, min, step } of voiceControls) {
      for (let i = 0; i <= count; i++) {
        const settings = voiceRecipe({ [key]: +(min + step * i).toFixed(4) });
        assert.deepEqual(decodeVoice(encodeVoice(id, settings)), { id, settings });
      }
    }
  }
  assert.deepEqual(decodeVoice('zzzzz'), decodeVoice(''));
  assert.throws(() => encodeVoice('not-a-voice'));
  assert.throws(() => encodeVoice('', { room: 20 }));
});

test('a full wardrobe and a voice fit the existing account and multiplayer fields', () => {
  const extras = Object.fromEntries(EXTRAS.map(e => [e.key, e.values.length - 1]));
  const look = { ...decodeAvatarLook('240302101172', 'Moa'), extras };
  const old = encodeAvatarLook(look);
  const voice = encodeVoice('sv-m5', { pitch: -6, size: 1.15, warmth: .8, room: .6 });
  const code = encodeAvatarLook({ ...look, voice });
  assert.equal(code.slice(0, -12), old);
  assert.equal(cleanLook(code), code);
  const fields = splitAvatarCode(code);
  assert.ok(extrasValid(fields.ay));
  assert.deepEqual(decodeExtras(fields.ay), extras);
  const packet = cleanState(JSON.stringify({ p: [0, 0, 0], r: 0, ...fields }));
  assert.equal(joinAvatarCode(packet), code);
  assert.equal(decodeAvatarLook(joinAvatarCode(packet), 'Moa').voice, voice);
  assert.equal(decodeAvatarLook(old, 'Moa').voice, undefined);
});

test('automatic voice is stable, explicit choices override Olof and unavailable lines never turn into URLs', () => {
  const look = { gender: 1, years: 40 };
  assert.equal(voiceFor(look, ' OLOF ').id, 'sv-m5');
  assert.equal(voiceFor({ ...look, voice: encodeVoice('sv-f2') }, 'Olof').id, 'sv-f2');
  assert.match(voiceFor(look, 'Moa').id, /^sv-f/);
  assert.deepEqual(voiceFor(look, 'Moa'), voiceFor(look, 'MOA'));
  assert.equal(voiceFor({ years: 8 }, 'Alva').id, '');
  assert.equal(voiceLine('sv-f1', 'absent'), undefined);
  assert.equal(voiceLine('../../x', 'hi'), undefined);
});

test('each selectable speaker has a preview and the locked bytes match the take metadata', () => {
  for (const { id } of speakers.slice(1)) assert.ok(voiceLine(id, 'hi'), id);
  for (const { id, takes } of voices) for (const take of takes) {
    const file = readFileSync(new URL(voiceLine(id, take.id)));
    assert.equal(file.byteLength, take.bytes);
    assert.equal(createHash('sha256').update(file).digest('hex'), take.sha256);
  }
});

test('automatic adult selection follows age and the account spelling, and fallback omits names', () => {
  const who = (years, name) => voiceFor({ gender: 0, years }, name).id;
  assert.match(who(20, 'Kim'), /^sv-m[12]$/);
  assert.match(who(68, 'Kim'), /^sv-m[34]$/);
  assert.equal(who(38, ' Åsa '), who(38, 'A\u030asa'));
  assert.equal(spokenLine('Hej Kim, vad kul att ses!', 'hi'), 'Hej!');
  assert.equal(spokenLine('Kram på dig, Kim!', 'hug'), 'Kram på dig!');
  assert.equal(spokenLine('Puss på dig, Kim!', 'kiss'), 'Puss på dig!');
  assert.equal(spokenLine('Skål, Kim!', 'cheers'), 'Skål!');
  assert.equal(spokenLine('Gott nytt år!', 'cheers'), 'Gott nytt år!');
});
