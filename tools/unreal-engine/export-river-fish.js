// The fish in Höje å for Unreal (#2664, part of #2345): one static mesh per species of RIVER_FISH (src/fishsurface.js
// buildFishSurface at the live density, as src/riverfishmodel.js builds them, at the species' own length, width and height), the
// rise ring, and a loop of the web's own swim and school functions (river-fish-day.mjs) on RiverFlora's cover. river_fish.py
// plays the loop by the shared sky hour and draws each fish at its depth under the water surface.
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { BufferAttribute, Group, Mesh, MeshStandardMaterial, RingGeometry, Scene, Vector3 } from 'three';
import { buildFishSurface } from '../../src/fishsurface.js';
import { RiverFlora } from '../../src/riverfloraview.js';
import { swimBedY, swimWater } from '../../src/farwalk.js';
import { COLORS, FISH_SURFACE, RIVER_FISH as C, RIVER_FISH_SCHOOL as SC } from '../../src/config.js';
import { fishLoop } from './river-fish-day.mjs';
import { bedAt, waterAt } from '../../src/riverfishswim.js';
import { sharkParts } from './export-river-shark.js';

export const FISH_ZONE = 'river-fish';
const SLUG = { ö: 'o', ä: 'a', å: 'a' };
export const fishNode = (name) => `river-fish-${name.replace(/[öäå]/g, (c) => SLUG[c])}`;
export const RING_NODE = 'river-fish-ring';

/** riverfishmodel.js `normalized`: the live surface centred and scaled to a 1 m box, then to the species' size (m). UV0: x = the
 *  tail share the web's flex bends (clamp(0.5 - z, 0, 1) in the unit box), y = the flex amplitude in m at this width. */
function speciesGeometry(spec) {
  const g = buildFishSurface(spec.name, true), box = g.boundingBox ?? (g.computeBoundingBox(), g.boundingBox);
  const size = box.getSize(new Vector3()), centre = box.getCenter(new Vector3());
  g.translate(-centre.x, -centre.y, -centre.z); g.scale(1 / size.x, 1 / size.y, 1 / size.z);
  const p = g.attributes.position, uv = new Float32Array(p.count * 2);
  const amp = (spec.name === 'ål' ? FISH_SURFACE.flex.eel : FISH_SURFACE.flex.amplitude) * spec.w;
  for (let i = 0; i < p.count; i++) { uv[i * 2] = Math.min(1, Math.max(0, 0.5 - p.getZ(i))); uv[i * 2 + 1] = amp; }
  g.scale(spec.w, spec.h, spec.len);
  g.setAttribute('uv', new BufferAttribute(uv, 2));
  if (!g.attributes.normal) g.computeVertexNormals(); else g.normalizeNormals();
  return g;
}

export async function riverFishExport(formatVersion) {
  const root = new Group();
  root.name = FISH_ZONE;
  root.userData = { id: FISH_ZONE, kind: 'zone', zone: FISH_ZONE, formatVersion };
  let triangles = 0;
  const species = C.species.map((spec) => {
    const geometry = speciesGeometry(spec), id = fishNode(spec.name);
    const material = new MeshStandardMaterial({ vertexColors: true, roughness: 1 });
    material.name = `${id}_vc`;
    const mesh = new Mesh(geometry, material);
    mesh.name = id; mesh.userData = { id, zone: FISH_ZONE, kind: 'part', name: id, noCollision: true };
    root.add(mesh);
    triangles += geometry.index.count / 3;
    return { name: spec.name, node: id, lengthCm: spec.len * 100, widthCm: spec.w * 100, heightCm: spec.h * 100 };
  });
  const ring = new RingGeometry(0.88, 1, 32, 1).rotateX(-Math.PI / 2); // riverfish.js: radius 1 m, scaled per age
  ring.deleteAttribute('uv');
  const ringMesh = new Mesh(ring, new MeshStandardMaterial({ color: 0xffffff }));
  ringMesh.name = RING_NODE; ringMesh.userData = { id: RING_NODE, zone: FISH_ZONE, kind: 'part', name: RING_NODE, noCollision: true };
  root.add(ringMesh);
  triangles += ring.index.count / 3;
  const shark = await sharkParts(root, FISH_ZONE); // #2965: the weekly shark's meshes and schedule
  triangles += shark.triangles;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, trs: true });
  // RiverFlora on the export's site: the stones and lily pads a fish may hold behind (main.js gives it swimBedY / swimWater)
  const flora = new RiverFlora({ scene: new Scene(), bedY: swimBedY, open: swimWater });
  const t0 = performance.now();
  const loop = fishLoop(flora.cover);
  const bakeSeconds = Math.round((performance.now() - t0) / 100) / 10;
  const rows = {
    version: 1, zone: FISH_ZONE, ringNode: RING_NODE, species, bakeSeconds,
    source: 'src/riverfishswim.js fishSpec, fishAt, ringsAt; src/riverfishschool.js schoolContext, presentAt, takeRings, moveRing; ' +
      'src/riverfloraview.js RiverFlora cover; src/fishsurface.js buildFishSurface; src/config.js RIVER_FISH, RIVER_FISH_SCHOOL, FISH_SURFACE',
    count: C.count, seed: C.seed, drawDistanceCm: C.drawDist * 100, cover: { stones: flora.cover.stones.length, lilies: flora.cover.lilies.length },
    wag: { radians: C.wag[0], rate: C.wag[1] }, flex: { frequency: FISH_SURFACE.flex.frequency, waves: FISH_SURFACE.flex.waves },
    ring: { night: C.ring.night, glow: C.ring.glow }, water: COLORS.water, murk: C.murk, schools: SC.kinds, ...loop,
    // #2967: riverfish.js fades a fish toward the darkened water tone with its depth share of the swim column (water - bed,
    // the same everywhere along the river): smoothstep(clearDepth, 1, deep) of the colour (deepTint) and the opacity (to deepOpacity)
    depthFade: { clearDepth: C.look.clearDepth, deepTint: C.look.deepTint, deepOpacity: C.look.deepOpacity, deepTone: C.look.deepTone,
      columnCm: Math.round((waterAt(0) - bedAt(0)) * 1000) / 10 },
    shark: shark.rows,
  };
  return { model, rows, triangles, nodes: species.length + 2 + shark.nodes };
}
