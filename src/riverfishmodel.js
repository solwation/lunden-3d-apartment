// The fish of Höje å (#3556): Realism Foundry 3D's bodies, fins, scales and bend (realism-foundry-3d/fish.js, updated only with Foundry's
// sync.js). Here are only which of its species each of ours is, and how the river dims a fish that swims deep.
import * as THREE from 'three';
import { fish } from './realism-foundry-3d/fish.js';
import { RIVER_FISH as C, COLORS } from './config.js';

const SPECIES = { mört: 'roach', abborre: 'perch', braxen: 'bream', gädda: 'pike', öring: 'trout', ål: 'eel' };
const made = (name, detail) => fish({ species: SPECIES[name] ?? 'roach', detail }).mesh;

/** One swimming fish at its real length, with Foundry's two bend targets; a new one each time. */
export const riverFishGeometry = (name) => made(name, 'light').geometry;

const caught = new Map();
/** One species 1 long, its nose at z = +0.5 and its back up, lying still; shared, never dispose it. `far`: the lighter of Foundry's two.
 *  userData.lum: the skin's mean luminance, so cooking can tint every species to the same golden brown. */
export function caughtFishGeometry(name, far = false) {
  const key = name + far; let g = caught.get(key);
  if (g) return g;
  g = made(name, far ? 'light' : 'full').geometry;
  const length = C.species.find((s) => s.name === name)?.len ?? C.species[0].len;
  g.morphAttributes = {}; g.scale(1 / length, 1 / length, 1 / length);
  g.computeBoundingBox(); g.computeBoundingSphere(); caught.set(key, g);
  return g;
}
/** Foundry's skin, wet; the fins are single sheets. */
export const fishSkin = (more = {}) => new THREE.MeshStandardMaterial({ roughness: 0.24, metalness: 0.06, vertexColors: true, side: THREE.DoubleSide, ...more });

/** The water over a deep fish: `aDeep` (0…1 per fish) takes its colours to the water's dark tone and thins it out. */
function inWater(material) {
  const tone = new THREE.Color(COLORS.water).multiplyScalar(C.look.deepTone * C.look.deepGrey);
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uDeepTone = { value: tone };
    shader.vertexShader = 'attribute float aDeep;\nvarying float vDeep;\n' + shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvDeep = aDeep;');
    shader.fragmentShader = 'varying float vDeep;\nuniform vec3 uDeepTone;\n' + shader.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
diffuseColor.rgb = mix(diffuseColor.rgb, uDeepTone, ${C.look.deepTint.toFixed(4)} * vDeep);
diffuseColor.a *= 1.0 - ${(1 - C.look.deepOpacity).toFixed(4)} * vDeep;`);
  };
  material.customProgramCacheKey = () => 'river-fish-depth';
  return material;
}

/** The swimming fish: one instanced mesh per species, in the order of RIVER_FISH.species, each drawn only while it has fish to show. */
export class RiverFishBodies extends THREE.Group {
  constructor() {
    super();
    const material = inWater(new THREE.MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: C.opacity, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    this.pose = { morphTargetInfluences: [0, 0] };
    for (const { name } of C.species) {
      const m = new THREE.InstancedMesh(riverFishGeometry(name), material, C.count);
      m.geometry.setAttribute('aDeep', new THREE.InstancedBufferAttribute(new Float32Array(C.count), 1).setUsage(THREE.DynamicDrawUsage));
      m.setMorphAt(0, this.pose); m.setColorAt(0, new THREE.Color(1, 1, 1)); // (made while `count` is the full number)
      m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.instanceColor.setUsage(THREE.DynamicDrawUsage);
      m.name = `river-fish-${name}`; m.count = 0; m.visible = false; m.frustumCulled = false; m.raycast = () => {};
      m.userData.noDetail = true; m.userData.warmDraw = true; m.renderOrder = 2; // (drawn once by the warm-up, after the opaque water)
      this.add(m);
    }
  }
  get count() { return this.children.reduce((n, m) => n + m.count, 0); }
  clear() { for (const m of this.children) { m.count = 0; m.visible = false; } }
  /** One fish of species number `species`: its place, its shade, how deep it swims (0…1) and its bend (radians, strength 0…1). */
  put(species, matrix, tint, deep, phase, strength) {
    const m = this.children[species], n = m.count++, w = this.pose.morphTargetInfluences;
    w[0] = Math.cos(phase) * strength; w[1] = Math.sin(phase) * strength;
    m.setMatrixAt(n, matrix); m.setColorAt(n, tint); m.setMorphAt(n, this.pose); m.geometry.attributes.aDeep.setX(n, deep);
  }
  flush() {
    for (const m of this.children) {
      m.visible = m.count > 0; if (!m.visible) continue;
      m.instanceMatrix.needsUpdate = m.instanceColor.needsUpdate = m.morphTexture.needsUpdate = m.geometry.attributes.aDeep.needsUpdate = true;
    }
  }
}
