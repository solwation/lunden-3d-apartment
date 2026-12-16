// #2873: the two kettle grills for Unreal (src/grill.js Grill, weberkettle): the courtyard's 57 cm kettle (main.js builds it
// outside buildWorld, so this exports its body and lid as the zone `gard-grill`) and L1007's patio 67 cm kettle (FURNITURE
// `weberkettle`, already exported with the patio as furniture). Both get the same rows: where the lid's hinge, the coals,
// the flames and the warm light are in the kettle's own frame (Unreal cm, relative to its root node), the E box, the burn
// time and the web's flame, glow and light numbers. BP_LundenGrill (build_grill.py) lights them with E.
import * as THREE from 'three';
import { COURTYARD, GRILL as G } from '../../src/config.js';
import { seeded } from '../../src/birdflock.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

export const GRILL_ZONE = 'gard-grill';
const COURTYARD_ID = 'gard-grill-kettle';

const rel = (x, y, z) => webToUnrealRounded([x, y, z]);
const halfCm = (x, y, z) => webToUnrealRounded([x, y, z]).map(Math.abs);

/** The rows of one Grill (in its own frame: `local` kettles are built at x = z = 0). */
function grillRow(grill, K, { id, name, root, saved, source, rootLocation }) {
  const q = K.r / G.kettle.r, hinge = K.r + 0.013, pickHeight = K.rim - K.grate;
  return {
    id, name, root, saved, source, rootLocation,
    // the lid group: at the back rim, turned half round; lit, rotation.x goes to `openRad` (src/grill.js update)
    lid: { hinge: rel(0, K.rim, -hinge), openRad: 1.9, speed: 1.5 },
    // the coals' glow disc (CircleGeometry 0.22 q) and the flames' base: the coals' plane, the kettle's middle
    coals: { centre: rel(0, K.rim - K.coal + 0.03, 0), radiusCm: roundCm(22 * q) },
    top: rel(0, K.rim + 0.02, 0),
    flames: { count: G.flames, heightCm: roundCm(G.height * 100), r0Cm: roundCm(5 * q), r1Cm: roundCm(20 * q), widthCm: 22, wobbleCm: 8 },
    // #717: the E box stops at the grate (food on the grate is aimed at past it)
    pick: { centre: rel(0, pickHeight / 2, 0), halfCm: halfCm(0.35 * q, pickHeight / 2, 0.35 * q) },
    light: { at: rel(0, 1.4, 0), intensity: grill.lamp.intensity, rangeCm: roundCm(grill.lamp.range * 100),
      colour: new THREE.Color(grill.lamp.color).getHexString() },
  };
}

/** world: buildWorld's result (its furnitureTargets hold the patio's kettle Grill); items: measurements.furnishing.items. */
export async function exportGrills(formatVersion, nameMaterial, world, items) {
  const previous = Math.random;
  Math.random = seeded(2873); // (the flames' random phases: the export's own sequence stays as it was)
  try {
    const { Grill } = await import('../../src/grill.js');
    const yard = new Grill({ x: 0, z: 0 }); // (the courtyard's kettle, at its spot through the zone's root)
    const root = new THREE.Group();
    root.name = GRILL_ZONE;
    root.userData = { id: GRILL_ZONE, zone: GRILL_ZONE, kind: 'zone', formatVersion };
    const kettle = new THREE.Group();
    kettle.name = COURTYARD_ID;
    kettle.position.set(COURTYARD.grill.x, 0, COURTYARD.grill.z);
    kettle.userData = { id: COURTYARD_ID, zone: GRILL_ZONE, kind: 'interactive', source: 'src/grill.js#Grill' };
    root.add(kettle);
    const body = yard.object.children.find((c) => c.isMesh && c.parent === yard.object && c.castShadow);
    const lidMesh = yard.lid.children[0];
    const material = nameMaterial(body.material.clone(), `${COURTYARD_ID}-enamel_vc`); // (`_vc`: import_world.py's vertex-colour masters)
    let n = 1, triangles = 0;
    const part = (object) => {
      object.name = `${COURTYARD_ID}__${n++}`;
      object.userData = { id: object.name, kind: 'part', parent: COURTYARD_ID };
      return object;
    };
    const mesh = (source) => {
      const m = new THREE.Mesh(source.geometry, material);
      triangles += source.geometry.getAttribute('position').count / 3;
      return part(m);
    };
    // as the patio's furniture nodes: the body, and the lid's hinge group with the lid in it
    const lid = part(new THREE.Group());
    lid.position.copy(yard.lid.position);
    lid.quaternion.copy(yard.lid.quaternion);
    kettle.add(mesh(body), lid);
    lid.add(mesh(lidMesh));
    root.updateMatrixWorld(true);

    const patio = world.furnitureTargets.find((t) => t.kind === 'kettle');
    const item = items.find((i) => i.name === 'weberkettle');
    if (!patio || !item) throw Error("Missing L1007's patio kettle grill (FURNITURE weberkettle)");
    const rows = {
      zone: GRILL_ZONE, burnSeconds: G.burnSeconds,
      // src/grill.js update: k eases towards on at dt * 0.8 and off at dt * 0.5; flick = 0.85 + 0.15 sin(23 t) sin(7.3 t);
      // the coals' colour (k (0.8 + 0.2 sin 3t), 0.55 k, 0.3 k) on an additive glow; flame h = (0.35 + 0.35 (0.5 + 0.5 sin(f t + ph))) height k
      ease: { up: 0.8, down: 0.5 }, coalColour: [0.8, 0.55, 0.3],
      grills: [
        grillRow(yard, G.kettle, { id: 'courtyard', name: yard.name, root: COURTYARD_ID, saved: true, source: 'src/main.js grill; src/keep.js grill',
          rootLocation: rel(COURTYARD.grill.x, 0, COURTYARD.grill.z) }),
        grillRow(patio, G.big, { id: 'patio', name: patio.name, root: item.id, saved: false, source: 'src/grill.js weberkettle; src/config.js FURNITURE',
          rootLocation: item.unreal.location }),
      ],
      verbs: { on: 'tända', off: 'släcka' },
      source: 'src/grill.js (Grill, kettleBody, kettleLid, weberkettle), src/keep.js grill, src/config.js GRILL, COURTYARD.grill',
    };
    return { root, triangles: Math.round(triangles), rows };
  } finally {
    Math.random = previous;
  }
}
