import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanWelcomeScores, welcomeScores } from '../src/welcome.js';
import { STARTUP, LEADERBOARD } from '../src/config.js';

test('welcome scores accept bounded plain names and finite positive scores only', () => {
  assert.deepEqual(cleanWelcomeScores({ rows: [] }, 5), []);
  const rows = cleanWelcomeScores([{name:'  Ada  ',score:12.8},{name:'',score:0},{name:'<img onerror=alert(1)>',score:3},null,{name:'Bad',score:'9'},{name:'NaN',score:NaN},{name:'Negative',score:-1}], 3);
  assert.deepEqual(rows, [{name:'Ada',score:12},{name:'Anonym',score:0},{name:'<img onerror=alert(1',score:3}]);
  assert.equal(cleanWelcomeScores(Array.from({length:50},(_,i)=>({name:'Person'+i,score:i})),LEADERBOARD.show).length,LEADERBOARD.show);
});
test('disabled welcome makes no request and performs no storage operation', async () => {
  let requests = 0;
  assert.deepEqual(await welcomeScores('',{fetcher:()=>{requests++}}),{rows:[],state:'off'});
  assert.equal(requests,0);
});
test('successful and empty replies are independent read-only GETs', async () => {
  let seen;
  const result = await welcomeScores('https://example.test/',{timeout:STARTUP.welcomeScoresTimeout,limit:2,fetcher:async(url,opts)=>{seen={url,opts};return {ok:true,json:async()=>[{name:'Lunden',score:15}]}}});
  assert.equal(seen.url,'https://example.test/scores');assert.equal(seen.opts.cache,'no-store');assert(!seen.opts.body);assert(!seen.opts.method);
  assert.deepEqual(result,{rows:[{name:'Lunden',score:15}],state:'ready'});
  assert.deepEqual(await welcomeScores('x',{timeout:20,limit:2,fetcher:async()=>({ok:true,json:async()=>[]})}),{rows:[],state:'empty'});
});
test('HTTP, JSON and network errors quietly release optional scores', async () => {
  for(const fetcher of [async()=>({ok:false}),async()=>({ok:true,json:async()=>{throw Error('bad JSON')}}),async()=>{throw Error('offline')}]) {
    assert.deepEqual(await welcomeScores('x',{timeout:20,limit:2,fetcher}),{rows:[],state:'unavailable'});
  }
});
test('stalled optional score body is aborted within its own deadline', async () => {
  let aborted = false;
  const result=await welcomeScores('x',{timeout:20,limit:2,fetcher:async(url,{signal})=>({ok:true,json:()=>new Promise((resolve,reject)=>{signal.addEventListener('abort',()=>{aborted=true;reject(Error('aborted'))},{once:true})})})});
  assert.equal(aborted,true);assert.equal(result.state,'unavailable');
});
test('#3507: a reply that arrived while the phone was busy counts, and a failed read is tried again', async () => {
  const ok = { ok: true, json: async () => [{ name: 'Lunden', score: 15 }] };
  // the reply is there after 5 ms, but nothing is handled until the page has been busy past the deadline
  const late = (url, { signal }) => new Promise((done, fail) => { signal.addEventListener('abort', () => fail(Error('aborted'))); setTimeout(() => setTimeout(() => done(ok), 5), 5); });
  const busy = welcomeScores('x', { timeout: 20, grace: 200, limit: 2, fetcher: late });
  await new Promise(r => setTimeout(r, 1)); const end = performance.now() + 60; while (performance.now() < end);
  assert.equal((await busy).state, 'ready');
  let reads = 0; const flaky = async () => { if (++reads < 3) throw Error('offline'); return ok; };
  assert.equal((await welcomeScores('x', { timeout: 20, tries: 4, pause: 1, limit: 2, fetcher: flaky })).state, 'ready'); assert.equal(reads, 3);
  reads = -9; assert.equal((await welcomeScores('x', { timeout: 20, tries: 4, pause: 1, limit: 2, fetcher: flaky })).state, 'unavailable'); assert.equal(reads, -5, 'four reads, then the message');
  assert(STARTUP.welcomeScoresTries > 1 && STARTUP.welcomeScoresGrace > 0);
});
