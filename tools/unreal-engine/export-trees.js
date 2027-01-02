// The site's trees and shrubs for Unreal (#3585, #3586): Foundry's grown trees (src/sitetrees.js) as one trunk and one crown node per tree, in place of the
// web's own batches, which hold only what is in view. Geometry and bark are the web's near level in summer leaf; the months travel
// as numbers (`treeLook`), since Unreal colours and thins one crown instead of growing twelve.
import * as THREE from 'three';
import { SITE_TREES as T, SITE_WIND } from '../../src/config.js';
import { dressOf, leafColour, siteTrees } from '../../src/sitetrees.js';
import { growTree, meanColour } from '../../src/treegrow.js';

const grown = new Map();
const grow = (species) => grown.get(species) ?? grown.set(species, growTree({ species, form: T.forms[species], detail: 'light', season: 'summer', pictures: { bark: true, twigs: true } })).get(species);
const geometry = ({ index, ...attributes }) => {
  const g = new THREE.BufferGeometry();
  for (const [name, array] of Object.entries(attributes)) if (name !== 'tangent') g.setAttribute(name, new THREE.BufferAttribute(array, name === 'uv' ? 2 : 3));
  return g.setIndex(new THREE.BufferAttribute(index, 1));
};
const picture = (name, data, width, height, srgb) => { // (a canvas: GLTFExporter writes it as a PNG)
  const canvas = document.createElement('canvas'), g = canvas.getContext('2d'); canvas.width = width; canvas.height = height;
  const px = g.createImageData(width, height); px.data.set(data); g.putImageData(px, 0, 0);
  const t = new THREE.CanvasTexture(canvas); t.name = name; t.flipY = false; t.wrapS = t.wrapT = THREE.RepeatWrapping; if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
};

/** The leaf material's name of a species (the export's material key ends with it, `…_crown_<species>`). */
export const treeLeafKey = (material) => /^site-tree-(crown_\w+)$/.exec(material.name ?? '')?.[1] ?? null;
export const isTreeBark = (material) => /^tree_bark_/.test(material.map?.name ?? '');

/** Every tree of the site as instances: `tree-trunks <species>` and `tree-crowns <species>`, each mesh with its trees' `seeds` (r1…r4). */
export async function exportTrees() {
  await siteTrees.bones;
  const root = new THREE.Group(); root.name = 'site-trees-export';
  for (const [species, { trees }] of siteTrees.species) {
    const made = grow(species), { bark } = made;
    const wood = new THREE.MeshStandardMaterial({ name: `site-tree-bark-${species}`, vertexColors: true, roughness: /birch/i.test(species) ? 0.78 : 0.95, side: THREE.DoubleSide,
      map: picture(`tree_bark_${species}`, bark.colour, bark.width, bark.height, true), normalMap: picture(`tree_bark_${species}_relief`, bark.normal, bark.width, bark.height, false) });
    const leaf = new THREE.MeshStandardMaterial({ name: `site-tree-crown_${species}`, vertexColors: true, roughness: 0.85, side: THREE.DoubleSide });
    for (const [name, arrays, material] of [['tree-trunks', made.wood, wood], ['tree-crowns', made.leaves, leaf]]) {
      const mesh = new THREE.InstancedMesh(geometry(arrays), material, trees.length);
      mesh.name = `${name} ${species}`; mesh.castShadow = true;
      trees.forEach((t, i) => mesh.setMatrixAt(i, t.matrix));
      mesh.userData.seeds = trees; root.add(mesh);
    }
  }
  return root;
}

const r4 = (v) => Math.round(v * 1e4) / 1e4;
const mean = (pixels) => { // of the leaves alone, in linear light
  const kept = [];
  for (let i = 0; i < pixels.length; i += 4) if (pixels[i + 3] > 128) kept.push(...pixels.slice(i, i + 4));
  return meanColour(kept);
};
/**
 * What Unreal needs to dress the crowns: per species its leaf key's suffix, its twig picture (RGBA, row 0 at v = 0, sRGB; `mean`: of its
 * leaves, linear) and per month `low` / `high`: the leaf colour in linear light of a tree with r1 = 0 and r1 = 1 (between them a tree
 * keeps its own, and is up to `light` lighter or darker by r3), and `cover`, the share of the leaves that is out (0: bare).
 * Flowers have a picture of their own on the web; here their month's colour makes the twig picture as light as it.
 * `encode(pixels, size)` makes the PNG and its hash.
 */
export function treeLook(encode) {
  const species = {}, months = Array.from({ length: 12 }, (_, i) => i + 1);
  for (const name of siteTrees.species.keys()) {
    const { twigs } = grow(name), pale = mean(twigs.pixels);
    const blossom = months.some((m) => dressOf(name, m) === 'blossom') && mean(growTree({ species: name, form: T.forms[name], detail: 'light', season: 'blossom', pictures: { twigs: true } }).twigs.pixels);
    const colour = (m, r1) => leafColour(name, m, { r1, r2: 0.5, r3: 0.5, r4: 0.5 }).toArray().map((v, i) => r4(dressOf(name, m) === 'blossom' ? (v * blossom[i]) / pale[i] : v));
    species[name] = { suffix: `crown_${name}`, twigs: { ...encode(twigs.pixels, twigs.size), mean: pale.map(r4) },
      months: Object.fromEntries(months.map((m) => [m, { low: colour(m, 0), high: colour(m, 1), cover: dressOf(name, m) === 'bare' ? 0 : T.cover[m] ?? 1 }])) };
  }
  return { species, alphaTest: 0.36, light: T.colour.jitter.light, height: SITE_WIND.tree.height, source: 'src/sitetrees.js leafColour, dressOf; src/config.js SITE_TREES; src/treegrow.js' };
}
