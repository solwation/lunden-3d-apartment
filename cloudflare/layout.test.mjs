import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { privateCodeCredential, isPrivateCode } from '../src/privatecodes.js';
const { loadSecretTestInputs } = createRequire(import.meta.url)('../tools/secret-test-inputs.cjs');
const { codes } = loadSecretTestInputs();
if (!codes.every(isPrivateCode)) throw new Error('Secret test input does not match the current verifier');
import { DrawingRoom } from './worker.js';
import { PIECE_COPIES } from '../src/config.js';
import { CONFIG_IDS } from '../src/piececonfig.js';
import { copyId } from '../src/piececopy.js';
const request = (moves, code=codes[0], ip='local') => new Request('https://test/furniture', { method:'PUT', headers:{'CF-Connecting-IP':ip}, body:JSON.stringify({code,moves}) });
const move = (id, base=0, x=3) => ({id,base,pos:[x,0,3],quat:[0,0,0,1]});
function room() {
 const data=new Map();let gate=Promise.resolve();
 const ctx={storage:{get:async k=>structuredClone(data.get(k)),put:async(k,v)=>data.set(k,structuredClone(v))},blockConcurrencyWhile(fn){const p=gate.then(fn);gate=p.catch(()=>{});return p;}};
 return {ctx,instance:new DrawingRoom(ctx,{})};
}
test('arrangement writes are atomic, serialized and durable; stale clients cannot overwrite',async()=>{
 const {ctx,instance:r}=room();
 const results=await Promise.all([r.fetch(request([move('f-sofa-0')])),r.fetch(request([move('f-sofa-0',0,5)])),r.fetch(request([move('f-rug-0')]))]);
 assert.deepEqual(results.map(r=>r.status),[200,409,200]);
 const bad=await r.fetch(request([move('f-rug-0',2,6),move('f-sofa-0',0,6)]));assert.equal(bad.status,409);
 const state=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();
 assert.equal(state.pieces['f-rug-0'].pos[0],3);assert.equal(state.pieces['f-sofa-0'].pos[0],3);
 assert.equal(state.revision,2);
});
test('#3481: a piece put in Förrådet is kept with its pose; the next plain move or a reset takes it out',async()=>{
 const {instance:r}=room(),read=async()=>(await(await r.fetch(new Request('https://test/furniture'))).json()).pieces['f-sofa-0'];
 assert.equal((await r.fetch(request([{...move('f-sofa-0'),stored:true}]))).status,200);
 assert.deepEqual(await read(),{pos:[3,0,3],quat:[0,0,0,1],revision:1,stored:true});
 for(const stored of [false,1,'ja'])assert.equal((await r.fetch(request([{...move('f-sofa-0',1),stored}]))).status,400);
 assert.equal((await r.fetch(request([move('f-sofa-0',1,5)]))).status,200);assert.equal('stored' in await read(),false);
});
test('reject wrong code, bad geometry and duplicate ids without changing state',async()=>{
 const {instance:r}=room();assert.equal((await r.fetch(request([move('f-one')],'wrong'))).status,403);
 for(const moves of [[{...move('f-one'),pos:[null,0,1]}],[{...move('f-one'),quat:[0,0,0,0]}],[move('f-one'),move('f-one')],[]])assert.equal((await r.fetch(request(moves))).status,400);
 assert.equal((await(await r.fetch(new Request('https://test/furniture'))).json()).revision,0);
});

test('both public cheat codes can save furniture',async()=>{
 for (const code of codes) {
  const {instance:r}=room();
  const response=await r.fetch(request([move('f-sofa-0')],code));
  assert.equal(response.status,200);
  assert.equal((await response.json()).pieces['f-sofa-0'].revision,1);
 }
});

const reset = (moves, expectedRevision) => new Request('https://test/furniture', {method:'PUT',body:JSON.stringify({code:codes[1],resetAll:true,expectedRevision,moves})});
test('whole-home reset is one durable revision and supports more than 100 pieces',async()=>{
 const {instance:r,ctx}=room();
 const moves=Array.from({length:150},(_,i)=>move(`f-piece-${i}`));
 assert.equal((await r.fetch(request(moves))).status,400);
 assert.equal((await r.fetch(reset(moves))).status,400);
 const response=await r.fetch(reset(moves,0));assert.equal(response.status,200);
 const state=await response.json();assert.equal(state.revision,1);
 assert.equal(Object.keys(state.pieces).length,150);
 assert.ok(Object.values(state.pieces).every(p=>p.revision===1));
 const loaded=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();
 assert.deepEqual(loaded,state);
});
test('reset refuses any change since confirmation opened, without partially resetting',async()=>{
 const {instance:r}=room();
 await r.fetch(request([move('f-one')]));
 await r.fetch(request([move('f-other')]));
 assert.equal((await r.fetch(reset([move('f-one',1,0)],1))).status,409);
 assert.equal((await r.fetch(reset([move('f-one',1,0),move('f-other',0,0)],2))).status,409);
 const state=await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(state.revision,2);assert.equal(state.pieces['f-one'].pos[0],3);
 assert.equal((await r.fetch(reset([move('f-one',1,0),move('f-other',2,0)],2))).status,200);
});

test('legacy Tilly group migrates once, preserves other layouts and newer individual posters', async()=>{
 const {ctx,instance:r}=room();
 const old='f-kposters-1-0-0-0-0', child='f-kposters-1-0-0-0-poster-nova';
 const previous={revision:7,pieces:{
  [old]:{revision:4,pos:[30,30,30],quat:[0,0,0,1]},
  [child]:{revision:6,pos:[.22,4.9,10],quat:[0,0,0,1]},
  'f-sofa-0':{revision:7,pos:[3,0,9],quat:[0,0,0,1]}}};
 await ctx.storage.put('furniture-layout',previous);
 const first=await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(first.revision,8);assert.equal(first.migrations.individualPosters,1);
 assert.equal(first.pieces[old],undefined);
 assert.deepEqual(first.pieces[child],previous.pieces[child]);
 assert.deepEqual(first.pieces['f-sofa-0'],previous.pieces['f-sofa-0']);
 assert.deepEqual(await(await r.fetch(new Request('https://test/furniture'))).json(),first);
 assert.equal((await r.fetch(request([move(old)]))).status,410);
 assert.equal((await r.fetch(request([move(child,6,1)]))).status,200);
 const second=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();
 assert.equal(second.revision,9);assert.equal(second.pieces[child].pos[0],1);
 assert.equal(second.pieces[old],undefined);
});

test('legacy Verona pose migrates rigidly to three independent part ids once', async()=>{
 const {ctx,instance:r}=room();
 const old='f-veronasofa-0-4.29-13.09-0-0';
 const previous={revision:12,pieces:{[old]:{revision:8,pos:[3.5,0,15],quat:[0,Math.SQRT1_2,0,Math.SQRT1_2]}}};
 await ctx.storage.put('furniture-layout',previous);
 const first=await(await r.fetch(new Request('https://test/furniture'))).json();
 const ids=['f-veronasofa-0-4.6325-13.09-0-0','f-veronasofa-0-5.3175-14.07-0-0','f-veronasofa-0-5.3175-15.370000000000001-0-0'];
 assert.equal(first.revision,13);assert.equal(first.migrations.veronaModules,1);assert.equal(first.pieces[old],undefined);
 assert.deepEqual(ids.map(id=>first.pieces[id]?.revision),[13,13,13]);
 assert.ok(Math.abs(first.pieces[ids[0]].pos[0]-3.5)<1e-6);
 assert.ok(Math.abs(first.pieces[ids[0]].pos[2]-15.3425)<1e-6);
 assert.ok(Math.abs(first.pieces[ids[1]].pos[0]-2.52)<1e-6);
 assert.ok(Math.abs(first.pieces[ids[1]].pos[2]-16.0275)<1e-6);
 assert.ok(Math.abs(first.pieces[ids[2]].pos[0]-1.22)<1e-6);
 assert.ok(Math.abs(first.pieces[ids[2]].pos[2]-16.0275)<1e-6);
 assert.deepEqual(await(await r.fetch(new Request('https://test/furniture'))).json(),first);
 assert.equal((await r.fetch(request([move(old,8)]))).status,410);
});

test('legacy default Verona pose is retired without moving the new default parts', async()=>{
 const {ctx,instance:r}=room();const old='f-veronasofa-0-4.29-13.09-0-0';
 await ctx.storage.put('furniture-layout',{revision:2,pieces:{[old]:{revision:1,pos:[4.29,0,13.09],quat:[0,1,0,0]}}});
 const first=await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(first.migrations.veronaModules,1);assert.equal(first.pieces[old],undefined);
 assert.deepEqual(Object.keys(first.pieces),[]);
});


const credentialRequest = (moves, credential, extra={}) => new Request('https://test/furniture', {
 method:'PUT', headers:{'CF-Connecting-IP':'layout-credential-probe'}, body:JSON.stringify({credential,moves,...extra})
});
test('both versioned credentials write/read/reload through the real serialized DrawingRoom',async()=>{
 for (const code of codes) {
  const {ctx,instance:r}=room();
  const credential=privateCodeCredential(code);
  assert.equal((await r.fetch(credentialRequest([move('f-protocol')],credential))).status,200);
  const loaded=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();
  assert.equal(loaded.revision,1);assert.equal(loaded.pieces['f-protocol'].pos[0],3);
  assert.equal((await r.fetch(credentialRequest([move('f-protocol',0,8)],credential))).status,409);
  assert.equal((await r.fetch(credentialRequest([move('f-protocol',1,8)],credential,{resetAll:true,expectedRevision:1}))).status,200);
  assert.equal((await r.fetch(credentialRequest([{...move('f-bad'),quat:[0,0,0,0]}],credential))).status,400);
  assert.equal((await r.fetch(credentialRequest([move('f-kposters-1-0-0-0-0')],credential))).status,410);
  assert.equal((await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json()).revision,2);
 }
});
test('legacy inputs retain exact case/spacing and malformed credentials are refused without writes',async()=>{
 const {instance:r}=room();
 for (const code of codes) for (const input of [code.toUpperCase(),` ${code}`,`${code} `,code.replace(' ','  '),`/${code}`]) {
  assert.equal((await r.fetch(request([move('f-rejected')],input,'layout-input-probe'))).status,403);
 }
 const valid=privateCodeCredential(codes[0]);
 for (const credential of [null,{},valid.digest,{...valid,version:2},{...valid,version:'1'},{...valid,digest:valid.digest.toUpperCase()},
  {...valid,digest:'0'.repeat(64)},{...valid,extra:true},[valid],{version:1,digest:42}]) {
  assert.equal((await r.fetch(credentialRequest([move('f-rejected')],credential))).status,403);
 }
 assert.equal((await(await r.fetch(new Request('https://test/furniture'))).json()).revision,0);
});

// #995: the same real serialized layout room accepts independent surface patches.
test('shared rug material edits preserve old moves, concurrent fields and rejected atomic batches', async () => {
 const {RUG_MATERIAL_IDS}=await import('../src/materialcatalog.js');const id=RUG_MATERIAL_IDS[0],other=RUG_MATERIAL_IDS[1];
 const {instance:r,ctx}=room();
 let requests=0;const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`995-${++requests}`},body:JSON.stringify({code:codes[0],...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const material=(choice,base=0,target=id)=>({id:target,surface:'textile',choice,base});
 assert.equal((await get()).materialVersion,1);assert.equal((await get()).materials,undefined);
 const parallel=await Promise.all([put({moves:[move(id)]}),put({materials:[material('rug-bluegrey')]})]);
 assert.deepEqual(parallel.map(x=>x.status),[200,200]);
 let state=await get();assert.equal(state.pieces[id].pos[0],3);assert.equal(state.materials[id].textile.choice,'rug-bluegrey');
 assert.equal((await put({moves:[move(id,state.pieces[id].revision,5)]})).status,200);
 state=await get();assert.equal(state.materials[id].textile.choice,'rug-bluegrey');assert.equal(state.pieces[id].pos[0],5);
 const before=structuredClone(state);assert.equal((await put({moves:[move(other)],materials:[material('rug-sand',0)]})).status,409);
 assert.deepEqual(await get(),before);
 for(const materials of [[material('unknown')],[{...material('rug-sand'),surface:'wood'}],[material('rug-sand',0,'f-sofa-0')],[material('rug-sand'),material('rug-olive')],[{...material('original'),base:-1}],{}])assert.equal((await put({materials})).status,400);
 assert.deepEqual(await get(),before);
 const results=await Promise.all([put({materials:[material('rug-check',state.materials[id].textile.revision)]}),put({materials:[material('rug-stripe',state.materials[id].textile.revision)]})]);
 assert.deepEqual(results.map(x=>x.status),[200,409]);assert.equal((await results[1].json()).state.materialVersion,1);
 state=await get();assert.equal((await put({materials:[material('original',state.materials[id].textile.revision)]})).status,200);
 const reloaded=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();
 assert.equal(reloaded.materials[id].textile.choice,'original');assert.equal(reloaded.pieces[id].pos[0],5);
 // Future/unrecognized stored choices are retained by a cached old client's pose-only PUT.
 const raw=await ctx.storage.get('furniture-layout');raw.materials['f-future']={cloth:{choice:'future-v2',revision:raw.revision}};await ctx.storage.put('furniture-layout',raw);
 assert.equal((await put({moves:[move(other)]})).status,200);assert.deepEqual((await get()).materials['f-future'],raw.materials['f-future']);
});

test('fixed curtain surfaces share material patches without fictitious poses or changing rug compatibility', async () => {
 const M=await import('../src/materialcatalog.js');const {instance:r}=room();let count=0;
 const put=materials=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`997-${++count}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),materials})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(M.CURTAIN_MATERIAL_IDS.length,6);assert.equal(new Set(M.CURTAIN_MATERIAL_IDS).size,6);
 assert.deepEqual(M.MATERIAL_CHOICES.filter(c=>c.id!=='rug-longpile-bluegrey').map(c=>c.id).slice(0,6),['original','rug-sand','rug-bluegrey','rug-olive','rug-stripe','rug-check']);
 for(const id of M.CURTAIN_MATERIAL_IDS){
  const response=await put([{id,surface:'textile',choice:'curtain-stripe',base:0}]);assert.equal(response.status,200);
  const state=await response.json();assert.equal(state.materials[id].textile.choice,'curtain-stripe');assert.equal(state.pieces[id],undefined);
 }
 const before=await get();assert.deepEqual(before.pieces,{});
 for(const [id,choice] of [[M.CURTAIN_MATERIAL_IDS[0],'rug-bluegrey'],[M.RUG_MATERIAL_IDS[0],'curtain-bluegrey'],['f-curtain-guessed','curtain-sand']])assert.equal((await put([{id,surface:'textile',choice,base:0}])).status,400);
 assert.deepEqual(await get(),before);
 const id=M.CURTAIN_MATERIAL_IDS[0],base=before.materials[id].textile.revision;
 const conflict=await put([{id,surface:'textile',choice:'original',base:0}]);assert.equal(conflict.status,409);assert.equal((await conflict.json()).state.materialVersion,1);
 assert.equal((await put([{id,surface:'textile',choice:'original',base}])).status,200);
 // A cached pre-family client can still move a rug without losing any fixed curtain selection.
 const legacy=await r.fetch(request([move(M.RUG_MATERIAL_IDS[0])],codes[0],'997-legacy'));assert.equal(legacy.status,200);
 assert.equal((await get()).materials[M.CURTAIN_MATERIAL_IDS[1]].textile.choice,'curtain-stripe');
});


test('seven real upholstered seats accept only their family and preserve legacy poses/materials', async () => {
 const M=await import('../src/materialcatalog.js');const {instance:r}=room();let count=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1010-${++count}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(M.UPHOLSTERY_MATERIAL_IDS.length,7);assert.equal(new Set(M.UPHOLSTERY_MATERIAL_IDS).size,7);
 for(const id of M.UPHOLSTERY_MATERIAL_IDS){assert.equal((await put({materials:[{id,surface:'textile',choice:'upholstery-stripe',base:0}]})).status,200);}
 const before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const [id,choice] of [[M.UPHOLSTERY_MATERIAL_IDS[0],'rug-bluegrey'],[M.RUG_MATERIAL_IDS[0],'upholstery-bluegrey'],[M.CURTAIN_MATERIAL_IDS[0],'upholstery-check'],['f-sofa-guessed','upholstery-sand']])assert.equal((await put({materials:[{id,surface:'textile',choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const id=M.UPHOLSTERY_MATERIAL_IDS[0],base=before.materials[id].textile.revision;
 assert.equal((await put({moves:[move(id)]})).status,200);assert.equal((await get()).materials[id].textile.choice,'upholstery-stripe');
 assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base:0}]})).status,409);
 assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base}]})).status,200);
 const after=await get();assert.deepEqual(after.pieces[id].pos,move(id).pos);assert.equal(after.materials[id].textile.choice,'original');
 assert.equal(after.materials[M.UPHOLSTERY_MATERIAL_IDS[1]].textile.choice,'upholstery-stripe');
});


test('eight interior cushion/throw surfaces use independent revisions and retain all existing fields', async () => {
 const M=await import('../src/materialcatalog.js'), {instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1014-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.CUSHION_MATERIAL_SURFACES);assert.deepEqual(entries.map(([,s])=>s.length),[5,3]);
 const [id,surfaces]=entries[0],first=surfaces[0],second=surfaces[1];
 for(const [piece,parts] of entries)for(const surface of parts)assert.equal((await put({materials:[{id:piece,surface,choice:'upholstery-stripe',base:0}]})).status,200);
 const before=await get();assert.deepEqual(before.pieces,{});
 // Different surfaces may confirm concurrently from their own revision, despite global changes.
 const writes=await Promise.all([put({materials:[{id,surface:first,choice:'upholstery-sand',base:before.materials[id][first].revision}]}),put({materials:[{id,surface:second,choice:'upholstery-olive',base:before.materials[id][second].revision}]})]);assert.deepEqual(writes.map(r=>r.status),[200,200]);
 assert.equal((await put({materials:[{id,surface:first,choice:'original',base:before.materials[id][first].revision}]})).status,409);
 for(const [piece,surface,choice] of [[id,'cushion-guessed','upholstery-sand'],[entries[1][0],first,'upholstery-sand'],[M.RUG_MATERIAL_IDS[0],first,'upholstery-sand'],[id,first,'rug-check'],['f-sofa-guessed',first,'upholstery-check']])assert.equal((await put({materials:[{id:piece,surface,choice,base:0}]})).status,400);
 assert.equal((await put({moves:[move(id)],materials:[{id,surface:'textile',choice:'upholstery-bluegrey',base:0}]})).status,200);
 let after=await get();assert.equal(after.materials[id][first].choice,'upholstery-sand');assert.equal(after.materials[id][second].choice,'upholstery-olive');assert.equal(after.materials[id].textile.choice,'upholstery-bluegrey');assert.equal(after.pieces[id].pos[0],3);
 assert.equal((await put({moves:[move(id,after.pieces[id].revision,5)]})).status,200);
 after=await get();assert.equal(after.materials[id][first].choice,'upholstery-sand');assert.equal(after.materials[entries[1][0]][entries[1][1][0]].choice,'upholstery-stripe');
 const reload=await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json();assert.deepEqual(reload,after);
});

test('long-pile material is limited to the original living-room rug and survives independent pose writes', async () => {
  const { LONG_PILE_MATERIAL_IDS, RUG_MATERIAL_IDS, materialChoices } = await import('../src/materialcatalog.js');
  assert.equal(LONG_PILE_MATERIAL_IDS.length, 1);
  assert.equal(materialChoices('matta').some(c => c.id === 'rug-longpile-bluegrey'), false); // pre-feature UI calls omit object ID
  const id = LONG_PILE_MATERIAL_IDS[0], {instance:r} = room();
  let count=0;const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1009-${++count}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
  const choice = 'rug-longpile-bluegrey';
  assert.equal(materialChoices('matta', RUG_MATERIAL_IDS.find(x => x !== id)).some(c => c.id === choice), false);
  assert.equal((await put({ materials: [{ id, surface: 'textile', choice, base: 0 }] })).status, 200);
  for (const other of RUG_MATERIAL_IDS.filter(x => x !== id)) assert.equal((await put({ materials: [{ id: other, surface: 'textile', choice, base: 0 }] })).status, 400);
  const moved = await put({ moves: [{ id, pos: [4, 0, 10], quat: [0, 0, 0, 1], base: 0 }] });
  assert.equal(moved.status, 200);
  const state = await moved.json();
  assert.equal(state.materials[id].textile.choice, choice);
  assert.deepEqual(state.pieces[id].pos, [4, 0, 10]);
});


test('actual IDANAS frame material shares upholstery choices without enrolling wood beds or bedlinen', async () => {
 const M=await import('../src/materialcatalog.js'),C=await import('../src/config.js');const {instance:r}=room();let count=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1011-${++count}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.equal(M.BED_UPHOLSTERY_MATERIAL_IDS.length,1);const id=M.BED_UPHOLSTERY_MATERIAL_IDS[0];
 assert.equal(id,'f-bed-1-4.35-2.55-0-0');assert.equal(M.UPHOLSTERY_MATERIAL_IDS.length,7);
 assert.equal((await put({materials:[{id,surface:'textile',choice:'upholstery-check',base:0}]})).status,200);
 let state=await get();assert.equal(state.materialVersion,1);assert.equal(state.pieces[id],undefined);
 assert.equal((await put({moves:[move(id)]})).status,200);state=await get();assert.equal(state.materials[id].textile.choice,'upholstery-check');
 const before=structuredClone(state);
 for(const [testId,surface,choice] of [[id,'bedlinen','upholstery-sand'],[id,'textile','rug-check'],[id,'textile','curtain-sand'],['f-bed-guessed','textile','upholstery-sand'],...C.FURNITURE.filter(it=>['bunk','daybed'].includes(it.type)).map(it=>[`f-${it.type}-${it.level}-${it.x}-${it.z}-0-0`,'textile','upholstery-sand'])])assert.equal((await put({materials:[{id:testId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const base=state.materials[id].textile.revision;assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base:0}]})).status,409);
 assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base}]})).status,200);
 const after=await get();assert.equal(after.materials[id].textile.choice,'original');assert.deepEqual(after.pieces[id],before.pieces[id]);
});


test('three actual Verona fixed-pad surfaces preserve independent peers, base family and legacy poses', async () => {
 const M=await import('../src/materialcatalog.js'), {instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1012-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const ids=M.VERONA_UPHOLSTERY_MATERIAL_IDS;assert.equal(ids.length,3);assert.equal(new Set(ids).size,3);assert.equal(M.UPHOLSTERY_MATERIAL_IDS.length,7);
 for(const id of ids)assert.equal((await put({materials:[{id,surface:'textile',choice:'upholstery-stripe',base:0}]})).status,200);
 const before=await get();assert.deepEqual(before.pieces,{});
 for(const [id,surface,choice] of [['f-veronasofa-guessed','textile','upholstery-sand'],[ids[0],'cushion-chaise','upholstery-sand'],[ids[0],'textile','rug-check'],[ids[0],'textile','curtain-sand']])assert.equal((await put({materials:[{id,surface,choice,base:0}]})).status,400);
 const id=ids[0],base=before.materials[id].textile.revision;
 const results=await Promise.all([put({materials:[{id,surface:'textile',choice:'upholstery-check',base}]}),put({moves:[move(id)]})]);assert.deepEqual(results.map(r=>r.status),[200,200]);
 assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base}]})).status,409);
 let state=await get();assert.equal(state.materials[id].textile.choice,'upholstery-check');assert.equal(state.pieces[id].pos[0],3);assert.equal(state.materials[ids[1]].textile.choice,'upholstery-stripe');
 assert.equal((await put({materials:[{id,surface:'textile',choice:'original',base:state.materials[id].textile.revision}]})).status,200);
 state=await get();assert.equal(state.pieces[id].pos[0],3);assert.equal(state.materials[id].textile.choice,'original');
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('canonical outdoor cushion groups and box fleece preserve textile independence and legacy moves', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1015-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.PATIO_TEXTILE_SURFACES);assert.equal(entries.length,4);
 const modules=entries.filter(([,s])=>s[0]==='cushions'),box=entries.find(([,s])=>s[0]==='throw-folded');assert.equal(modules.length,3);assert.ok(box);
 assert.deepEqual(modules.map(([id])=>id),M.VERONA_UPHOLSTERY_MATERIAL_IDS);
 for(const [id,[surface]] of entries)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const [id,surface,choice] of [[box[0],'cushions','upholstery-sand'],[modules[0][0],'throw-folded','upholstery-sand'],['f-dynbox-guessed','throw-folded','upholstery-sand'],[box[0],'throw-folded','rug-check'],[modules[0][0],'cushions','curtain-sand']])assert.equal((await put({materials:[{id,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const id=modules[0][0],base=before.materials[id].cushions.revision;
 const result=await Promise.all([put({materials:[{id,surface:'cushions',choice:'upholstery-sand',base}]}),put({materials:[{id,surface:'textile',choice:'upholstery-olive',base:0}]}),put({moves:[move(id)]})]);assert.deepEqual(result.map(x=>x.status),[200,200,200]);
 assert.equal((await put({materials:[{id,surface:'cushions',choice:'original',base}]})).status,409);
 let state=await get();assert.equal(state.materials[id].cushions.choice,'upholstery-sand');assert.equal(state.materials[id].textile.choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);assert.equal(state.materials[box[0]]['throw-folded'].choice,'upholstery-check');
 assert.equal((await put({materials:[{id,surface:'cushions',choice:'original',base:state.materials[id].cushions.revision}]})).status,200);
 state=await get();assert.equal(state.materials[id].textile.choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('actual IDANAS five linen groups preserve independent frame, poses, revisions and older fields', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1019-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.DOUBLE_BED_LINEN_SURFACES);assert.equal(entries.length,1);const[id,surfaces]=entries[0];assert.equal(id,'f-bed-1-4.35-2.55-0-0');assert.equal(new Set(surfaces).size,5);
 for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 let before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const [badId,surface,choice]of[[id,'linen-invented','upholstery-sand'],[id,surfaces[0],'rug-check'],[id,surfaces[0],'curtain-sand'],['f-bunk-0',surfaces[0],'upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const changes=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base:before.materials[id][surfaces[0]].revision}]}),put({materials:[{id,surface:'textile',choice:'upholstery-olive',base:0}]}),put({moves:[{...move(id),unknownLegacyField:true}]})]);assert.deepEqual(changes.map(r=>r.status),[200,200,200]);
 let state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'upholstery-sand');assert.equal(state.materials[id].textile.choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:before.materials[id][surfaces[0]].revision}]})).status,409);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);
 state=await get();assert.equal(state.materials[id].textile.choice,'upholstery-olive');for(const s of surfaces.slice(1))assert.equal(state.materials[id][s].choice,'upholstery-check');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('both actual MYDALs authorize six independent linen surfaces and preserve legacy moves', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1020-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.BUNK_LINEN_SURFACES);assert.equal(entries.length,2);
 for(const[id,surfaces]of entries){assert.equal(surfaces.length,6);assert.equal(new Set(surfaces).size,6);for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);}
 const[id,surfaces]=entries[0],before=await get();
 for(const[badId,surface,choice]of[[id,'textile','upholstery-sand'],[id,'upper-invented','upholstery-sand'],[id,surfaces[0],'rug-check'],['f-bunk-guessed',surfaces[0],'upholstery-sand'],['f-daybed-1-0-0-0-0',surfaces[0],'upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const changes=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base:before.materials[id][surfaces[0]].revision}]}),put({materials:[{id,surface:surfaces[3],choice:'upholstery-olive',base:before.materials[id][surfaces[3]].revision}]}),put({moves:[move(id)]})]);assert.deepEqual(changes.map(r=>r.status),[200,200,200]);
 let state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'upholstery-sand');assert.equal(state.materials[id][surfaces[3]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:before.materials[id][surfaces[0]].revision}]})).status,409);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);
 state=await get();assert.equal(state.materials[id][surfaces[3]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('actual HEMNES eight textile groups preserve originals, independent revisions and legacy poses', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1021-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.DAYBED_LINEN_SURFACES);assert.equal(entries.length,1);const[id,surfaces]=entries[0];assert.equal(id,'f-daybed-1-0.66-11.078700000000001-0-0');assert.equal(new Set(surfaces).size,8);
 for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const [badId,surface,choice]of[[id,'textile','upholstery-sand'],[id,'linen-invented','upholstery-sand'],[id,surfaces[0],'rug-check'],[id,surfaces[0],'curtain-sand'],['f-daybed-guessed',surfaces[0],'upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const base=before.materials[id][surfaces[0]].revision;
 const results=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base}]}),put({materials:[{id,surface:surfaces[1],choice:'upholstery-olive',base:before.materials[id][surfaces[1]].revision}]}),put({moves:[{...move(id),unknownLegacyField:true}]})]);assert.deepEqual(results.map(x=>x.status),[200,200,200]);
 const conflict=await put({materials:[{id,surface:surfaces[0],choice:'original',base}]});assert.equal(conflict.status,409);assert.equal((await conflict.json()).state.materialVersion,1);
 let state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'upholstery-sand');assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);
 state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'original');assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');for(const s of surfaces.slice(2))assert.equal(state.materials[id][s].choice,'upholstery-check');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('six actual speaker textile surfaces preserve independent objects, legacy poses and revisions', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1027-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 assert.deepEqual(M.SPEAKER_MATERIAL_IDS,['f-symfonisk-1-4.5665000000000004-0.33-0-0','f-symfonisk-0-4.48-0.33-0-0','f-nesthub-0-3.82-0.35-0-0','f-nestmini-0-0.2018-11.6-0-0','f-nestmini-1-1.5418-6.014-0-0','f-symfonisk-0-4.55-12.3-0-0']);
 for(const id of M.SPEAKER_MATERIAL_IDS)assert.equal((await put({materials:[{id,surface:'speaker-fabric',choice:'upholstery-check',base:0}]})).status,200);
 const before=await get(),id=M.SPEAKER_MATERIAL_IDS[0];assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const[badId,surface,choice]of[[id,'textile','upholstery-sand'],[id,'glass','upholstery-sand'],[id,'speaker-fabric','rug-check'],[id,'speaker-fabric','curtain-sand'],['f-nestmini-guessed','speaker-fabric','upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const base=before.materials[id]['speaker-fabric'].revision;
 const results=await Promise.all([put({materials:[{id,surface:'speaker-fabric',choice:'upholstery-sand',base}]}),put({moves:[{...move(id),unknownLegacyField:true}]})]);assert.deepEqual(results.map(x=>x.status),[200,200]);
 assert.equal((await put({materials:[{id,surface:'speaker-fabric',choice:'original',base}]})).status,409);
 let state=await get();assert.equal(state.materials[id]['speaker-fabric'].choice,'upholstery-sand');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface:'speaker-fabric',choice:'original',base:state.materials[id]['speaker-fabric'].revision}]})).status,200);
 state=await get();for(const other of M.SPEAKER_MATERIAL_IDS.slice(1))assert.equal(state.materials[other]['speaker-fabric'].choice,'upholstery-check');assert.equal(state.materials[id]['speaker-fabric'].choice,'original');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('actual canopy and two shade surfaces preserve independent choices, legacy poses and conflicts', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1026-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.SHADE_CANOPY_SURFACES);assert.deepEqual(entries.map(([id,[surface]])=>[id,surface]).sort(),[['f-tubelamp-0-5.391-7.964-0-0','shade'],['f-dani-1-3.655-6.885-0-0','shade'],['f-parasol-0-4.5-15.55-0-0','canopy']].sort());
 for(const[id,[surface]] of entries)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 const[id,[surface]]=entries[0],other=entries[1];
 for(const[badId,badSurface,choice]of[[id,'textile','upholstery-sand'],[id,surface,'rug-check'],[id,surface,'curtain-sand'],['f-parasol-guessed','canopy','upholstery-sand'],['f-dani-1-3.655-6.885-0-0','canopy','upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface:badSurface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const base=before.materials[id][surface].revision;const changes=await Promise.all([put({materials:[{id,surface,choice:'upholstery-stripe',base}]}),put({materials:[{id:other[0],surface:other[1][0],choice:'upholstery-olive',base:before.materials[other[0]][other[1][0]].revision}]}),put({moves:[{...move(id),legacyUnknown:true}]})]);assert.deepEqual(changes.map(x=>x.status),[200,200,200]);
 const stale=await put({materials:[{id,surface,choice:'original',base}]});assert.equal(stale.status,409);assert.equal((await stale.json()).state.materialVersion,1);
 let state=await get();assert.equal(state.materials[id][surface].choice,'upholstery-stripe');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface,choice:'original',base:state.materials[id][surface].revision}]})).status,200);
 state=await get();assert.equal(state.materials[id][surface].choice,'original');assert.equal(state.materials[other[0]][other[1][0]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('nine actual decorative hanging surfaces preserve HallCare exclusion and independent legacy moves', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1028-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();const entries=Object.entries(M.HANGING_MATERIAL_SURFACES);assert.equal(entries.length,4);assert.equal(entries.reduce((n,[id,s])=>n+s.length,0),9);
 const hall='f-coatrack-0-0.34-1.315-0-0';assert.deepEqual(M.HANGING_MATERIAL_SURFACES[hall],['garment-coat-2','garment-puffer-4','beanie']);
 for(const[id,surfaces]of entries)for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get();for(const[id,surface,choice]of[[hall,'garment-shell-0','upholstery-sand'],[hall,'textile','upholstery-sand'],[entries[1][0],entries[1][1][0],'rug-check'],['f-hookrail-guessed','garment-hoodie-3','upholstery-sand'],[hall,'garment-coat-2','curtain-sand']])assert.equal((await put({materials:[{id,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);const[id,surfaces]=entries.find(([id])=>id.includes('hookrail'));
 const changes=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base:before.materials[id][surfaces[0]].revision}]}),put({materials:[{id,surface:surfaces[1],choice:'upholstery-olive',base:before.materials[id][surfaces[1]].revision}]}),put({moves:[{...move(id),unknownOldField:true}]})]);assert.deepEqual(changes.map(r=>r.status),[200,200,200]);
 let state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'upholstery-sand');assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:before.materials[id][surfaces[0]].revision}]})).status,409);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);state=await get();assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('seven actual towel surfaces preserve independent choices, Original and legacy poses', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1029-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.TOWEL_MATERIAL_SURFACES);assert.equal(entries.length,5);assert.equal(entries.reduce((n,[id,s])=>n+s.length,0),7);
 assert.deepEqual(M.TOWEL_MATERIAL_SURFACES,{'f-ragrund-1-2.9200000000000004-0.9199999999999999-0-0':['towel'],'f-towelhooks-1-0.395-7.048-0-0':['towel-1.1','towel-2.7'],'f-towelhooks-0-0.75-5.140000000000001-0-0':['towel-1.1','towel-2.7'],'f-towelhooks-0-0.78-4.845-0-0':['towel-4.2'],'f-kitchen-oven-towel':['towel']});
 for(const[id,surfaces]of entries)for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get();assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 const[id,surfaces]=entries.find(([id,s])=>s.length===2);
 for(const[badId,surface,choice]of[[id,'towel-3.3','upholstery-sand'],[id,'textile','upholstery-sand'],[id,surfaces[0],'rug-check'],['f-kitchen-towel-guessed','towel','upholstery-sand'],['f-kitchen-oven-towel','towel-3.3','upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const results=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base:before.materials[id][surfaces[0]].revision}]}),put({materials:[{id,surface:surfaces[1],choice:'upholstery-olive',base:before.materials[id][surfaces[1]].revision}]}),put({moves:[{...move(id),unknownLegacyField:true}]})]);assert.deepEqual(results.map(x=>x.status),[200,200,200]);
 const conflict=await put({materials:[{id,surface:surfaces[0],choice:'original',base:before.materials[id][surfaces[0]].revision}]});assert.equal(conflict.status,409);assert.equal((await conflict.json()).state.materialVersion,1);
 let state=await get();assert.equal(state.pieces[id].pos[0],3);assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);
 state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'original');assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});


test('the actual KLK accepts only four semantic cloth groups with independent poses and revisions', async () => {
 const M=await import('../src/materialcatalog.js'),{instance:r,ctx}=room();let serial=0;
 const put=b=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':`1030-${++serial}`},body:JSON.stringify({credential:privateCodeCredential(codes[0]),...b})}));
 const get=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const entries=Object.entries(M.CLOSET_TEXTILE_SURFACES);assert.deepEqual(entries.map(x=>x[0]),['f-klk-1-4.725-4.88-0-0']);assert.deepEqual(entries.map(x=>x[1].length),[4]);
 for(const[id,surfaces]of entries)for(const surface of surfaces)assert.equal((await put({materials:[{id,surface,choice:'upholstery-check',base:0}]})).status,200);
 const before=await get(),[id,surfaces]=entries[0],gone='f-smastad-1-0.6060000000000001-8.093-0-0';assert.equal(before.materialVersion,1);assert.deepEqual(before.pieces,{});
 for(const[badId,surface,choice]of[[id,'textile','upholstery-sand'],[id,'cap','upholstery-sand'],[gone,'cap','upholstery-sand'],[id,'towels','rug-check'],[id,'towels','curtain-sand'],['f-klk-guessed','towels','upholstery-sand']])assert.equal((await put({materials:[{id:badId,surface,choice,base:0}]})).status,400);
 assert.deepEqual(await get(),before);
 const base=before.materials[id][surfaces[0]].revision;
 const results=await Promise.all([put({materials:[{id,surface:surfaces[0],choice:'upholstery-sand',base}]}),put({materials:[{id,surface:surfaces[1],choice:'upholstery-olive',base:before.materials[id][surfaces[1]].revision}]}),put({moves:[{...move(id),unknownLegacyField:true}]})]);assert.deepEqual(results.map(x=>x.status),[200,200,200]);
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base}]})).status,409);
 let state=await get();assert.equal(state.materials[id][surfaces[0]].choice,'upholstery-sand');assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);for(const surface of surfaces.slice(2))assert.equal(state.materials[id][surface].choice,'upholstery-check');
 assert.equal((await put({materials:[{id,surface:surfaces[0],choice:'original',base:state.materials[id][surfaces[0]].revision}]})).status,200);state=await get();assert.equal(state.materials[id][surfaces[1]].choice,'upholstery-olive');assert.equal(state.pieces[id].pos[0],3);
 assert.deepEqual(await(await new DrawingRoom(ctx,{}).fetch(new Request('https://test/furniture'))).json(),state);
});

test('loft desks save separately per bunk and preserve the original bedding (#3451)', async () => {
  const { BUNK_LINEN_SURFACES } = await import('../src/materialcatalog.js');
  const [first, second] = Object.keys(BUNK_LINEN_SURFACES), linen = BUNK_LINEN_SURFACES[first][0];
  const { instance, ctx } = room();
  let writes = 0;
  const put = (id, choice, base = 0, surface = 'variant') => instance.fetch(new Request('https://test/furniture', {
    method: 'PUT', headers: { 'CF-Connecting-IP': 'loft-' + ++writes },
    body: JSON.stringify({ credential: privateCodeCredential(codes[0]), materials: [{ id, surface, choice, base }] }),
  }));
  const read = async () => (await new DrawingRoom(ctx, {}).fetch(new Request('https://test/furniture'))).json();
  assert.equal((await put(first, 'upholstery-sand', 0, linen)).status, 200);
  assert.equal((await put(second, 'loft-none-0')).status, 200);
  let base = 0;
  for (const computer of ['none', 'laptop', 'desktop']) for (let flags = 0; flags < 8; flags++) {
    const choice = 'loft-' + computer + '-' + flags;
    assert.equal((await put(first, choice, base)).status, 200);
    const stored = (await read()).materials[first].variant;
    assert.equal(stored.choice, choice);
    base = stored.revision;
  }
  assert.equal((await put(first, 'original', base - 1)).status, 409);
  for (const bad of ['loft-desktop-8', 'loft-none-00', 'loft-mac-0', 'corner']) {
    assert.equal((await put(first, bad, base)).status, 400);
  }
  assert.equal((await put('f-tillydesk-1-2.292-9.43-0-0', 'loft-none-0')).status, 400);
  assert.equal((await put(first, 'original', base)).status, 200);
  const state = await read();
  assert.equal(state.materials[first].variant.choice, 'original');
  assert.equal(state.materials[first][linen].choice, 'upholstery-sand');
  assert.equal(state.materials[second].variant.choice, 'loft-none-0');
  assert.deepEqual(state.pieces, {});
});
test('#3545: a copy is an ordinary entry with the choices of its original; only a copy in Förrådet can be removed',async()=>{
 const {instance:r}=room(),read=async()=>await(await r.fetch(new Request('https://test/furniture'))).json();
 const sofa=CONFIG_IDS.find(id=>id.startsWith('f-sofa-')),copy=copyId(1,sofa);let n=0;const put=(body)=>r.fetch(new Request('https://test/furniture',{method:'PUT',headers:{'CF-Connecting-IP':'copy-'+n++},body:JSON.stringify({code:codes[0],...body})}));
 const made={moves:[move(copy)],materials:[{id:copy,surface:'textile',choice:'upholstery-olive',base:0}]};
 const both=await Promise.all([put(made),put(made)]);assert.deepEqual(both.map(x=>x.status),[200,409],'two players get a number each');
 assert.equal((await read()).materials[copy].textile.choice,'upholstery-olive');
 assert.equal((await put({materials:[{id:copyId(2,'f-hat-1'),surface:'textile',choice:'upholstery-olive',base:0}]})).status,400);
 const remove=(id,base)=>put({moves:[{id,base,remove:true}]});
 assert.equal((await remove(copy,1)).status,409,'not while it stands out');
 assert.equal((await put({moves:[{...move(copy,1),stored:true},{...move(sofa),stored:true}]})).status,200);
 assert.equal((await remove(copy,1)).status,409);assert.equal((await remove(sofa,2)).status,400,'an original is never removed');
 assert.equal((await put({moves:[{id:copy,base:2,remove:1}]})).status,400);
 assert.equal((await remove(copy,2)).status,200);
 const state=await read();assert.equal(copy in state.pieces,false);assert.equal(copy in state.materials,false);assert.equal(state.pieces[sofa].stored,true);
});
test('#3545: the home has a limit for copies, and those there are can still be moved',async()=>{
 const {instance:r}=room(),id=n=>copyId(n,'f-sofa-0-1-2-0-0'),ids=Array.from({length:PIECE_COPIES.max},(_,i)=>id(i+1));
 assert.equal((await r.fetch(request(ids.map(i=>move(i)),codes[0],'many-1'))).status,200);
 const full=await r.fetch(request([move(id(900))],codes[0],'many-2'));assert.equal(full.status,409);assert.equal((await full.json()).error,'copies');
 assert.equal((await r.fetch(request([move(ids[0],1,7)],codes[0],'many-3'))).status,200);
});
