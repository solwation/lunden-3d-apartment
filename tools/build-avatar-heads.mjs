// #3396. CC0 data only. See models/ATTRIBUTION.md for provenance and invocation.
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { gzipSync } from 'node:zlib';
import { createRequire } from 'node:module';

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
const base = [], groups = {}, tex = [], uv = new Map();
let group;
for (const line of (await source('3dobjs/base.obj')).split('\n')) {
  const [type, ...values] = line.trim().split(/\s+/);
  if (type === 'v') base.push(values.map(Number));
  if (type === 'g') group = groups[values[0]] ??= [];
  if (type === 'vt') tex.push(values.map(Number));
  if (type === 'f') {
    const face = values.map(s => parseInt(s, 10) - 1);
    group.push(face);
    uv.set(face,values.map(s=>tex[Number(s.split('/')[1])-1]));
  }
}
const eyeIds = ['l','r'].map(side => [...new Set(groups['helper-' + side + '-eye'].flat())]);
const targets = new Map();
async function profile(sex, age, build) {
  const points = base.map(p => p.slice());
  async function add(name, weight) {
    if (!targets.has(name)) {
      const file = await source('targets/' + name + '.target');
      targets.set(name, file.split('\n').filter(l => /^\d/.test(l)).map(l => l.trim().split(/\s+/).map(Number)));
    }
    for (const [i,x,y,z] of targets.get(name)) {
      points[i][0] += weight*x; points[i][1] += weight*y; points[i][2] += weight*z;
    }
  }
  // Constant equal mix for every appearance. MakeHuman's universal body target
  // is a delta on the sex/age target, not a substitute for it.
  for (const family of ['african','asian','caucasian']) await add('macrodetails/' + [family,sex,age].join('-'), 1/3);
  await add('macrodetails/universal-' + sex + '-' + age + '-averagemuscle-' + build + 'weight', 1);
  if (build !== 'average') await add('head/head-fat-' + (build === 'max' ? 'incr' : 'decr'), .8);
  const eyes = eyeIds.map(ids => [0,1,2].map(k => ids.reduce((n,i) => n + points[i][k], 0) / ids.length));
  const centre = eyes[0].map((x,k) => (x + eyes[1][k])/2);
  return { eye:Math.abs(eyes[0][0]-centre[0])*100,
    points:points.map(p => p.map((v,k) => (v-centre[k])*100)) }; // dm to mm
}

const shapes = [];
for (const sex of ['male','female']) for (const age of ['young','old']) {
  for (const build of ['average','min','max']) shapes.push(await profile(sex,age,build));
}

// Cut the neck on the reference once. Never cut the individual shapes independently:
// a changing triangle order would tear the blended eyelids and lip seam.
const ref = shapes[0].points;
const inside = i => ref[i][1] > -140 && Math.abs(ref[i][0]) < 100;
const full = [];
for (const face of groups.body.filter(f => f.every(inside))) {
  for (let i=2; i<face.length; i++) full.push(face[0],face[i-1],face[i]);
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
  await buildSkin(ref,groups.body,uv);
}
