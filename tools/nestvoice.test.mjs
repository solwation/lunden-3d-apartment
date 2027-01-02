import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { Nests, timePhrase } from '../src/nest.js';
import { nestClips } from '../src/nestvoice.js';

const root = new URL('../data/voices/', import.meta.url);
const rows = JSON.parse(readFileSync(new URL('nest.json', root)));
const clips = text => nestClips(rows, text);
test('clock reads the exact caption for every minute including midnight', () => {
  for (let minute = 0; minute < 1440; minute++) {
    const text = 'Klockan är ' + timePhrase(minute / 60) + '.';
    const ids = clips(text);
    assert.equal(ids.length, 2, text);
    assert.equal(ids.map(id => rows.find(r => r.id === id).text).join(' '), text);
  }
});
test('all fixed replies and seven weather states, unknown answers use speech synthesis', () => {
  const speaker = Object.create(Nests.prototype);
  for (const [rain, kind, storm, daylight, overcast] of [[1,'rain',true], [1,'snow'], [1,'hail'], [1,'rain'], [0,'',false,0], [0,'',false,1,1], [0]]) {
    speaker.weather = { rain, kind, storm, overcast };
    speaker.day = { daylight, hour: 7, year: 2027, month: 1, date: 2 };
    for (const answer of speaker.answers({ room: 'hallen' })) {
      if (!answer.sound && answer.key !== 'date') assert.ok(clips(answer.text).length, answer.text);
    }
  }
  assert.deepEqual(clips('Ny replik'), []);
});
test('files match the analysed mono recordings', () => {
  const { lines } = JSON.parse(readFileSync(new URL('./nest-recordings.json', import.meta.url)));
  assert.equal(lines.length, rows.length);
  for (const { id, text } of rows) {
    const take = lines.find(line => line.id === id);
    assert.ok(take, id);
    const hash = bytes => createHash('sha256').update(bytes).digest('hex');
    assert.equal(take.inputSha256, hash(text));
    assert.equal(take.sha256, hash(readFileSync(new URL(take.file, root))));
    assert.ok(take.dBTP <= -1 && Math.abs(take.lufs + 19) <= 2);
  }
});
