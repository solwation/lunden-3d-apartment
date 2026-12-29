// #3397. Run via build-avatar-heads.mjs --skin to use the exact reference
// pose that the browser reads from both LHD1 meshes. See models/ATTRIBUTION.md.
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const sharp = createRequire(import.meta.url)('sharp');
const dir = process.env.HM_SKINS || join(homedir(),'.cache/lunden/skins');
const sources = [
  ['01',1578,'OnlyTheGhosts','onlytheghosts_young_eurasian_female','young_eurasian_female_diffuse.png'],
  ['01',1133,'MargaretToigo','toigo_light_skin_female_bronze','young_lightskinned_female_diffuse_Bronze.png'],
  ['01',1579,'OnlyTheGhosts','onlytheghosts_middle_aged_eurasian_female','middleage_eurasian_female_diffuse.png'],
  ['01',1580,'OnlyTheGhosts','onlytheghosts_old_eurasian_female','old_eurasian_female_diffuse.png'],
  ['02',1136,'MargaretToigo','toigo_light_skin_male_bronze','young_lightskinned_male_diffuse_Bronze.png'],
  ['02',850,'Mindfront','mindfront_aksel_skin','Aksel_Skin_diffuse.png'],
  ['02',526,'Mindfront','mindfront_skin_male_african_middleage','skin_male_african_middleage.png'],
  ['02',1581,'OnlyTheGhosts','onlytheghosts_old_eurasian_male','old_eurasian_male_diffuse.png']
];
const sha = {
  '01':'7495ab99287053bd19ff1636114e64b608994d9f7437fea6cc75ea387f96dba9',
  '02':'1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae'
};
async function cached(name,url) {
  const local = join(dir,name);
  try { return await readFile(local); }
  catch(e) {
    if (e.code!=='ENOENT'||process.env.NO_NETWORK) throw e;
    await mkdir(dir,{recursive:true});
    execFileSync('curl',['--retry','2','-fsSLo',local,url]);
    return readFile(local);
  }
}

// Verify each published asset row individually, including author and asset ID.
// Only the named diffuse PNG is read out of a hash-checked CC0 archive.
async function verify() {
  for (const pack of Object.keys(sha)) {
    const name = 'skins'+pack+'_cc0.zip';
    const html = await cached(pack+'.html','https://static.makehumancommunity.org/assets/assetpacks/skins'+pack+'.html');
    const rows = html.toString().split('</tr>');
    for (const [id,node,author,asset] of sources) if (pack===id) {
      const row = rows.find(r=>r.includes('<td>'+asset+'</td>'));
      if (!row?.includes('<td>'+author+'</td>')||!row.includes('/node/'+node+'"')||!row.includes('<td>CC0</td>')) {
        throw Error('Missing CC0 confirmation for '+asset);
      }
      console.log(asset,author,node,'CC0');
    }
    const bytes = await cached(name,'https://files.makehumancommunity.org/asset_packs/skins'+pack+'/'+name);
    if (createHash('sha256').update(bytes).digest('hex')!==sha[pack]) throw Error('Unexpected '+name);
  }
}

const size = 640;
const clamp = x=>Math.max(0,Math.min(1,x));
// Project all hm08 body corners onto one cylinder around the head. Choosing
// the outermost hit handles the crease of the nostrils and the folded lips.
function projection(ref,faces,uv) {
  const pixels = size*size, depth = new Float32Array(pixels), tex = new Float32Array(2*pixels);
  const pts = ref.map(([x,y,z])=>[size*(.5+Math.atan2(x,z+76)/3.2),size*(.48-y/240),Math.hypot(x,z+76)]);
  for (const face of faces) {
    if (face.some(i=>ref[i][1]<-128||ref[i][2]<-88)) continue;
    for (let j=2;j<face.length;j++) {
      const tri=[0,j-1,j];
      const [[x,y,z],[bx,by,bz],[cx,cy,cz]]=tri.map(k=>pts[face[k]]);
      const [[u,v],[ub,vb],[uc,vc]]=tri.map(k=>uv.get(face)[k]);
      const det=(bx-x)*(cy-y)-(by-y)*(cx-x);
      if (!det) continue;
      for(let py=Math.max(0,Math.floor(Math.min(y,by,cy)));py<Math.min(size,Math.max(y,by,cy));py++) {
        for(let px=Math.max(0,Math.floor(Math.min(x,bx,cx)));px<Math.min(size,Math.max(x,bx,cx));px++) {
          const b=((px+.5-x)*(cy-y)-(py+.5-y)*(cx-x))/det;
          const c=((py+.5-y)*(bx-x)-(px+.5-x)*(by-y))/det;
          const a=1-b-c, k=py*size+px, d=a*z+b*bz+c*cz;
          if (a<0||b<0||c<0||d<=depth[k]) continue;
          depth[k]=d;
          tex[2*k]=a*u+b*ub+c*uc;
          tex[2*k+1]=1-(a*v+b*vb+c*vc);
        }
      }
    }
  }
  return {depth,tex};
}

async function tile([pack,, ,asset,file],{depth,tex}) {
  const png = execFileSync('python3',['-c','import sys,zipfile;sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read(sys.argv[2]))',
    join(dir,'skins'+pack+'_cc0.zip'),'skins/'+asset+'/'+file],{maxBuffer:48*1024*1024});
  const {data,info} = await sharp(png).greyscale().raw().toBuffer({resolveWithObject:true});
  const image = Buffer.alloc(depth.length,128);
  for(let i=0;i<image.length;i++) if(depth[i]) {
    const x=Math.floor(tex[2*i]*info.width), y=Math.floor(tex[2*i+1]*info.height);
    image[i]=data[y*info.width+x];
  }
  const raw={width:size,height:size,channels:1};
  const mean = await sharp(image,{raw}).blur(15).greyscale().raw().toBuffer();
  // Aksel has painted injuries on one side. Retain only texture shared
  // by both sides of the face, leaving all marks to the mirror controls.
  const paired=asset==='mindfront_aksel_skin' && Buffer.from(image);
  for(let i=0;i<image.length;i++) {
    const angle=Math.abs((i%size+.5)/size-.5)*3.2;
    const y=(.48-(Math.floor(i/size)+.5)/size)*240;
    // The Mindfront sources also contain a hairline. Keep that out of the
    // skin layer so bald heads and the mirror's hair choice stay independent.
    const top=asset.startsWith('mindfront_') ? 50-8*angle : 84;
    const fade=clamp((1.45-angle)/.52)*clamp((y+111)/20)*clamp((top-y)/25)*clamp((depth[i]-53)/16);
    // Keep local contrast only. A single grey channel cannot carry source pigmentation.
    let delta=Math.log((image[i]+14)/(mean[i]+14));
    if (paired) {
      const j=i+(size-1)-2*(i%size);
      const other=Math.log((paired[j]+14)/(mean[j]+14));
      delta=delta*other>0 ? Math.sign(delta)*Math.min(Math.abs(delta),Math.abs(other),.085) : 0;
    }
    image[i]=128+Math.round(fade*Math.max(-95,Math.min(78,delta*355)));
  }
  return {input:image,raw};
}

export async function buildSkin(ref,faces,uv) {
  await verify();
  sharp.cache(false);
  const map = projection(ref,faces,uv);
  const tiles=[];
  for (const [i,source] of sources.entries()) {
    tiles.push({...await tile(source,map),left:i%4*size,top:Math.floor(i/4)*size});
  }
  const width=4*size,height=2*size;
  const atlas=await sharp({create:{width,height,channels:3,background:'#808080'}}).composite(tiles).png().toBuffer();
  for(const [tier,w] of [['desktop',width],['phone',width/2]]) {
    const out=await sharp(atlas).resize(w).greyscale().webp({quality:79}).toBuffer();
    const file=new URL('../textures/avatar-skin-'+tier+'.webp',import.meta.url);
    if(process.argv.includes('--check')) {
      if (!(await readFile(file)).equals(out)) throw Error('Stale '+file.pathname);
    } else await writeFile(file,out);
    console.log(tier,out.length,'bytes');
  }
}
