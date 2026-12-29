// Stand-in for a local dry run only. Does not verify Windows.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {setTimeout as sleep} from 'node:timers/promises';
const [port,link]=process.argv.slice(2);
assert(/^\d+$/.test(port) && +port>=1024 && +port<=65535 && link);
const ws=new WebSocket('ws://127.0.0.1:'+port+'/players');
let me, last;
ws.onmessage=e=>{
  if(e.data==='q') return;
  const m=JSON.parse(e.data);
  if(m.t==='w') me=m.i;
  if(m.t==='s' && m.i!==me && m.p) last=m.p;
};
await new Promise((ok,fail)=>{ws.onopen=ok;ws.onerror=fail;});
let x=2.875;
const pulse=setInterval(()=>ws.send(JSON.stringify({p:[x,0,-13.85],r:0,score:0})),200);
const ping=setInterval(()=>ws.send('p'),10000);
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[2]-b[2]);
async function received(key) {
  const file=link+'/'+key+'.json';
  for(let i=0;i<4800;i++){
    if(last && fs.existsSync(file) && distance(last,JSON.parse(fs.readFileSync(file)).web.p)<.15) {
      console.log(key,last);
      return last;
    }
    await sleep(250);
  }
  throw Error('Missing '+key);
}
try {
  const first=await received('web-ready');
  for(let i=0;i<8;i++){x+=.1;await sleep(200);}
  fs.writeFileSync(link+'/windows-moved','');
  const second=await received('web-moved');
  assert(distance(first,second)>=.5);
  fs.writeFileSync(link+'/windows-seen','');
  await sleep(1000);
} finally {
  clearInterval(pulse);clearInterval(ping);ws.close();
}
