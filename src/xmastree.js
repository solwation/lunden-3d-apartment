import * as THREE from 'three';
import { XMAS_TREE as X } from './config.js';
import { winter } from './foundry-winter.js';
import { glowMaterial } from './groundglow.js';

// The Christmas tree (#571): a FURNITURE builder (furniture.js). The tree itself (needles, stand, felt skirt, parcels,
// baubles, bead garland, bulbs and star) is Realism Foundry 3D's shared winter tree (#3444; tools/build-winter.sh).
// This file keeps what belongs to the apartment: its size and turn in the corner, the additive halos round the bulbs and
// the star with their shimmer (recoloured every frame by christmas.js), the collision footprint and the lamp. No light of
// its own: it is a small-lamp spec (lights.js, E toggles it) with one pool-light anchor in front of it. Whether it is
// there at all is christmas.js's job.
// Local frame: y up from the floor, +z = facing (the room side). Every value: XMAS_TREE in config (visual guesses).

/** The crown's radius at height y over the floor (all but its outermost twigs). */
export function crownRadius(y) {
  const C = X.crown, t = (y - C.bottom) / (C.top - C.bottom);
  return t >= 1 ? 0 : C.tip + (C.r - C.tip) * (1 - Math.max(0, t));
}

/** The bulbs' centres, in the frame of the shared tree's body. Foundry batches the bulbs into one mesh per light
 * material without listing them, so each one is read back as the middle of its own turned lens (`BULB` = its vertices:
 * five points of the profile, nine times round). */
const BULB = 9 * 5;
export function bulbCentres(meshes) {
  const at = [], box = new THREE.Box3(), v = new THREE.Vector3();
  for (const { geometry: { attributes: { position: p } } } of meshes) {
    if (p.count % BULB) throw Error('Unexpected fairy light geometry');
    for (let i = 0; i < p.count; i += BULB) {
      box.makeEmpty();
      for (let j = i; j < i + BULB; j++) box.expandByPoint(v.fromBufferAttribute(p, j));
      at.push(box.getCenter(new THREE.Vector3()));
    }
  }
  return at;
}

export function xmastree(item, lights) {
  const g = new THREE.Group(), T = X.tree;
  // phones too: the shared tree's `low` detail shows its bare core up close
  const tree = winter({ piece: 'tree', size: T.size, seed: T.seed, finish: T.finish, detail: 'high' });
  const body = tree.root.children[0], part = (name) => body.children.find((o) => o.name === name);
  tree.root.position.z = T.forward;
  const needles = part('Fir sprigs'), star = part('Tree star'), fairy = body.children.filter((o) => o.name.startsWith('Fairy lights'));
  for (const o of body.children) o.castShadow = o.receiveShadow = !fairy.includes(o);
  // #3448: export the mean roughness of these woven materials on Windows.
  for (const o of body.children) if (o.name === 'Felt' || o.name === 'Velvet') o.material.userData.exportMeanRoughness = true;
  needles.userData.exportMerged = true; // one mesh in the Unreal export, not a node per sprig (export-scene.js)
  needles.raycast = () => {}; // the crown's body under them takes E and the aim (thousands of sprigs)
  for (const o of fairy) { o.raycast = () => {}; o.material.emissiveIntensity = X.lights.rest; } // one look until animate runs (the Unreal export)
  // ── the glow round the star and the bulbs: a sprite and one Points layer with the shared radial fall-off (groundglow.js)
  const glowTex = glowMaterial(0xffffff).map, S = X.star;
  const haloMat = new THREE.SpriteMaterial({ map: glowTex, color: S.glow, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false });
  haloMat.userData.on = S.haloOn; // FloorLamp.show: opacity = k × this
  const halo = new THREE.Sprite(haloMat);
  halo.scale.setScalar(S.halo); halo.raycast = () => {};
  halo.position.copy(star.position).multiplyScalar(T.size).add(tree.root.position);
  const L = X.lights, centres = bulbCentres(fairy), n = centres.length;
  const haloPos = new Float32Array(n * 3), haloCol = new Float32Array(n * 3);
  let seed = T.seed;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const bulbs = centres.map((p, i) => {
    const away = L.out / Math.max(0.05, Math.hypot(p.x, p.z));
    p.multiplyScalar(T.size).add(tree.root.position);
    haloPos.set([p.x + (p.x - tree.root.position.x) / T.size * away, p.y, p.z + (p.z - tree.root.position.z) / T.size * away], i * 3);
    return { color: new THREE.Color(L.colors[i % L.colors.length]), speed: L.speed * (0.5 + rand()), phase: rand() * Math.PI * 2, y: p.y };
  });
  const haloGeo = new THREE.BufferGeometry();
  haloGeo.setAttribute('position', new THREE.BufferAttribute(haloPos, 3));
  haloGeo.setAttribute('color', new THREE.BufferAttribute(haloCol, 3));
  const pointMat = new THREE.PointsMaterial({ size: L.halo, map: glowTex, vertexColors: true, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true, toneMapped: false, fog: false });
  pointMat.userData.on = L.haloOn;
  const halos = new THREE.Points(haloGeo, pointMat);
  halos.raycast = () => {}; halos.frustumCulled = false; halos.renderOrder = 2;
  g.add(tree.root, halos, halo);
  const still = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
  /** The shimmer (christmas.js, every frame while it stands): `k` = how far the lights are on (the lamp's fade). With
   * reduced motion the lights shine without moving. */
  const animate = (time, k) => {
    const t = still?.matches ? 0 : time;
    k = Math.max(0, Math.min(1, k)); // the shared tree rejects anything else
    tree.twinkle(t, false, k);
    for (let i = 0; i < n; i++) {
      const b = bulbs[i], tw = (0.5 + 0.5 * Math.sin(t * b.speed + b.phase)) ** 2;
      const f = k * Math.min(1, (1 - L.twinkle * tw) * (1 - L.wave) + L.wave * (0.5 + 0.5 * Math.sin(t * 0.9 - b.y * 2.6)));
      haloCol[i * 3] = b.color.r * f; haloCol[i * 3 + 1] = b.color.g * f; haloCol[i * 3 + 2] = b.color.b * f;
    }
    haloGeo.attributes.color.needsUpdate = true;
  };
  const f = X.footprint, yaw = THREE.MathUtils.degToRad(item.rot ?? 0) + Math.PI;
  g.userData.footprint = [{ x0: -f, x1: f, z0: -f, z1: f }];
  g.userData.keep = [tree.root, halos, halo];
  g.userData.xmas = { animate, bulbs: n };
  // a small lamp (lights.js): E on the tree switches it, not with the dusk (it is on whenever the tree is up); its pool
  // anchor `ahead` m in front of it (world offset at the default pose: rearrange.js carries it from there)
  lights.push({ object: g, shade: star.material, glows: [pointMat, haloMat], height: X.anchorY, level: item.level, name: 'julgranen', auto: false,
    offset: [Math.sin(yaw) * X.ahead, Math.cos(yaw) * X.ahead], light: X.light });
  return g;
}
