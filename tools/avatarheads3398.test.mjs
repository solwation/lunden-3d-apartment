import test from 'node:test';
import assert from 'node:assert/strict';
import {
  avatarBody, AVATAR_SHAPE, AVATAR_LOOK_EXT_MAX, EYES, HAIR, SKIN_TONES, TOPS,
  faceOf, faceShapeValue, newPlayerLook, encodeAvatarLook, encodeAvatarWireLook, decodeAvatarLook, splitAvatarCode
} from '../src/config.js';
import { sessionStartLook, keepOlofFace, resetLook } from '../src/olofname.js';
import { skinDetail } from '../src/avatarheadskin.js';

test('#3398 the face belongs to the code, including legacy codes and all width steps',()=>{
  const legacy='240342101w2q54';
  const old=sessionStartLook('Siv',legacy);
  assert.equal(encodeAvatarLook(old),legacy);
  assert.equal(faceOf(old),0);
  assert.equal(old.headWidth,2);
  assert.equal(old.age,5);
  for(let face=0;face<=8;face++)for(let headWidth=0;headWidth<=8;headWidth++){
    const look={...old,headWidth,face};
    const saved=encodeAvatarLook(look);
    const restored=sessionStartLook('Kim',saved);
    assert.equal(faceOf(restored),face);
    assert.equal(restored.headWidth,headWidth);
    assert.equal(encodeAvatarLook(restored),saved);
    assert.deepEqual(avatarBody(look),avatarBody(old));
    if(face)assert.match(saved,new RegExp('w'+face+headWidth+'q54'));
  }
  for(const tag of ['w9','w19','w91','w999'])assert.equal(faceOf(decodeAvatarLook('240342101'+tag)),0);
});

test('#3398 seeded peers see the same proportions and skin detail, Olof keeps his portrait',()=>{
  const variants=new Set();
  for(let i=0;i<64;i++){
    const name='Spegel '+i;
    const a=newPlayerLook(name);
    assert.deepEqual(a,sessionStartLook(name,null));
    assert.deepEqual(a,resetLook(name));
    const b=decodeAvatarLook(encodeAvatarWireLook(a),'unrelated');
    assert.equal(faceOf(b),a.face);
    assert.deepEqual(skinDetail(a),skinDetail(b));
    for(const k of Object.keys(AVATAR_SHAPE.fields))assert.equal(faceShapeValue(a,k),faceShapeValue(b,k));
    assert.equal(a.eyes,b.eyes);
    variants.add(a.face);
    const fixed=keepOlofFace('Olofsson',a);
    assert.equal(fixed.olofPortrait,true);
    assert.equal(faceOf(fixed),0);
  }
  assert.equal(variants.size,8);
});

test('#3398 maximal looks survive the room limit and each omitted optional field',()=>{
  const all={...newPlayerLook('2170'),bodyBuild:8,skin:SKIN_TONES.at(-1).c,top:TOPS.at(-1),
    age:10,grey:10,pattern:4,outer:2,outerMode:1,cut:2,eyes:EYES[7],skinSeed:5,freckles:2,marks:1,blotch:1,
    shoeModel:3,socks:2,legs:4,lipstick:4,eyeMakeup:3,blush:2,glasses:3,earrings:3,hat:4,phones:2,
    necklace:4,ring:10,metal:3,bracelet:6,watch:6,brows:HAIR[2],beardCut:1,
    ...Object.fromEntries(Object.keys(AVATAR_SHAPE.fields).map(k=>[k,8]))};
  for(const field of ['',...Object.keys(all)]){
    const who={...all};
    if(field==="tall"||field==="build")continue;
    if(field)delete who[field];
    for(const encode of [encodeAvatarLook,encodeAvatarWireLook]){
      const code=encode(who);
      assert.ok(splitAvatarCode(code).ax.length<=AVATAR_LOOK_EXT_MAX,code);
      const remote=decodeAvatarLook(code,'2170');
      assert.equal(encode(remote),code,field);
      assert.equal(faceOf(remote),faceOf(who));
      for(const k of ['grey','brows','ring','bodyBuild','age']) assert.equal(remote[k] || null,who[k] || null,`${k} without ${field}`);
      assert.equal(remote.neck ?? AVATAR_SHAPE.mid,who.neck ?? AVATAR_SHAPE.mid,`neck without ${field}`);
    }
  }
});
