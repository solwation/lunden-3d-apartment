const fs = require('node:fs');
const sharp = require(process.env.SHARP_MODULE || 'sharp');

const MESH = 'mesh_loftrails_l0_xm1667_zm25_y375';
const yMin = 6.56, yMax = 7.30, z = .030;
const blankWallBands = [[.407,.438], [.544,.556], [.634,.660], [.782,.807]];
const linear = Array.from({length: 256}, (_, value) => {
  const x = value / 255;
  return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4;
});
const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;
const median = values => values.slice().sort((a,b)=>a-b)[Math.floor(values.length / 2)];

function project(x,y,width,height) {
  const pitch = 8 * Math.PI / 180;
  const vertical = y - 1.62, forward = z + 12;
  const depth = Math.sin(pitch) * vertical + Math.cos(pitch) * forward;
  const up = Math.cos(pitch) * vertical - Math.sin(pitch) * forward;
  const focal = height / (2 * Math.tan(36 * Math.PI / 180));
  return [width / 2 - (x - 2.875) * focal / depth, height / 2 - up * focal / depth];
}

function centers(glb) {
  const raw = fs.readFileSync(glb);
  const bytes = raw.readUInt32LE(12);
  const doc = JSON.parse(raw.toString('utf8', 20, 20 + bytes));
  const node = doc.nodes.find(n => n.name === MESH);
  const primitive = doc.meshes[node.mesh].primitives[0];
  const a = doc.accessors[primitive.attributes.POSITION];
  const view = doc.bufferViews[a.bufferView];
  const offset = 28 + bytes + (view.byteOffset || 0) + (a.byteOffset || 0), stride = view.byteStride || 12;
  const edges = new Set();
  for (let i=0; i<a.count; i++) {
    const pos = offset + i * stride;
    const px = raw.readFloatLE(pos), py = raw.readFloatLE(pos+4), pz = raw.readFloatLE(pos+8);
    if (Math.abs(py-6.4)<.001 && Math.abs(pz-z)<.001 && px > -10 && px < 7) edges.add(Math.round(px*1000)/1000);
  }
  const sorted = [...edges].sort((a,b)=>a-b);
  return sorted.slice(0,-1).flatMap((x,i) => Math.abs(sorted[i+1]-x-.020)<.001 ? [(x+sorted[i+1])/2] : []);
}

function sample(data, width, x, y) {
  x -= .5; y -= .5;
  const i = Math.floor(x), j = Math.floor(y), a = x-i, b = y-j;
  const read = (px,py) => {
    const k=3*(py*width+px);
    return .2126 * linear[data[k]] + .7152 * linear[data[k+1]] + .0722 * linear[data[k+2]];
  };
  return (1-b)*((1-a)*read(i,j)+a*read(i+1,j)) + b*((1-a)*read(i,j+1)+a*read(i+1,j+1));
}

function measure(data,width,height,bars) {
  const contrasts = bars.map(x => Array.from({length: 37}, (_, k) => {
    const y = yMin+(yMax-yMin)*k/36;
    const at = p => sample(data,width,...project(p,y,width,height));
    const gap = (at(x-.06)+at(x+.06))/2;
    return (at(x)-gap)/Math.max(gap,.03);
  }));
  const medians = contrasts.map(median);
  const persistence = contrasts.map((values,i) => mean(values.map(v => Number(v*medians[i]>0))));
  const ripple = contrasts.map((values,i) => Math.sqrt(mean(values.map(v => (v-medians[i])**2))));
  return {bars:bars.length, signedBarGap:median(medians),
    absoluteBarGap:median(medians.map(Math.abs)), sameContrastSignFraction:median(persistence),
    alongBarContrastVariation:median(ripple)};
}

(async () => {
  const [glb,...files]=process.argv.slice(2);
  const bars = centers(glb).filter(x=>blankWallBands.some(([a,b])=>{
    const normalized = [project(x,yMin,1440,810)[0]/1440,project(x,yMax,1440,810)[0]/1440];
    return normalized.every(v=>v>=a && v<=b);
  }));
  if (bars.length < 20) throw Error('Could not locate project geometry');
  const frames = {};
  for (const file of files) {
    const {data,info:{width,height,channels}}=await sharp(file).removeAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true});
    if (width*9!==height*16 || channels!==3) throw Error('Wrong source image dimensions: '+ file);
    frames[file]={width,height, ...measure(data,width,height,bars)};
  }
  console.log(JSON.stringify({mesh:MESH, bars, blankWallBands,yMin,yMax,z,frames},null,2));
})().catch(err=>{console.error(err);process.exitCode=1;});
