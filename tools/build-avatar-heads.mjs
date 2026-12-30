// #3396. CC0 data only. See models/ATTRIBUTION.md for provenance and invocation.
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { gzipSync } from 'node:zlib';
import { createRequire } from 'node:module';
import { parseObj, parseTarget, idsOf, macroWeights, mix, triangles } from '../src/realism-foundry-3d/human.ts';

const commit = 'a8bc2d54ff0ac92e78ff71431b1023eda42bf482';
const cache = process.env.HM_DATA || join(process.env.XDG_CACHE_HOME || join(homedir(), '.cache'), 'untappdbolaget/makehuman', commit);
async function source(file) {
  const local = join(cache, file);
  try { return await readFile(local, 'utf8'); }
  catch (err) {
    if (err.code !== 'ENOENT' || process.env.NO_NETWORK) throw err;
    const url = 'https://raw.githubusercontent.com/makehumancommunity/makehuman/' + commit + '/makehuman/data/' + file;
    const response = await fetch(url);
    if (!response.ok) throw Error(url + ': ' + response.status);
    const text = await response.text();
    await mkdir(dirname(local), {recursive:true});
    await writeFile(local, text);
    return text;
  }
}

// All variants use the exact same hm08 vertex numbers, including at the lids and lips.
const obj = await source('3dobjs/base.obj');
const { vertices:base, faces } = parseObj(obj);
const body = faces.filter(f => f.group === 'body').map(f => f.ids);
const eyeIds = ['l','r'].map(side => idsOf(faces.filter(f => f.group === 'helper-' + side + '-eye')));

// Foundry preserves OBJ face order but omits UVs. Keep each corner's texture
// coordinate separate at seams, keyed by the very same face passed to buildSkin.
function skinUV() {
  const uv = new Map(), tex = [];
  let i = 0;
  for (const line of obj.split('\n')) {
    if (line.startsWith('vt ')) tex.push(line.trim().split(/\s+/).slice(1).map(Number));
    if (line.startsWith('f ')) {
      const face = faces[i++];
      if (face.group === 'body') uv.set(face.ids,line.trim().split(/\s+/).slice(1).map(s => tex[Number(s.split('/')[1])-1]));
    }
  }
  return uv;
}

const targets = new Map();
async function profile(male, age, weight) {
  // All looks have the same ancestry mix, independent of the chosen skin.
  const weights = macroWeights({ male, age, weight, height:.5, muscle:.5,
    ethnic:{ african:1/3, asian:1/3, caucasian:1/3 } });
  if (weight !== .5) weights.set('head/head-fat-' + (weight === 1 ? 'incr' : 'decr'), .8);
  for (const name of weights.keys()) {
    if (!targets.has(name)) {
      const path = name.startsWith('head/') ? name : 'macrodetails/' + name;
      targets.set(name, parseTarget(await source('targets/' + path + '.target')));
    }
  }
  const points = mix(base, weights, name => targets.get(name));
  // Average after summing, as LHD1 rounds half-steps to 0.05 mm.
  const eyes = eyeIds.map(ids => [0,1,2].map(k => ids.reduce((n,i) => n + points[i][k], 0) / ids.length));
  const centre = eyes[0].map((x,k) => (x + eyes[1][k])/2);
  return { eye:Math.abs(eyes[0][0]-centre[0])*100,
    points:points.map(p => p.map((v,k) => (v-centre[k])*100)) }; // dm to mm
}

const shapes = [];
for (const male of [true,false]) for (const age of [.5,1]) {
  for (const weight of [.5,0,1]) shapes.push(await profile(male,age,weight));
}

// Cut the neck on the reference once. Never cut the individual shapes independently:
// a changing triangle order would tear the blended eyelids and lip seam.
const ref = shapes[0].points;
const inside = i => ref[i][1] > -140 && Math.abs(ref[i][0]) < 100;
const full = [];
for (const face of body.filter(f => f.every(inside))) {
  for (const tri of triangles(face)) full.push(...tri);
}
const { MeshoptSimplifier } = createRequire(import.meta.url)('meshoptimizer/simplifier');
await MeshoptSimplifier.ready;
const [simple] = MeshoptSimplifier.simplify(new Uint32Array(full), Float32Array.from(ref.flat()), 3, 5200*3, .01, ['LockBorder']);

// LHD1 little-endian. Twelve coordinate sets in 0.05 mm, relative to the first
// for compression. Each starts with the eye spacing and nose and lip landmarks
// in the same units. Only referenced vertices travel, in first-use order.
for (const [tier,triangles] of [['desktop',full],['phone',simple]]) {
  const ids = [...new Set(triangles)];
  const remap = new Map(ids.map((id,i)=>[id,i]));
  const header = new Uint16Array([ids.length,triangles.length]);
  const index = Uint16Array.from(triangles,i=>remap.get(i));
  const coords = shapes.map(({eye,points},j) => {
    const values = [eye,...points[5054].slice(1),...points[474].slice(1)];
    for (const id of ids) for (let k=0;k<3;k++) values.push(points[id][k] - (j ? ref[id][k] : 0));
    if (values.some(n=>!Number.isFinite(n)||Math.abs(n)>200)) throw Error('Head outside expected range');
    return Buffer.from(Int16Array.from(values, v=>Math.round(v*20)).buffer);
  });
  const result = gzipSync(Buffer.concat([Buffer.from('LHD1'),Buffer.from(header.buffer),Buffer.from(index.buffer),...coords]),{level:9});
  const file = new URL('../models/avatar-head-' + tier + '.bin',import.meta.url);
  if (process.argv.includes('--check')) {
    if (!(await readFile(file)).equals(result)) throw Error('Stale ' + file.pathname);
  } else await writeFile(file,result);
  console.log(tier, ids.length, 'vertices', index.length/3, 'triangles', result.length, 'bytes');
}

if (process.argv.includes('--skin')) {
  const { buildSkin } = await import('./build-avatar-skin.mjs');
  await buildSkin(ref,body,skinUV());
}
