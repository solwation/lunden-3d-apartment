import { readFile } from 'node:fs/promises';
import { gunzipSync } from 'node:zlib';
import assert from 'node:assert/strict';
import { avatarLook, encodeAvatarLook, encodeAvatarWireLook, decodeAvatarLook, SKIN_TONES } from '../src/config.js';
import { decodeHead, assembleHead } from '../src/avatarhead.js';
import { skinDetail } from '../src/avatarheadskin.js';

for (const gender of [0,1]) {
  const tiles = new Set(), older = new Set();
  for (let i=0;i<32;i++) {
    for (const age of [0,5,10]) {
      const look={...avatarLook('3397-'+i),gender,age};
      const detail=skinDetail(look), {tile}=detail;
      if(age===10) older.add(detail.strength);
      tiles.add(tile);
      assert.equal(tile<4,!!gender);
      if (age) assert.equal(tile%4,age===5 ? 2 : 3);
      for (const encode of [encodeAvatarLook,encodeAvatarWireLook]) {
        assert.deepEqual(skinDetail(decodeAvatarLook(encode(look),'3397-'+i)),detail);
        const saved={...look,bodyBuild:i%9,noseWidth:(i+2)%9};
        assert.deepEqual(skinDetail(decodeAvatarLook(encode(saved),'another device')),skinDetail(saved));
      }
    }
  }
  assert.equal(tiles.size,4);
  assert.ok(older.size>1);
}
for (const tier of ['desktop','phone']) {
  const bytes = await readFile(new URL('../models/avatar-head-'+tier+'.bin',import.meta.url));
  const data = decodeHead(gunzipSync(bytes));
  const look = {...avatarLook('3397'),age:3,eyeMakeup:0,lipstick:0};
  const base = assembleHead(data,look);
  const {complexion,position,color} = base.face.geometry.attributes;
  for(let i=0;i<complexion.count;i++) {
    for(const n of [complexion.getX(i),complexion.getY(i),complexion.getW(i)]) assert.ok(n>=0 && n<=1);
  }
  for(const {c:skin} of SKIN_TONES) {
    const changed={...look,skin};
    assert.deepEqual(skinDetail(changed),skinDetail(look));
    const head=assembleHead(data,changed);
    assert.deepEqual(head.face.geometry.attributes.complexion.array,complexion.array);
    assert.deepEqual(head.face.geometry.attributes.position.array,position.array);
    head.dispose();
  }
  for(const extra of [{eyeMakeup:3},{lipstick:2}]) {
    const head=assembleHead(data,{...look,...extra});
    assert.notDeepEqual(head.face.geometry.attributes.color.array,color.array);
    head.dispose();
  }
  base.dispose();
}
console.log('Eight stable skin details, palette independence and makeup OK');
