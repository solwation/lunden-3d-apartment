import { readFile } from 'node:fs/promises';
import { gunzipSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { avatarLook, encodeAvatarLook, encodeAvatarWireLook, decodeAvatarLook } from '../src/config.js';
import { decodeHead, mixHead, assembleHead } from '../src/avatarhead.js';

// hm08 units, from the pinned CC0 inputs. Male and female nose tips are at
// different heights. A test of “different arrays” alone would miss a swapped mix.
for (const tier of ['desktop','phone']) {
  const file = await readFile(new URL('../models/avatar-head-'+tier+'.bin',import.meta.url));
  const data = decodeHead(gunzipSync(file));
  const {index,stride} = data;
  assert.equal(index.length%3,0);
  assert.equal(Math.max(...index)+1,(stride-5)/3);
  for (const gender of [0,1]) {
    const look = {...avatarLook('3396'),gender,age:0,bodyBuild:4};
    const neutral = mixHead(data,look);
    const [eye,nose] = neutral;
    const span = a => Math.max(...a.subarray(5).filter((_,i)=>i%3===0&&a[6+i]>-125));
    assert.ok(Math.abs(span(neutral)-(gender?81:86))<1);
    if (!gender) for (let i=5;i<stride;i++) assert.ok(Math.abs(neutral[i]-data.poses[i]/20)<.001);
    assert.ok(Math.abs(eye-(gender?28.41:29.31))<.03);
    assert.ok(Math.abs(nose-(gender?-31:-41))<.6);
    assert.deepEqual(mixHead(data,{...look,skin:0x493024}),neutral);
    const old = mixHead(data,{...look,age:10}), middle = mixHead(data,{...look,age:5});
    assert.ok(old[1]<nose-3);
    assert.ok(middle.every((v,i)=>Math.abs(v-(old[i]+neutral[i])/2)<.0001));
    for (const bodyBuild of [0,2,4,6,8]) {
      const sample = {...look,age:6,bodyBuild};
      const mixed = mixHead(data,sample);
      if (bodyBuild!==4) assert.notDeepEqual(mixed,mixHead(data,{...sample,bodyBuild:4}));
      for (const encode of [encodeAvatarLook,encodeAvatarWireLook]) {
        assert.deepEqual(mixHead(data,decodeAvatarLook(encode(sample),'other seed')),mixed);
      }
    }
    const edited = {...look,age:5,bodyBuild:7,eyeShape:2,eyeSize:6,browThick:3,browY:2,headWidth:6,
      headLength:8,jaw:1,noseSize:2,noseWidth:5,noseForm:3,ears:0,neck:8};
    const expected = assembleHead(data,edited);
    for (const encode of [encodeAvatarLook,encodeAvatarWireLook]) {
      const actual = assembleHead(data,decodeAvatarLook(encode(edited),'different name'));
      assert.deepEqual(actual.face.geometry.attributes.position.array,expected.face.geometry.attributes.position.array);
      assert.equal(actual.neck,expected.neck);
      actual.dispose();
    }
    expected.dispose();
    for (const key of ['eyeSize','eyeShape','headWidth','headLength','noseSize','noseWidth','noseForm','ears','jaw','browThick','browY','neck']) {
      const pair = [0,key==='noseForm' ? 3 : 8].map(v=>assembleHead(data,{...look,[key]:v}));
      const [min,max] = pair.map(p=>p.face.geometry.attributes.position.array);
      assert.ok(min.every(v=>Math.abs(v)<.25)&&max.every(v=>Math.abs(v)<.25));
      if (key==='neck') assert.deepEqual(pair.map(p=>p.neck),[-.04,.04]);
      else assert.ok(min.some((v,i)=>Math.abs(v-max[i])>.0005),key+' did not move');
      for (const p of pair) p.dispose();
    }
    console.log(tier, gender ? 'female' : 'male', {eye,nose}, index.length/3, 'skin triangles');
  }
}
