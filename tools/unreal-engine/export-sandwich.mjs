// #3096 (#3156): the sandwich's own shapes for the Unreal port, read from the web's builders (src/lifemodels.js breadSlice with its layers,
// cheeseSlice, cucumberSlice; src/eggmodels.js friedEgg), never typed in by hand. Writes tools/unreal-engine/sandwich-shapes.json, which
// tools/unreal-engine/python/sandwich_shapes.py turns into static meshes and materials for build_sandwich.py.
//
//   THREE_DIR=<node_modules/three> node tools/unreal-engine/export-sandwich.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
//
// `shapes`: a mesh per name in Unreal's frame (cm; web x, z, y), its corners "x y z nx ny nz u v" and triangles by material slot. bread0 - bread3,
// butter0 - and cheese0 - are cut back by that many bites; a layer's own bottom is at 0 and `lift` says how far each raises the next.
// `cucumber.spots`: where the slices lie on the bread, `shown`: which of them are left after 0 - 3 bites. `face`: the cucumber's painted cut face
// (cucumberFace's canvas calls) as filled ellipses in canvas pixels, drawn in order.
import fs from 'node:fs';
import path from 'node:path';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'sandwich-shapes.json');
const three = process.env.THREE_DIR ?? path.join(root, 'node_modules/three');
if (!fs.existsSync(path.join(three, 'build/three.module.js'))) { console.error(`export-sandwich: three.js not found at ${three} (set THREE_DIR)`); process.exit(2); }
const base = pathToFileURL(three + '/').href;
register('data:text/javascript,' + encodeURIComponent(`const base=${JSON.stringify(base)};export async function resolve(s,c,n){` +
  `if(s==='three')return{url:base+'build/three.module.js',shortCircuit:true};` +
  `if(s.startsWith('three/addons/'))return{url:base+'examples/jsm/'+s.slice(13),shortCircuit:true};return n(s,c);}`));
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };

/** A canvas that only remembers its filled ellipses (the cucumber's face is nothing else). */
function canvas() {
  const fills = [];
  let path2d = [];
  const pen = { beginPath() { path2d = []; }, arc: (x, y, r) => path2d.push([x, y, r, r, 0]), ellipse: (x, y, rx, ry, turn) => path2d.push([x, y, rx, ry, turn]),
    fill() { for (const e of path2d) fills.push({ at: e, fill: pen.fillStyle }); },
    createLinearGradient: () => ({ addColorStop() {} }), createPattern: () => ({}),
    createRadialGradient: (x0, y0, r0, x1, y1, r1) => { const stops = []; return { from: r0, to: r1, stops, addColorStop: (k, c) => stops.push([k, c]) }; } };
  const rest = new Proxy(pen, { get: (o, k) => (k in o ? o[k] : k === 'measureText' ? () => ({ width: 1 }) : k === 'getImageData' || k === 'createImageData' ? (x, y, w, h) => ({ data: new Uint8ClampedArray(4 * (w ?? x) * (h ?? y)) }) : () => {}), set: (o, k, v) => { o[k] = v; return true; } });
  return { width: 0, height: 0, fills, style: {}, getContext: () => rest };
}
globalThis.document ??= { createElement: canvas, createElementNS: canvas };

const THREE = await import('three');
const src = (f) => pathToFileURL(path.join(root, 'src', f)).href;
const { buildModel } = await import(src('lifemodels.js'));
const { EGG, ITEMS } = await import(src('config.js'));
const BITES = ITEMS.breadSlice.bites, items = { def: () => ITEMS.breadSlice };
const r = (v, n = 4) => Number(v.toFixed(n)) || 0;
const hex = (c) => c.getHexString(THREE.SRGBColorSpace);

const materials = {};
/** The name of a material: the first slot that used it (materials by look, so the same one keeps one name). */
function slot(m, wanted) {
  const look = { color: hex(m.color), roughness: r(m.roughness), ...(m.map ? { face: true } : {}) }, text = JSON.stringify(look);
  const have = Object.entries(materials).find(([, v]) => JSON.stringify(v) === text);
  if (have) return have[0];
  if (materials[wanted]) throw Error(`two looks for the slot ${wanted}`);
  materials[wanted] = look;
  return wanted;
}

/** The meshes of `object` as one shape; `names` gives each mesh's materials their slot names. `down` (m) is taken off the height. */
function shape(object, names, down = 0) {
  object.updateMatrixWorld(true);
  const corners = new Map(), triangles = {};
  let k = 0;
  object.traverse((m) => {
    if (!m.isMesh) return;
    const g = m.geometry, at = g.attributes.position, nor = g.attributes.normal, uv = g.attributes.uv, mats = [m.material].flat();
    const turn = new THREE.Matrix3().getNormalMatrix(m.matrixWorld), groups = Array.isArray(m.material) ? g.groups : [{ start: 0, count: g.index?.count ?? at.count, materialIndex: 0 }];
    const named = mats.map((mat) => slot(mat, names[k++]));
    for (const { start, count, materialIndex } of groups) for (let i = start; i < start + count; i++) {
      const v = g.index ? g.index.getX(i) : i;
      const p = new THREE.Vector3().fromBufferAttribute(at, v).applyMatrix4(m.matrixWorld), n = new THREE.Vector3().fromBufferAttribute(nor, v).applyMatrix3(turn).normalize();
      const key = [100 * p.x, 100 * p.z, 100 * (p.y - down)].map((x) => r(x)).concat([n.x, n.z, n.y].map((x) => r(x, 3)), mats[materialIndex].map ? [r(uv.getX(v)), r(uv.getY(v))] : [0, 0]).join(' ');
      if (!corners.has(key)) corners.set(key, corners.size);
      (triangles[named[materialIndex]] ??= []).push(corners.get(key));
    }
  });
  return { corners: [...corners.keys()].join(','), triangles: Object.fromEntries(Object.entries(triangles).map(([name, list]) => [name, list.join(' ')])) };
}

/** A slice of bread with these parts after `bitten` bites: its own mesh and its layers. */
function bread(parts, bitten, toasted = false) {
  const model = buildModel(ITEMS.breadSlice);
  model.show({ amount: 1 - bitten / BITES, toasted, parts: parts.map((type) => ({ type, amount: 1, machine: { cook: EGG.seconds, cooked: true } })) }, items);
  return { slice: model.object.children.find((c) => c.isMesh), layers: model.object.children.find((c) => c.name === 'layers')?.children ?? [] };
}

const shapes = {}, spots = [], shown = [];
const alone = (o) => { o.removeFromParent(); return o; };
for (let b = 0; b < BITES; b++) {
  const { slice, layers: [butter, cheese] } = bread(['butter', 'cheeseSlice'], b);
  shapes['bread' + b] = shape(alone(slice), ['crumb', 'crust']);
  shapes['butter' + b] = shape(alone(butter), ['butter'], butter.position.y);
  shapes['cheese' + b] = shape(alone(cheese), ['cheeseSlice'], cheese.position.y);
  const slices = bread(Array(6).fill('cucumberSlice'), b).layers.map((c) => [r(100 * c.position.x), r(100 * c.position.z)]);
  if (!b) spots.push(...slices);
  shown.push(spots.map((s) => slices.some((c) => c[0] === s[0] && c[1] === s[1])));
}
for (const [m, name] of bread([], 0, true).slice.material.map((m, i) => [m, ['toastCrumb', 'toastCrust'][i]])) slot(m, name);
const stack = bread(['butter', 'cheeseSlice', 'cucumberSlice', 'friedEgg'], 0).layers.map((l) => l.position.y), top = new THREE.Box3().setFromObject(bread([], 0).slice).max.y;
shapes.cheeseSlice = shape(buildModel(ITEMS.cheeseSlice).object, ['cheeseSlice']);
const cucumber = buildModel(ITEMS.cucumberSlice).object;
shapes.cucumberSlice = shape(cucumber, ['cucumberRim', 'cucumberFace', 'cucumberFace']);
const egg = bread(['friedEgg'], 0).layers[0], eggScale = Array.from({ length: BITES }, (_, b) => r(bread(['friedEgg'], b).layers[0].scale.x));
for (const [i, name] of ['eggWhite', 'eggYolk'].entries()) shapes[name] = shape(alone(egg).children[i], [name]); // (at their place in the egg)

const face = cucumber.children.find((c) => c.material.map).material.map.image;
const colour = (c) => { const m = /^rgba\((.*)\)$/.exec(c); const [x, y, z, a] = m ? m[1].split(',').map(Number) : [...new THREE.Color(c).getHex().toString(16).padStart(6, '0').match(/../g).map((h) => parseInt(h, 16)), 1]; return [x, y, z, a]; };
const data = {
  formatVersion: 1, kind: 'lunden-sandwich-shapes', generator: 'tools/unreal-engine/export-sandwich.mjs', bites: BITES,
  breadTop: r(100 * top), lift: { butter: r(100 * (stack[1] - stack[0])), cheese: r(100 * (stack[2] - stack[1])), cucumber: r(100 * (stack[3] - stack[2])) },
  cucumber: { spots, shown }, eggScale, materials,
  face: { size: face.width, fills: face.fills.map(({ at, fill }) => ({ at: at.map((v) => r(v)), ...(fill.stops ? { from: fill.from, to: fill.to, inner: colour(fill.stops[0][1]), outer: colour(fill.stops[1][1]) } : { inner: colour(fill) }) })) },
  shapes,
};
const json = JSON.stringify(data, null, 1) + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replaceAll('\r\n', '\n') : '';
  if (have !== json) { console.error('export-sandwich: sandwich-shapes.json is stale (run export-sandwich.mjs)'); process.exit(1); }
  console.log('export-sandwich: sandwich-shapes.json is current');
} else {
  fs.writeFileSync(OUT, json);
  console.log(`export-sandwich: wrote ${path.relative(root, OUT)} (${Object.keys(shapes).length} shapes)`);
}
