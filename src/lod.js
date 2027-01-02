import * as THREE from 'three';
import { rememberFragmentCompile } from './vertexcompile.js';

// Distance LOD with a dithered "pixel fade" crossfade (#1958). Shared by every module that wants levels of detail: the trees
// (src/sitetrees.js), the entrance plants, people, cars and buildings.
//
// How it works, with no transparent pass and no extra program per level:
//  * Two meshes carry the same things: `near` (full detail) and `far` (a cheaper geometry). Per instance, the distance d from the
//    camera to the instance centre gives a fade f = lodFade(d, start, end): 0 up to `start`, 1 from `end`, linear in between (the
//    zone, a few metres wide).
//  * The materials are patched (`patchDitherLod`, `lodDepthMaterial`): the vertex shader computes f per instance from the
//    camera position (`lodCamera`, the MAIN camera also in the shadow pass) and the fragment shader discards by a 4x4 Bayer
//    pattern in screen space: the near level keeps a pixel where its threshold t >= f, the far level where t < f. The two
//    are complementary, so every pixel is drawn once, and a pixel fades from one level to the other as the camera moves.
//  * Who draws what is each module's own matter (`lodMembership`, `onLodUpdate`): outside the zone only ONE level is drawn.
//  * Shadows: both meshes get a `customDepthMaterial` with the same patch, so the shadow follows the same fade (no pop).
//
// API:
//   const range = lodRange(start, end);                               // shared {value: Vector2}
//   patchDitherLod(material, { far, range });                         // before the first compile
//   mesh.customDepthMaterial = lodDepthMaterial({ far, range, map, alphaTest, side });
//   onLodUpdate((cameraPosition, view) => …);                         // per frame, from updateInstanceLods(camera)
// Things that are not two instanced meshes pass `centre` to say where a level measures its distance from: a uniform
// `{ value: Vector3 }` (one mesh, #1966 far players), 'origin' (each plain mesh from its own world origin; the same material
// drawn instanced still fades per instance) or 'attribute' (a merged mesh of many things, per vertex the local `lodCentre` of
// its thing). The entrance plants use the last two (#1967, src/entranceplants.js) and switch their meshes from
// `onLodUpdate(fn)`, which runs with the camera position and view frustum every `updateInstanceLods`.

/** Fade 0..1 for a distance: 0 up to `start`, 1 from `end`, linear between. */
export function lodFade(d, start, end) { return d <= start ? 0 : d >= end ? 1 : (d - start) / (end - start); }

/** Which buffers an instance at distance d must be in: near while d < end + margin, far while d > start - margin. */
export function lodMembership(d, start, end, margin) { return { near: d < end + margin, far: d > start - margin }; }

const BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
/** The 4x4 Bayer threshold in (0, 1) of a pixel (the same table as the shader's). */
export function ditherThreshold(x, y) { return (BAYER4[((y & 3) << 2) | (x & 3)] + 0.5) / 16; }
/** Does a level draw the pixel? Near keeps t >= f, far keeps t < f (exactly one of the two for every pixel). */
export function ditherKeeps(far, f, t) { return far ? t < f : t >= f; }

/** The shared camera position uniform (world space) the shaders measure the distance from. Set by updateInstanceLods. */
export const lodCamera = { value: new THREE.Vector3() };
/** A shared fade range uniform for the materials of one kind of thing. */
export const lodRange = (start, end) => ({ value: new THREE.Vector2(start, end) });

const VERT_DECL = 'uniform vec3 uLodCam;\nuniform vec3 uLodCentre;\nuniform vec2 uLodRange;\nvarying float vLodFade;\n#ifdef LOD_CENTRE_ATTRIBUTE\nattribute vec3 lodCentre;\n#endif\n';
const VERT_BODY = `
#ifdef USE_INSTANCING
  vec3 lodCentre = (modelMatrix * vec4(instanceMatrix[3].xyz, 1.0)).xyz;
  vLodFade = clamp((distance(lodCentre, uLodCam) - uLodRange.x) / max(uLodRange.y - uLodRange.x, 0.001), 0.0, 1.0);
#elif defined(LOD_CENTRE)
  vLodFade = clamp((distance(uLodCentre, uLodCam) - uLodRange.x) / max(uLodRange.y - uLodRange.x, 0.001), 0.0, 1.0);
#elif defined(LOD_CENTRE_ATTRIBUTE)
  vLodFade = clamp((distance((modelMatrix * vec4(lodCentre, 1.0)).xyz, uLodCam) - uLodRange.x) / max(uLodRange.y - uLodRange.x, 0.001), 0.0, 1.0);
#elif defined(LOD_ORIGIN)
  vLodFade = clamp((distance(modelMatrix[3].xyz, uLodCam) - uLodRange.x) / max(uLodRange.y - uLodRange.x, 0.001), 0.0, 1.0);
#else
  vLodFade = 0.0;
#endif
`;
const FRAG_DECL = `uniform float uLodFar;
varying float vLodFade;
float lodBayer(vec2 p) {
  ivec2 q = ivec2(mod(floor(p), 4.0));
  int i = q.y * 4 + q.x;
  // the 4x4 Bayer matrix (0 8 2 10 / 12 4 14 6 / 3 11 1 9 / 15 7 13 5), thresholds (v + 0.5) / 16
  float v = 0.0;
  if (i == 0) v = 0.0; else if (i == 1) v = 8.0; else if (i == 2) v = 2.0; else if (i == 3) v = 10.0;
  else if (i == 4) v = 12.0; else if (i == 5) v = 4.0; else if (i == 6) v = 14.0; else if (i == 7) v = 6.0;
  else if (i == 8) v = 3.0; else if (i == 9) v = 11.0; else if (i == 10) v = 1.0; else if (i == 11) v = 9.0;
  else if (i == 12) v = 15.0; else if (i == 13) v = 7.0; else if (i == 14) v = 13.0; else v = 5.0;
  return (v + 0.5) / 16.0;
}
`;
const FRAG_BODY = `
{
  float lodT = lodBayer(gl_FragCoord.xy);
  if (uLodFar > 0.5 ? lodT >= vLodFade : lodT < vLodFade) discard;
}
`;

/** The shader edit itself (vertex: per-instance fade; fragment: the dither discard). Vertex positions are not touched. */
function patchShader(shader, far, range, centre) {
  shader.uniforms.uLodCam = lodCamera;
  shader.uniforms.uLodCentre = centre?.value ? centre : NO_CENTRE;
  shader.uniforms.uLodRange = range;
  shader.uniforms.uLodFar = { value: far ? 1 : 0 };
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', `#include <common>\n${VERT_DECL}`)
    .replace('#include <begin_vertex>', `#include <begin_vertex>${VERT_BODY}`);
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', `#include <common>\n${FRAG_DECL}`)
    .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>${FRAG_BODY}`);
}

/**
 * Make `material` dither-fade by distance (call before it is first compiled). `far` false: the near level (drawn where the
 * pattern's threshold >= fade); true: the far level. Wraps any onBeforeCompile the material already has. Without `centre` only
 * instanced meshes fade (a plain mesh counts as fade 0: near drawn, far not); `centre`: a `{ value: Vector3 }` uniform (world),
 * 'origin' or 'attribute' (see the header). The edit keeps vertex positions, so tightfrustum and the
 * site instance batch (which audit `hasNativeVertexCompile`) still treat the material as native.
 */
export function patchDitherLod(material, { far = false, range, centre = null }) {
  const mode = centre === 'origin' ? 'LOD_ORIGIN' : centre === 'attribute' ? 'LOD_CENTRE_ATTRIBUTE' : centre ? 'LOD_CENTRE' : null;
  if (mode) (material.defines ??= {})[mode] = ''; // #1966: a single (skinned) mesh fades by the distance to `centre` ({ value: Vector3 }, world); #1967: by its origin / a vertex attribute
  const before = material.onBeforeCompile, key = material.customProgramCacheKey?.bind(material) ?? (() => '');
  const patched = function (shader, renderer) { before.call(this, shader, renderer); patchShader(shader, far, range, centre); };
  material.onBeforeCompile = patched;
  material.customProgramCacheKey = () => `${key()}|dither-lod-v1${mode ? mode === 'LOD_CENTRE' ? 'c' : mode : ''}`;
  rememberFragmentCompile(patched, before); // the edit leaves vertex positions alone (audited here)
  return material;
}

/** A depth material (shadow casters) that follows the same fade; `map`/`alphaTest` cut leaf cards out like three's own. */
export function lodDepthMaterial({ far = false, range, map = null, alphaTest = 0, side = THREE.FrontSide, centre = null }) {
  const m = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map, alphaTest, side });
  m.name = far ? 'lod-depth-far' : 'lod-depth-near';
  patchDitherLod(m, { far, range, centre });
  return m;
}

const NO_CENTRE = { value: new THREE.Vector3() };

/** Each frame: set the shared camera uniform and run everything that changes level with it. */
export function updateInstanceLods(camera) {
  camera.updateMatrixWorld();
  const cam = camera.getWorldPosition(lodCamera.value);
  view.dir.set(0, 0, -1).transformDirection(camera.matrixWorld);
  view.frustum.setFromProjectionMatrix(_pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  for (const b of batches) b.update(cam);
  view.camera = camera;
  for (const fn of updaters) fn(cam, view);
}
const updaters = [];
/** Run `fn(cameraPosition, { frustum, dir, camera })` every updateInstanceLods (things that switch their own meshes, #1967). */
export function onLodUpdate(fn) { updaters.push(fn); return fn; }

/**
 * #1969: two levels of ONE merged mesh (a batch of buildings): `near` (full detail) and `far` (a lighter geometry of the same
 * things). The whole batch fades at once, by the distance from the camera to the batch's bounding box (so standing among its
 * buildings is distance 0): the same dither as the instanced levels, through a centre uniform kept that far from the camera.
 * Each level needs a material of its own (`material(far)` makes one; it is patched here) and gets a matching depth material when
 * it casts shadows. Outside the zone only one level is visible.
 */
export class BatchLod {
  constructor(near, far, { start, end, margin = 1, material }) {
    Object.assign(this, { near, far, start, end, margin, enabled: true, d: 0 });
    this.range = lodRange(start, end); this.centre = { value: new THREE.Vector3() };
    for (const [mesh, isFar] of [[near, false], [far, true]]) {
      mesh.material = patchDitherLod(material(isFar), { far: isFar, range: this.range, centre: this.centre });
      if (mesh.castShadow) mesh.customDepthMaterial = lodDepthMaterial({ far: isFar, range: this.range, centre: this.centre, side: mesh.material.side });
    }
    near.geometry.boundingBox ?? near.geometry.computeBoundingBox();
    near.updateWorldMatrix(true, false);
    this.box = near.geometry.boundingBox.clone().applyMatrix4(near.matrixWorld);
    far.visible = false; far.userData.lodFar = true; near.userData.batchLod = far.userData.batchLod = this;
    batches.push(this);
  }
  update(cam) {
    const d = this.d = this.enabled ? this.box.distanceToPoint(cam) : 0;
    this.centre.value.set(cam.x + d, cam.y, cam.z); // (the shader only measures the distance)
    this.near.visible = d < this.end + this.margin;
    this.far.visible = d > this.start - this.margin;
  }
}
const batches = [];
/** For tests: the batch levels. */
export const batchLods = () => batches;
const view = { frustum: new THREE.Frustum(), dir: new THREE.Vector3() }, _pv = new THREE.Matrix4();
