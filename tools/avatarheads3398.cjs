const assert=require('node:assert/strict');
const fs=require('node:fs');
const kit=require('./testkit.cjs');
const {benchmark}=require('./avatarheads3396.cjs');
const [,,origin,out,mode='all']=process.argv;
fs.mkdirSync(out,{recursive:true});
const rows={
  olof:[1,2,3,4].map(glasses=>({glasses,olofPortrait:true})),
  hair:[0,1,2,3,4].map(style=>({style})),
  beard:[{facial:1},{facial:2},{facial:3},{facial:3,beardCut:2},{beardCut:1}],
  hats:[1,2,3,4].map((hat,i)=>({hat,style:[0,1,4,2][i]})),
  glasses:[1,2,3,4].map((glasses,i)=>({glasses,earrings:i+1})),
  extras:[{phones:1},{phones:2},{hat:3,phones:1},{style:1,cut:2},{suit:true}]
};
async function map(page,group,angle,name){
  const bytes=await page.evaluate(async({group,angle})=>{
    const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
    const size=262;
    canvas.width=size*group.length;canvas.height=size*3;
    H.renderer.setSize(canvas.width,size);
    for(const [row,headWidth] of [0,4,8].entries()){
      const people=group.map(extra=>({...H.looks[0],skin:0xc39178,style:0,gender:row===0?1:0,
        headWidth,bodyBuild:headWidth,age:row*3,hair:0x43281c,...extra}));
      if(group[0].olofPortrait){const {resetLook}=await import('/src/olofname.js');people.splice(0,people.length,...group.map(x=>({...resetLook('Olof'),...x})));}
      H.setLooks(people);
      await Promise.all(H.avatars.map(a=>a.ensurePortrait()));
      if(H.avatars.some(a=>!a.portrait))throw Error('Missing face');
      H.avatars.forEach((a,i)=>{if(group[i].suit)a.setSuit(true);});
      H.draw(group[0].olofPortrait?['front','quarter','profile'][row]:angle,false,.363);
      ctx.drawImage(H.renderer.domElement,0,row*size);
    }
    return canvas.toDataURL('image/png').split(',')[1];
  },{group,angle});
  fs.writeFileSync(out+'/'+name+'.png',Buffer.from(bytes,'base64'));
  console.log(name);
}
// The second document has its own decoder, renderer and player id seed.
async function player(page,code){
  return page.evaluate(async code=>{
    const {newPlayerLook, decodeAvatarLook, encodeAvatarWireLook}=await import('/src/config.js');
    const look=code? decodeAvatarLook(code,'remote-3398'):{...newPlayerLook('Spegel 7'),glasses:2,age:4,bodyBuild:7,style:1,headWidth:7,face:2};
    H.renderer.setSize(300,300);
    H.setLooks([look]);
    await H.avatars[0].ensurePortrait();
    H.draw('quarter',false,.36);
    if(!H.avatars[0].portrait)throw Error('Missing head');
    return {image:H.renderer.domElement.toDataURL(),code:encodeAvatarWireLook(look)};
  },code);
}

async function people(page) {
  const img=await page.evaluate(async()=>{
    const {newPlayerLook}=await import('/src/config.js');
    const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
    canvas.width=1048;canvas.height=786;
    H.renderer.setSize(canvas.width,262);
    for(let i=0;i<3;i++){
      H.setLooks(Array.from({length:4},(_,j)=>newPlayerLook('Spegel '+(Math.imul(i*4+j+1,0x9e3779b1)>>>0).toString(36))));
      await Promise.all(H.avatars.map(a=>a.ensurePortrait()));
      if(H.avatars.some(a=>!a.portrait))throw Error('Missing face');
      H.draw('front',false,.346);
      ctx.drawImage(H.renderer.domElement,0,i*262);
    }
    return canvas.toDataURL().split(',')[1];
  });
  fs.writeFileSync(out+'/players.png',Buffer.from(img,'base64'));
}

async function cards(page) {
  await page.evaluate(async()=>{
    const {drawPlayerPortrait,portraitThumb}=await import('/src/playerportraits.js');
    const {newPlayerLook,encodeAvatarWireLook}=await import('/src/config.js');
    const {resetLook}=await import('/src/olofname.js');
    const div=document.createElement('div');
    div.id='cards';
    document.body.prepend(div);
    div.style='display:flex;width:fit-content;align-items:center';
    for(const look of [newPlayerLook('Spegel 0'),newPlayerLook('Spegel 2'),resetLook('Olof',1)]){
      const code=encodeAvatarWireLook(look);
      const canvas=document.createElement('canvas');
      div.append(portraitThumb(code,96),canvas);
      drawPlayerPortrait(canvas,code);
    }
  });
  await page.waitForFunction(()=>document.querySelectorAll('#cards [data-rendered]').length===3,null,{timeout:150000});
  await page.locator('#cards').screenshot({path:out+'/cards.png'});
}

(async()=>{
  const browser=await kit.launch();
  try{
    const page=await browser.newPage({viewport:{width:1600,height:840}});
    const errors=[];
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
    page.on('console',m=>{if(m.type()==='warning'||m.type()==='error')console.log(m.text().slice(0,800));if(m.type()==='error'&&!m.text().includes('404'))errors.push(m.text());});
    await page.goto(origin+'/tools/verify-avatar-head.html');
    await page.waitForFunction(()=>window.__ready,null,{timeout:90000});
    for(const [k,row] of Object.entries(rows))if(mode==='all'||mode.includes(k))await map(page,row,mode.includes('profile')?'profile':k==='beard'?'front':'quarter',k+(mode.includes('profile')?'-profile':''));
    if(mode==='all'||mode.includes('players')){
      await people(page);
      const a=await player(page);
      await page.reload();
      await page.waitForFunction(()=>window.__ready,null,{timeout:90000});
      const b=await player(page,a.code);
      assert.equal(a.code,b.code);
      assert.ok(a.image===b.image,'The local and remote pictures must be pixel-identical');
      fs.writeFileSync(out+'/clients.png',Buffer.from(a.image.split(',')[1],'base64'));
      console.log('Same pixels for both clients',a.code);
      await cards(page);
    }
    if(mode==='all'||mode.includes('bench')){
      const result={};
      for(const tier of ['desktop','phone']){
        await page.goto(origin+'/tools/verify-avatar-head.html?'+(tier==='phone'?'lowmem':'test'));
        await page.waitForFunction(()=>window.__ready,null,{timeout:90000});
        result[tier]=await benchmark(page,true);
        assert.ok(result[tier].downloads.some(([path])=>path.includes('avatar-head-'+tier+'.bin')));
        console.log(tier,result[tier].medianMs);
      }
      fs.writeFileSync(out+'/result.json',JSON.stringify(result,null,2)+'\n');
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
