// #3356: Klossar and its score limits.
import test from 'node:test';import assert from 'node:assert/strict';
import worker from './worker.js';import { maxScore } from './games.js';
import { GAME_BOARDS as G } from '../src/config.js';
function kv(){const store=new Map();return{store,async get(k,t){const e=store.get(k);if(!e)return null;return t==='json'?JSON.parse(e.v):e.v;},async put(k,v){store.set(k,{v});},async delete(k){store.delete(k);},async list(o={}){return{keys:[...store.keys()].filter(k=>k.startsWith(o.prefix??'')).map(name=>({name})),list_complete:true};}};}
let n=0;
const call=(env,path,method='GET',body)=>worker.fetch(new Request(`https://w.test${path}`,{method,body:body===undefined?undefined:JSON.stringify(body),headers:{Origin:'https://solwation.github.io','Content-Type':'text/plain','CF-Connecting-IP':`8.8.${++n%250}.1`}}),env);
const post=(env,game,b)=>call(env,`/games/${game}`,'POST',b);

test('one best row per player and game; anonymous never strips a name; names cleaned',async()=>{
 const env={LUNDEN:kv()};
 assert.equal((await post(env,'klossar',{id:'player-aaaa',name:'',score:400,lines:2,ms:60000})).status,200);
 let top=await (await post(env,'klossar',{id:'player-aaaa',name:'Ol<o>f&',score:900,lines:4,ms:90000})).json();
 assert.deepEqual(top.map(r=>[r.name,r.score]),[['Olof',900]]);
 top=await (await post(env,'klossar',{id:'player-aaaa',name:'',score:300,lines:1,ms:30000})).json(); // worse round: best kept
 assert.deepEqual(top.map(r=>[r.name,r.score]),[['Olof',900]]);
 assert.deepEqual((await (await call(env,'/games/klossar')).json()).map(r=>r.name),['Olof']);
});
test('top lists hold at most G.top rows, sorted by score',async()=>{
 const env={LUNDEN:kv()};for(let i=0;i<G.top+3;i++)await post(env,'klossar',{id:`player-${1000+i}`,name:`P${i}`,score:100*(i+1),lines:2,ms:60000});
 const top=await (await call(env,'/games/klossar')).json();assert.equal(top.length,G.top);assert(top.every((r,i)=>!i||top[i-1].score>=r.score));
});
test('bad and implausible posts are refused; unknown games 404',async()=>{
 const env={LUNDEN:kv()};
 for(const [game,b]of [['klossar',{id:'x',score:1,lines:0,ms:5000}],['klossar',{id:'player-cccc',score:1.5,lines:0,ms:5000}],['klossar',{id:'player-cccc',score:10,lines:0,ms:500}],
  ['klossar',{id:'player-cccc',score:10,lines:9999,ms:10000}],['klossar',{id:'player-cccc',score:900_000,lines:20,ms:30000}]])
  assert.equal((await post(env,game,b)).status,400,JSON.stringify(b));
 assert.equal((await call(env,'/games/tetris-x')).status,404);
 assert.equal(env.LUNDEN.store.size,0);
 assert(maxScore('klossar',{ms:60000,lines:40})>40*200*4);
});

test('#1585: game rows keep the look code; invalid codes are ignored; #3477: same name from two ids is one row with the best round; no ids in GET',async()=>{
 const env={LUNDEN:kv()},rows=async()=>(await env.LUNDEN.get('game:klossar','json')).map(r=>[r.score,r.avatar]);
 assert.equal((await post(env,'klossar',{id:'player-look-1',name:'Sam',score:300,lines:2,ms:60000,avatar:'3102200'})).status,200);
 assert.equal((await post(env,'klossar',{id:'player-look-2',name:'Sam',score:200,lines:2,ms:60000,avatar:'<svg>'})).status,200);
 let res=await call(env,'/games/klossar'),text=await res.clone().text(),top=await res.json();
 assert.deepEqual(top.map(r=>[r.name,r.score,r.avatar]),[['Sam',300,'3102200']]);
 assert(top[0].key&&!text.includes('player-look')&&!top.some(r=>'id' in r));
 // a worse round with a new look updates the look only; an older client without a look keeps it
 top=await (await post(env,'klossar',{id:'player-look-2',name:'Sam',score:100,lines:2,ms:60000,avatar:'3102200e5'})).json();
 assert.deepEqual(top.map(r=>[r.score,r.avatar]),[[300,top[0].avatar]]);
 assert.deepEqual(await rows(),[[300,'3102200'],[200,'3102200e5']]);
 top=await (await post(env,'klossar',{id:'player-look-2',name:'Sam',score:250,lines:2,ms:60000})).json();
 assert.deepEqual(top.map(r=>[r.score,r.avatar]),[[300,top[0].avatar]]);
 assert.deepEqual(await rows(),[[300,'3102200'],[250,'3102200e5']]);
 // old stored rows (no look, no key) are still served
 await env.LUNDEN.put('game:klossar',JSON.stringify([{id:'player-old-1',name:'Gammal',score:50,updated:1}]));
 assert.deepEqual((await (await call(env,'/games/klossar')).json()).map(r=>[r.name,r.score,r.avatar]),[['Gammal',50,undefined]]);
});

test('retired game routes cannot read or overwrite earlier scores',async()=>{
 const env={LUNDEN:kv()};
 for(const game of ['meteoriter','ormstriden','nes-lightcatch','nes-thwaite']){
  const key='game:'+game;
  await env.LUNDEN.put(key,'[]');
  assert.equal((await call(env,'/games/'+game)).status,404);
  assert.equal((await post(env,game,{id:'player-test',score:10,ms:10000})).status,404);
  assert.equal(await env.LUNDEN.get(key),'[]');
 }
});
